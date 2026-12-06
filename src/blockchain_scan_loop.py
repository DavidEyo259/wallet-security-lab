"""Periodic read-only blockchain balance scanning."""

from __future__ import annotations

import signal
import time

from src.blockchain.chains import ChainAccess
from src.config.settings import settings
from src.monitor import run_blockchain_scan
from src.utils.logging import get_logger, setup_logging
from src.wallet.addresses import Network, WALLETS

logger = get_logger("wallet_security_lab.blockchain_scanner")
_RUNNING = True


def _handle_signal(signum, frame):  # noqa: F841 - signal handler signature
    global _RUNNING
    _RUNNING = False
    logger.info("shutdown signal received, stopping after current scan")


def _addresses_by_network() -> dict[Network, list[str]]:
    return {
        network: [address for address in roles.values() if address]
        for network, roles in WALLETS.items()
    }


def run_scan_loop(chain_access: ChainAccess) -> None:
    addresses = _addresses_by_network()
    while _RUNNING:
        results = run_blockchain_scan(chain_access, addresses)
        logger.info(
            "blockchain scan cycle complete",
            extra={
                "addresses_checked": len(results),
                "unavailable": sum(result["balance"] is None for result in results),
            },
        )
        if _RUNNING:
            time.sleep(settings.scan_interval_seconds)


def main() -> None:
    global _RUNNING
    _RUNNING = True
    setup_logging(log_level=settings.log_level)
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    chain_access = ChainAccess(app_settings=settings)
    try:
        run_scan_loop(chain_access)
    finally:
        chain_access.close()


if __name__ == "__main__":
    main()
