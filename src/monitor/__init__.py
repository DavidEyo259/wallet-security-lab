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


def read_native_balance(address: str) -> float:
    """Best-effort native balance lookup for a derived address.

    Defaults to zero so empty wallets are retained on the watch list. Tests may
    monkeypatch this helper (or pass ``balance_fn``) to simulate funded wallets.
    """
    return 0.0

LOGGER = get_logger("wallet_security_lab.monitor")
_CANDIDATE_WATCH = CandidateWatchList()


def run_harvest_scan(texts: Iterable[str], conn=None, balance_fn=None) -> dict[str, list]:
    """Extract candidate keys from supplied text (paper-mode only)."""
    found: dict[str, list] = {"ethereum": [], "brainwallet": [], "solana": []}
    raw: dict[str, list] = {"ethereum": [], "brainwallet": [], "solana": []}
    for text in texts:
        eth_keys = list(extract.extract_ethereum_private_keys(text))
        bw_keys = list(extract.extract_brainwallet_phrases(text))
        sol_keys = [",".join(str(item) for item in keypair) for keypair in extract.extract_solana_keypairs(text)]
        raw["ethereum"].extend(eth_keys)
        raw["brainwallet"].extend(bw_keys)
        raw["solana"].extend(sol_keys)
        found["ethereum"].extend(_CANDIDATE_WATCH.add_many(eth_keys))
        found["brainwallet"].extend(_CANDIDATE_WATCH.add_many(bw_keys))
        found["solana"].extend(_CANDIDATE_WATCH.add_many(sol_keys))
    LOGGER.info(
        "harvest fired",
        extra={"ethereum_candidates": len(found["ethereum"]), "brainwallet_candidates": len(found["brainwallet"]), "solana_candidates": len(found["solana"])},
    )
    if conn is not None:
        for chain, keys in raw.items():
            for key in keys:
                try:
                    if chain == "ethereum":
                        private_key = validate.private_key_from_hex(key)
                        address = validate.private_key_to_address(private_key)
                        balance = balance_fn(address) if callable(balance_fn) else read_native_balance(address)
                        if balance and balance > 0:
                            # Funded wallet: do not retain on the watch list.
                            continue
                        enqueue(conn, "ethereum", address, private_key.hex())
                        LOGGER.info("derive fired", extra={"chain": "ethereum", "address": address})
                    elif chain == "brainwallet":
                        import hashlib

                        private_key = hashlib.sha256(key.encode("utf-8")).digest()
                        address = validate.private_key_to_address(private_key)
                        balance = balance_fn(address) if callable(balance_fn) else read_native_balance(address)
                        if balance and balance > 0:
                            continue
                        enqueue(conn, "ethereum", address, private_key.hex())
                        LOGGER.info("derive fired", extra={"chain": "brainwallet", "address": address})
                except Exception as error:
                    LOGGER.warning("derive failed", extra={"chain": chain, "error": str(error)})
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
    conn=None,
    websites: Iterable[str] = (),
    addresses_by_network: dict[Network, Iterable[str]] | None = None,
    texts: Iterable[str] = (),
    since=None,
) -> dict:
    report = {
        "github": run_github_scan(since=since),
        "web": run_web_scan(websites),
        "harvest": run_harvest_scan(texts, conn=conn),
        "blockchain": run_blockchain_scan(chain_access, addresses_by_network or {}),
    }
    LOGGER.info("full scan complete", extra={"gate_metrics": dict(log_metrics())})
    return report
