"""Read-only blockchain scanner: balances and candidate address discovery."""
from __future__ import annotations

from typing import Iterable
from src.blockchain.chains import ChainAccess, CHAIN_REGISTRY
from src.blockchain.rpc import RpcError
from src.wallet.addresses import Network, validate_address
from src.utils.logging import get_logger

LOGGER = get_logger("wallet_security_lab.scout.blockchain")


def scan_addresses(chain_access: ChainAccess, network: Network, addresses: Iterable[str]) -> list[dict]:
    results = []
    for address in addresses:
        try:
            validate_address(network, address)
        except ValueError:
            LOGGER.warning("invalid address skipped", extra={"address": address})
            continue
        balance = chain_access.check_balance(network, address)
        results.append({"network": network.value, "address": address, "balance": balance})
        LOGGER.info("blockchain scan", extra={"network": network.value, "address": address, "balance": balance})
    return results


def scan_all_networks(chain_access: ChainAccess, addresses_by_network: dict[Network, Iterable[str]]) -> list[dict]:
    out = []
    for network, addresses in addresses_by_network.items():
        if not chain_access.settings.ethereum_rpc_urls and network.value == "ethereum":
            continue
        if not chain_access.settings.base_rpc_urls and network.value == "base":
            continue
        if not chain_access.settings.solana_rpc_urls and network.value == "solana":
            continue
        out.extend(scan_addresses(chain_access, network, addresses))
    return out
