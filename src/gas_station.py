"""Exact gas funding for a wallet sweep."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from eth_account import Account
from eth_account.datastructures import SignedTransaction

from src.utils.logging import get_logger
from src.wallet.addresses import validate_ethereum_address

LOGGER = get_logger("wallet_security_lab.gas_station")
GAS_LIMIT = 21_000


@dataclass(frozen=True)
class GasPlan:
    recipient: str
    amount_wei: int
    max_fee_per_gas: int
    max_priority_fee_per_gas: int
    nonce: int


async def pending_nonce(w3: Any, address: str) -> int:
    """Read nonce from the pending state as required for all sweeps."""
    address = validate_ethereum_address(address)
    result = await w3.eth.get_transaction_count(address, "pending")
    return int(result)


def exact_gas_wei(max_fee_per_gas: int) -> int:
    """Return the exact 21,000-gas EIP-1559 reservation."""
    return GAS_LIMIT * max(0, int(max_fee_per_gas))


async def build_funding_transaction(
    w3: Any,
    funder_private_key: str,
    recipient: str,
    max_fee_per_gas: int,
    max_priority_fee_per_gas: int,
    nonce: int | None = None,
) -> SignedTransaction:
    """Build and sign an exact 21,000-gas native transfer."""
    funder = Account.from_key(funder_private_key)
    recipient = validate_ethereum_address(recipient)
    pending = nonce if nonce is not None else await pending_nonce(w3, funder.address)
    amount = exact_gas_wei(max_fee_per_gas)
    tx = {
        "from": funder.address,
        "to": recipient,
        "value": amount,
        "nonce": pending,
        "gas": GAS_LIMIT,
        "maxFeePerGas": max_fee_per_gas,
        "maxPriorityFeePerGas": max_priority_fee_per_gas,
        "chainId": await w3.eth.chain_id,
    }
    signed = Account.sign_transaction(tx, funder_private_key)
    LOGGER.info(
        "built exact gas funding transaction",
        extra={"recipient": recipient, "amount_wei": amount, "nonce": pending},
    )
    return signed


async def send_raw_transaction(w3: Any, signed: SignedTransaction) -> str:
    """Broadcast a signed transaction or return its hash in dry-run callers."""
    raw = signed.raw_transaction
    tx_hash = await w3.eth.send_raw_transaction(raw)
    if hasattr(tx_hash, "hex"):
        return tx_hash.hex()
    return str(tx_hash)
