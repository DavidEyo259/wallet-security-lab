"""Monitoring orchestrator connecting sweeper, harvester, and scouts."""
from __future__ import annotations

from typing import Iterable
from src.blockchain.chains import ChainAccess
from src.hunter import extract, patterns, validate
from src.scout.github import potential_leak_events, GithubError
from src.scout.web import scan_websites
from src.scout.blockchain import scan_all_networks
from src.utils.logging import get_logger
from src.wallet.addresses import Network

LOGGER = get_logger("wallet_security_lab.monitor")


def run_harvest_scan(texts: Iterable[str]) -> dict[str, list]:
    """Extract candidate keys from supplied text (paper-mode only)."""
    found: dict[str, list] = {"ethereum": [], "brainwallet": [], "solana": []}
    for text in texts:
        found["ethereum"].extend(extract.extract_ethereum_private_keys(text))
        found["brainwallet"].extend(extract.extract_brainwallet_phrases(text))
        found["solana"].extend(list(extract.extract_solana_keypairs(text)))
    LOGGER.info("harvest scan complete", extra={k: len(v) for k, v in found.items()})
    return found


def run_github_scan(*, since=None) -> list:
    try:
        events = potential_leak_events(since=since)
    except GithubError as error:
        LOGGER.warning("github scan failed", extra={"error": str(error)})
        return []
    LOGGER.info("github scan complete", extra={"events": len(events)})
    return events


def run_web_scan(urls: Iterable[str]) -> list[dict]:
    results = scan_websites(urls)
    LOGGER.info("web scan complete", extra={"sites": len(results)})
    return results


def run_blockchain_scan(chain_access: ChainAccess, addresses_by_network: dict[Network, Iterable[str]]) -> list[dict]:
    results = scan_all_networks(chain_access, addresses_by_network)
    LOGGER.info("blockchain scan complete", extra={"addresses": len(results)})
    return results


def run_full_scan(
    chain_access: ChainAccess,
    *,
    websites: Iterable[str] = (),
    addresses_by_network: dict[Network, Iterable[str]] | None = None,
    texts: Iterable[str] = (),
    since=None,
) -> dict:
    report = {
        "github": run_github_scan(since=since),
        "web": run_web_scan(websites),
        "harvest": run_harvest_scan(texts),
        "blockchain": run_blockchain_scan(chain_access, addresses_by_network or {}),
    }
    LOGGER.info("full scan complete")
    return report
