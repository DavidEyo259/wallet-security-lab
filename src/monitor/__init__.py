"""Monitoring orchestrator connecting sweeper, harvester, and scouts."""
from __future__ import annotations

from typing import Iterable
from src.blockchain.chains import ChainAccess
from src.hunter import extract, patterns, validate
from src.hunter.candidates import CandidateWatchList
from src.hunter.gates import METRICS, log_metrics
from src.scout.github import potential_leak_events, GithubError
from src.scout.web import scan_websites
from src.scout.blockchain import scan_all_networks
from src.utils.logging import get_logger
from src.watch import enqueue
from src.wallet.addresses import Network

LOGGER = get_logger("wallet_security_lab.monitor")
_CANDIDATE_WATCH = CandidateWatchList()


def run_harvest_scan(texts: Iterable[str], conn=None) -> dict[str, list]:
    """Extract candidate keys from supplied text (paper-mode only)."""
    found: dict[str, list] = {"ethereum": [], "brainwallet": [], "solana": []}
    for text in texts:
        ethereum = _CANDIDATE_WATCH.add_many(extract.extract_ethereum_private_keys(text))
        brainwallet = _CANDIDATE_WATCH.add_many(extract.extract_brainwallet_phrases(text))
        solana = _CANDIDATE_WATCH.add_many(
            [",".join(str(item) for item in keypair) for keypair in extract.extract_solana_keypairs(text)]
        )
        found["ethereum"].extend(ethereum)
        found["brainwallet"].extend(brainwallet)
    # zero-balance candidates are retained via watch.enqueue (called by callers with conn)
        found["solana"].extend(solana)
    if conn is not None:
        for chain, keys in found.items():
            for key in keys:
                try:
                    enqueue(conn, chain, key, key)
                except Exception:
                    pass
    LOGGER.info("harvest scan complete", extra={
        **{k: len(v) for k, v in found.items()},
        **METRICS,
    })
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
    LOGGER.info("full scan complete", extra={"gate_metrics": dict(log_metrics())})
    return report
