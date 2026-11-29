"""Read-only website scanner for leaked wallet material."""
from __future__ import annotations

import urllib.request
from typing import Iterable
from src.hunter import extract
from src.hunter.gates import METRICS
from src.utils.logging import get_logger

LOGGER = get_logger("wallet_security_lab.scout.web")
DEFAULT_TIMEOUT = 15.0
DEFAULT_USER_AGENT = "wallet-security-lab"


def fetch_text(url: str, *, timeout: float = DEFAULT_TIMEOUT) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": DEFAULT_USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = response.read()
    return data.decode("utf-8", "replace")


def scan_text(text: str, *, source: str = "<inline>") -> dict[str, list]:
    findings = {
        "source": source,
        "ethereum_private_keys": list(extract.extract_ethereum_private_keys(text)),
        "brainwallet_phrases": list(extract.extract_brainwallet_phrases(text)),
        "solana_keypairs": [kp for kp in extract.extract_solana_keypairs(text)],
    }
    return findings


def scan_url(url: str, *, timeout: float = DEFAULT_TIMEOUT) -> dict[str, list]:
    try:
        text = fetch_text(url, timeout=timeout)
    except Exception as error:  # noqa: BLE001
        LOGGER.warning("website fetch failed", extra={"url": url, "error": str(error)})
        return {"source": url, "error": str(error), "ethereum_private_keys": [],
                "brainwallet_phrases": [], "solana_keypairs": []}
    result = scan_text(text, source=url)
    LOGGER.info("website scan complete", extra={"url": url,
                "eth_keys": len(result["ethereum_private_keys"]),
                "phrases": len(result["brainwallet_phrases"]),
                "solana": len(result["solana_keypairs"]),
                **METRICS})
    return result


def scan_websites(urls: Iterable[str], *, timeout: float = DEFAULT_TIMEOUT) -> list[dict[str, list]]:
    return [scan_url(url, timeout=timeout) for url in urls]
