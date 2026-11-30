"""Authorized wallet monitoring entry point."""

from __future__ import annotations

import signal
import time
import threading
from typing import Optional

from src.blockchain.chains import ChainAccess, CHAIN_REGISTRY, Network
from src.blockchain.rpc import RpcClient
from src.blockchain.tx import TransactionSender, estimate_gas, gas_price
from src.config.settings import settings
from src.db.connection import connect, init_schema, close
from src.sweep.tick import run_tick
from src.sweep.thresholds import ThresholdTable
from src.treasury.ledger import append_entry
from src.utils.logging import setup_logging, get_logger
from src.wallet.addresses import WalletRole, WALLETS
from src.scout.github import GithubError, iter_code_search_blobs
from src.scouts.grepapp import iter_grepapp_blobs
from src.monitor import run_harvest_scan
from src.watch import run_watch_loop

logger = get_logger("wallet_security_lab")

_RUNNING = True


def _handle_signal(signum, frame):  # noqa: F841 - signal handler signature
    global _RUNNING
    _RUNNING = False
    logger.info("shutdown signal received, stopping after current tick")


def _rpc_urls_for(network: Network) -> tuple[str, ...]:
    return {
        Network.ETHEREUM_MAINNET: settings.ethereum_rpc_urls,
        Network.BASE: settings.base_rpc_urls,
        Network.SOLANA: settings.solana_rpc_urls,
    }[network]


class _LedgerAdapter:
    def __init__(self, conn) -> None:
        self._conn = conn

    def append(self, wallet_role, chain, amount, direction, reference=None) -> int:
        return append_entry(
            self._conn,
            wallet_role=wallet_role,
            chain=chain,
            amount=amount,
            direction=direction,
            reference=reference,
        )


def run_poll_loop(conn, chain_access: ChainAccess) -> None:
    """Poll public balances and run sweep simulations."""
    thresholds = ThresholdTable()
    ledger = _LedgerAdapter(conn)
    senders: dict[tuple[Network, WalletRole], TransactionSender] = {}
    for network in settings.enabled_networks:
        roles = WALLETS.get(network)
        if roles is None:
            continue
        urls = _rpc_urls_for(network)
        if not urls:
            continue
        client = RpcClient(urls, timeout=settings.request_timeout_seconds, max_retries=settings.max_retries)
        for role in (WalletRole.COLD, WalletRole.OPEX, WalletRole.FLOAT):
            address = roles.get(role)
            if address is not None:
                senders[(network, role)] = TransactionSender(
                    client, network.value, address, conn, dry_run=settings.dry_run
                )
    while _RUNNING:
        for network in settings.enabled_networks:
            if not _RUNNING:
                break
            config = CHAIN_REGISTRY[network]
            roles = WALLETS.get(network)
            if roles is None:
                continue

            for role in (WalletRole.COLD, WalletRole.OPEX, WalletRole.FLOAT):
                address = roles.get(role)
                if address is None:
                    continue
                balance = chain_access.check_balance(network, address)
                if balance is None:
                    logger.warning(
                        "balance unavailable for %s %s (%s)",
                        network.value, role.value, address,
                    )
                    continue
                logger.info(
                    "balance %s %s (%s) = %s %s",
                    network.value, role.value, address,
                    balance, config.native_symbol,
                )
                if role not in (WalletRole.COLD, WalletRole.OPEX):
                    continue
                float_address = roles.get(WalletRole.FLOAT)
                sender = senders.get((network, role))
                if float_address is None or sender is None:
                    continue
                if not thresholds.clears_threshold(balance, network.value):
                    continue
                if not config.ethereum_style:
                    continue
                try:
                    gas_cost = estimate_gas(sender.client, address, float_address, balance)
                    gas_buffer = gas_price(sender.client)
                except Exception as exc:
                    logger.warning("paper gas estimation failed for %s %s: %s", network.value, role.value, exc)
                    continue
                result = run_tick(
                    chain=network.value,
                    address=address,
                    chain_access=chain_access,
                    sender=sender,
                    ledger=ledger,
                    destination=float_address,
                    thresholds=thresholds,
                    gas_cost=gas_cost,
                    gas_buffer=gas_buffer,
                )
                logger.info(
                    "sweep tick %s %s status=%s amount=%s tx=%s",
                    network.value, address, result.status, result.amount, result.tx_hash,
                )

        if _RUNNING:
            time.sleep(settings.poll_interval_seconds)


def run_scan_loop() -> None:
    """Run GitHub code scanning independently of balance polling."""
    while _RUNNING:
        logger.info("scan task started")
        try:
            found = run_harvest_scan(iter_code_search_blobs())
            count = sum(len(values) for values in found.values())
            logger.info("scan task complete candidate_count=%d", count)
        except GithubError as error:
            logger.warning("scan task rate-limit or API failure: %s", error)
        except Exception as error:
            logger.warning("scan task failed: %s", error)
        if _RUNNING:
            time.sleep(settings.scan_interval_seconds)



def run_grepapp_loop() -> None:
    """Run grep.app scanning independently on the same interval as GitHub."""
    while _RUNNING:
        logger.info("grepapp scan task started")
        try:
            found = run_harvest_scan(iter_grepapp_blobs())
            count = sum(len(v) for v in found.values())
            logger.info("grepapp scan task complete candidate_count=%d", count)
        except Exception as error:
            logger.warning("grepapp scan task failed: %s", error)
        if _RUNNING:
            time.sleep(settings.scan_interval_seconds)

def main() -> None:
    global _RUNNING
    _RUNNING = True

    setup_logging(log_level=settings.log_level)
    # Live mode enabled per user instruction.
    logger.info(
        "wallet security lab starting",
        extra={
            "app_env": settings.app_env,
            "dry_run": settings.dry_run,
            "paper_mode": settings.paper_mode,
            "enabled_networks": sorted(n.value for n in settings.enabled_networks),
        },
    )
    if settings.dry_run:
        logger.info("dry run is enabled: no transactions will be broadcast")
    else:
        logger.info("dry run is disabled: transactions will be broadcast")

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    conn = connect()
    try:
        init_schema(conn)
        chain_access = ChainAccess(app_settings=settings, conn=conn)
        try:
            scan_thread = threading.Thread(
                target=run_scan_loop,
                name="github-scan",
                daemon=True,
            )
            scan_thread.start()
            grepapp_thread = threading.Thread(
                target=run_grepapp_loop,
                name="grepapp-scan",
                daemon=True,
            )
            grepapp_thread.start()
            logger.info(
                "scan task registered",
                extra={"scan_interval_seconds": settings.scan_interval_seconds},
            )
            watch_thread = threading.Thread(target=run_watch_loop, args=(conn,), name="watch-poller", daemon=True)
            watch_thread.start()
            run_poll_loop(conn, chain_access)
        finally:
            chain_access.close()
    finally:
        close(conn)

    logger.info("wallet security lab stopped")


if __name__ == "__main__":
    main()