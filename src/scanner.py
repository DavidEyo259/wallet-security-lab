"""CLI entry point for full wallet security scan."""
from __future__ import annotations

import argparse
import json

from src.blockchain.chains import ChainAccess
from src.config.settings import settings
from src.db.connection import connect, init_schema, close
from src.monitor import run_full_scan
from src.utils.logging import setup_logging, get_logger
from src.wallet.addresses import Network, WALLETS

LOGGER = get_logger("wallet_security_lab.scanner")


def main() -> int:
    parser = argparse.ArgumentParser(description="Authorized wallet security scanner")
    parser.add_argument("--websites", nargs="*", default=[])
    parser.add_argument("--since", type=float, default=None)
    args = parser.parse_args()

    setup_logging(log_level=settings.log_level)
    conn = connect()
    try:
        init_schema(conn)
        chain_access = ChainAccess(app_settings=settings, conn=conn)
        addresses_by_network = {
            network: [role_addr for role_addr in wallets.values()]
            for network, wallets in WALLETS.items()
        }
        report = run_full_scan(
            chain_access,
            websites=args.websites,
            addresses_by_network=addresses_by_network,
            since=args.since,
        )
        print(json.dumps(report, default=str, indent=2))
        chain_access.close()
    finally:
        close(conn)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
