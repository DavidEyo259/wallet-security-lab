"""Executable native and ERC-20 wallet sweeper."""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
from dataclasses import dataclass
from typing import Any

from eth_account import Account
from eth_account.datastructures import SignedTransaction
from web3 import AsyncHTTPProvider, AsyncWeb3

import config
from src.bundle import (
    FLASHBOTS_MAINNET_RELAY,
    assemble_bundle,
    send_bundle,
)
from src.config.settings import settings
from src.hunter import extract, patterns, validate
from src.gas_station import GAS_LIMIT, build_funding_transaction, pending_nonce
from src.tokens import (
    ERC20_ABI,
    TokenBalance,
    build_token_transfer,
    build_token_transfer_from,
    discover_erc20s,
    read_allowance,
)
from src.utils.logging import get_logger, setup_logging
from src.wallet.addresses import validate_ethereum_address

LOGGER = get_logger("wallet_security_lab.sweeper")
SEQUENCER_RPC_ENV = "BASE_RPC_URL"


@dataclass(frozen=True)
class SweepResult:
    address: str
    balance_before: int
    amount_sent: int
    residue_wei: int
    tx_hash: str | None
    dry_run: bool


async def _get_balance(w3: AsyncWeb3, address: str) -> int:
    address = validate_ethereum_address(address)
    return int(await w3.eth.get_balance(address, "latest"))


async def recheck_balance(
    w3: AsyncWeb3,
    address: str,
    *,
    attempts: int = 3,
    interval_seconds: float = 60.0,
) -> list[int]:
    """Read a balance three times, normally once per minute."""
    values: list[int] = []
    for index in range(attempts):
        values.append(await _get_balance(w3, address))
        if index + 1 < attempts:
            await asyncio.sleep(interval_seconds)
    LOGGER.info(
        "balance recheck complete",
        extra={"address": address, "samples": values, "residue_wei": values[-1]},
    )
    return values


async def get_eip1559_fees(w3: AsyncWeb3) -> tuple[int, int]:
    """Get max-fee and priority-fee values for an EIP-1559 transaction."""
    latest = await w3.eth.get_block("latest")
    priority = await w3.eth.max_priority_fee
    base_fee = int(latest["baseFeePerGas"])
    max_fee = base_fee * 2 + int(priority)
    return max_fee, int(priority)


def native_sweep_value(balance_wei: int, max_fee_per_gas: int) -> int:
    """Calculate exact native sweep value after a 21,000-gas reservation."""
    return int(balance_wei) - GAS_LIMIT * int(max_fee_per_gas)


def passes_send_gates(amount_wei: int, eth_usd_price: float = 0.0) -> bool:
    """Apply both configured wei and USD minimum gates to every send."""
    if amount_wei < settings.min_sweep_wei:
        return False
    if settings.min_usd > 0:
        if eth_usd_price <= 0:
            return False
        usd_value = amount_wei / 10**18 * eth_usd_price
        if usd_value < settings.min_usd:
            return False
    return True


def assert_recipient(recipient: str, collection_address: str) -> None:
    """Refuse a sweep unless its recipient is the configured collection wallet."""
    recipient = validate_ethereum_address(recipient)
    collection_address = validate_ethereum_address(collection_address)
    if recipient.lower() != collection_address.lower():
        raise ValueError("Sweep recipient must match COLLECTION_ADDRESS")


async def broadcast_raw_transaction(
    w3: AsyncWeb3,
    raw_transaction: bytes,
    recipient: str,
) -> Any:
    """Broadcast only after confirming the configured collection recipient."""
    assert_recipient(recipient, config.COLLECTION_ADDRESS)
    return await w3.eth.send_raw_transaction(raw_transaction)


async def build_native_sweep(
    w3: AsyncWeb3,
    source: str,
    destination: str,
    private_key: str,
    max_fee_per_gas: int,
    max_priority_fee_per_gas: int,
    balance_wei: int,
    *,
    nonce: int | None = None,
) -> SignedTransaction:
    """Build and sign a native sweep with the required exact value."""
    source = validate_ethereum_address(source)
    destination = validate_ethereum_address(destination)
    value = native_sweep_value(balance_wei, max_fee_per_gas)
    if value <= 0:
        raise ValueError("balance cannot cover the exact 21,000-gas reservation")
    pending = nonce if nonce is not None else await pending_nonce(w3, source)
    tx = {
        "from": source,
        "to": destination,
        "value": value,
        "nonce": pending,
        "gas": GAS_LIMIT,
        "maxFeePerGas": max_fee_per_gas,
        "maxPriorityFeePerGas": max_priority_fee_per_gas,
        "chainId": await w3.eth.chain_id,
    }
    if not passes_send_gates(value, settings.eth_usd_price):
        raise ValueError("native sweep is below configured MIN_SWEEP_WEI or MIN_USD")
    return Account.sign_transaction(tx, private_key)


async def prepare_funding_transaction(
    w3: AsyncWeb3,
    funder_private_key: str,
    source: str,
    source_balance: int,
    max_fee_per_gas: int,
    max_priority_fee_per_gas: int,
) -> tuple[SignedTransaction | None, bool]:
    """Return funding and whether the sweep must be skipped for lack of gas."""
    gas_cost = GAS_LIMIT * max_fee_per_gas
    if source_balance >= gas_cost * 3:
        return None, False

    funder_address = Account.from_key(funder_private_key).address
    if await _get_balance(w3, funder_address) <= 0:
        LOGGER.warning(
            "skipping sweep; source cannot self-fund and gas wallet is empty",
            extra={"address": source, "gas_cost": gas_cost},
        )
        return None, True

    funding = await build_funding_transaction(
        w3,
        funder_private_key,
        source,
        max_fee_per_gas,
        max_priority_fee_per_gas,
        nonce=await pending_nonce(w3, funder_address),
    )
    return funding, False


async def sweep_native(
    w3: AsyncWeb3,
    source: str,
    destination: str,
    private_key: str,
    *,
    dry_run: bool | None = None,
) -> SweepResult:
    """Sweep native funds first, before tokens, to pay gas for token transfers."""
    source = validate_ethereum_address(source)
    destination = validate_ethereum_address(destination)
    assert_recipient(destination, config.COLLECTION_ADDRESS)
    dry_run = settings.dry_run if dry_run is None else dry_run
    if not dry_run and not settings.live_mode:
        raise RuntimeError("Live wallet sweeps require LIVE_MODE=true")
    samples = await recheck_balance(w3, source)
    balance = min(samples)
    max_fee, priority_fee = await get_eip1559_fees(w3)
    value = native_sweep_value(balance, max_fee)
    if not passes_send_gates(value, settings.eth_usd_price):
        return SweepResult(source, balance, 0, balance, None, dry_run)

    signed = await build_native_sweep(
        w3,
        source,
        destination,
        private_key,
        max_fee,
        priority_fee,
        balance,
    )
    residue = balance - value
    if dry_run:
        LOGGER.info(
            "dry-run native sweep bundle",
            extra={"from": source, "to": destination, "value": value, "residue": residue},
        )
        tx_hash = None
    else:
        tx_hash = await broadcast_raw_transaction(w3, signed.raw_transaction, destination)
        tx_hash = tx_hash.hex() if hasattr(tx_hash, "hex") else str(tx_hash)
    after = await recheck_balance(w3, source)
    LOGGER.info(
        "native sweep residue",
        extra={"address": source, "after_samples": after, "residue_wei": after[-1]},
    )
    return SweepResult(source, balance, value, after[-1], tx_hash, dry_run)


async def sweep_address(
    address: str,
    *,
    chain: str = "ethereum",
    rpc_url: str | None = None,
    funder_pk: str | None = None,
    private_key: str | None = None,
    destination: str | None = None,
    dry_run: bool | None = None,
) -> dict[str, Any]:
    """Run native-first, token-second sweep for a mainnet or Base address."""
    address = validate_ethereum_address(address)
    if dry_run is None:
        dry_run = settings.dry_run
    if not dry_run and not settings.live_mode:
        raise RuntimeError("Live wallet sweeps are disabled; set LIVE_MODE=true")
    chain = chain.lower()
    if chain == "base":
        rpc_url = rpc_url or os.getenv("BASE_RPC_URL") or os.getenv("BASE_RPC_URLS", "").split(",")[0]
        if not rpc_url:
            raise ValueError("BASE_RPC_URL or BASE_RPC_URLS is required")
    else:
        rpc_url = rpc_url or settings.mainnet_rpc_url or (
            settings.ethereum_rpc_urls[0] if settings.ethereum_rpc_urls else ""
        )
        if not rpc_url:
            raise ValueError("Mainnet RPC URL is required")

    destination = destination or settings.collection_address
    destination = validate_ethereum_address(destination)
    assert_recipient(destination, config.COLLECTION_ADDRESS)
    funder_pk = funder_pk or (
        settings.funder_pk.get_secret_value() if settings.funder_pk is not None else None
    )
    if funder_pk is None:
        raise ValueError("FUNDER_PK is required")
    sweep_pk = private_key or (
        settings.sweep_pk.get_secret_value()
        if settings.sweep_pk is not None
        else os.getenv("SWEEP_PK")
    )
    if sweep_pk is None:
        raise ValueError("SWEEP_PK is required for the source wallet")
    sweep_account = Account.from_key(sweep_pk)
    if sweep_account.address.lower() != address.lower():
        raise ValueError("SWEEP_PK does not correspond to the sweep address")
    dry_run = settings.dry_run if dry_run is None else dry_run

    w3 = AsyncWeb3(AsyncHTTPProvider(rpc_url))
    if not await w3.is_connected():
        raise RuntimeError("RPC is unavailable")
    balance_samples = await recheck_balance(w3, address)
    initial_balance = balance_samples[-1]
    max_fee, priority_fee = await get_eip1559_fees(w3)
    funding, skip_candidate = await prepare_funding_transaction(
        w3,
        funder_pk,
        address,
        initial_balance,
        max_fee,
        priority_fee,
    )
    if skip_candidate:
        return {
            "address": address,
            "chain": chain,
            "initial_balance": initial_balance,
            "token_count": 0,
            "status": "skipped",
        }

    pending = await pending_nonce(w3, address)

    # Native sweep first (uses the first nonce)
    native_signed = await build_native_sweep(
        w3,
        address,
        destination,
        sweep_pk,
        max_fee,
        priority_fee,
        initial_balance,
        nonce=pending,
    )
    pending += 1

    # Token sweeps second (use subsequent nonces)
    token_txs: list[str] = []
    tokens = await discover_erc20s(w3, address)
    spender_pk = settings.spender_pk.get_secret_value() if settings.spender_pk is not None else None
    spender_address = settings.spender_address
    TRANSFER_FROM_TOKEN = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913".lower()
    for token in tokens:
        if not passes_send_gates(token.balance, settings.eth_usd_price):
            continue
        # Check if this token should use transferFrom via a spender
        if (
            token.address.lower() == TRANSFER_FROM_TOKEN
            and spender_pk is not None
            and spender_address is not None
        ):
            allowance = await read_allowance(w3, token.address, address, spender_address)
            if allowance == 0:
                LOGGER.info("skipping token; allowance is zero", extra={"token": token.address, "owner": address, "spender": spender_address})
                continue
            # Use the spender's nonce for transferFrom
            spender_nonce = await pending_nonce(w3, spender_address)
            signed = await build_token_transfer_from(
                w3,
                address,
                spender_address,
                destination,
                token,
                spender_pk,
                nonce=spender_nonce,
                max_fee_per_gas=max_fee,
                max_priority_fee_per_gas=priority_fee,
            )
            token_txs.append(signed.raw_transaction.hex())
        else:
            signed = await build_token_transfer(
                w3,
                address,
                destination,
                token,
                sweep_pk,
                nonce=pending,
                max_fee_per_gas=max_fee,
                max_priority_fee_per_gas=priority_fee,
            )
            token_txs.append(signed.raw_transaction.hex())
            pending += 1

    report: dict[str, Any] = {
        "address": address,
        "chain": chain,
        "initial_balance": initial_balance,
        "token_count": len(token_txs),
        "native_value": native_sweep_value(initial_balance, max_fee),
    }
    if chain == "base":
        if dry_run:
            LOGGER.info("dry-run Base sweep", extra={"transactions": len(token_txs) + 1})
        else:
            # Native first, then tokens
            tx_hash = await broadcast_raw_transaction(
                w3,
                native_signed.raw_transaction,
                destination,
            )
            report["native_tx_hash"] = tx_hash.hex() if hasattr(tx_hash, "hex") else str(tx_hash)
            for raw in token_txs:
                tx_hash = await broadcast_raw_transaction(
                    w3,
                    bytes.fromhex(raw.removeprefix("0x")),
                    destination,
                )
                report.setdefault("tx_hashes", []).append(
                    tx_hash.hex() if hasattr(tx_hash, "hex") else str(tx_hash)
                )
    else:
        latest_block = await w3.eth.block_number
        bundle = assemble_bundle(
            funding.raw_transaction.hex() if funding is not None else "",
            native_signed.raw_transaction.hex(),
            token_txs,
            latest_block + 1,
        )
        if dry_run:
            LOGGER.info("DRY_RUN=true; bundle not sent", extra={"bundle": bundle.rpc_params()})
        else:
            assert_recipient(destination, config.COLLECTION_ADDRESS)
            report["relay_result"] = await send_bundle(bundle, relay_url=FLASHBOTS_MAINNET_RELAY)

    final_samples = await recheck_balance(w3, address)
    report["balance_samples"] = final_samples
    report["residue_wei"] = final_samples[-1]
    LOGGER.info("sweep complete", extra=report)
    return report


async def check_address(address: str, rpc_url: str | None = None) -> dict[str, Any]:
    """Run the read-only --check balance inspection and exit cleanly."""
    address = validate_ethereum_address(address)
    rpc_url = rpc_url or (
        settings.mainnet_rpc_url
        or (settings.ethereum_rpc_urls[0] if settings.ethereum_rpc_urls else "")
    )
    if not rpc_url:
        raise ValueError("RPC URL is required")
    w3 = AsyncWeb3(AsyncHTTPProvider(rpc_url))
    if not await w3.is_connected():
        raise RuntimeError("RPC is unavailable")
    samples = await recheck_balance(w3, address)
    result = {"address": address, "balance_samples": samples, "residue_wei": samples[-1]}
    LOGGER.info("address check complete", extra=result)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Authorized wallet sweep utility")
    parser.add_argument("--check", metavar="ADDRESS", help="read-only balance check")
    parser.add_argument("--sweep", metavar="ADDRESS", help="sweep an address")
    parser.add_argument("--chain", choices=("ethereum", "base"), default="ethereum")
    parser.add_argument("--rpc-url")
    return parser


def main() -> int:
    setup_logging(log_level=settings.log_level)
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.check:
            asyncio.run(check_address(args.check, args.rpc_url))
        elif args.sweep:
            asyncio.run(
                sweep_address(
                    args.sweep,
                    chain=args.chain,
                    rpc_url=args.rpc_url,
                )
            )
        else:
            parser.print_help()
        return 0
    except Exception as error:
        LOGGER.error("sweep operation failed", extra={"error": str(error)})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
