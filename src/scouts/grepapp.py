"""grep.app code search scout.

Fetches candidate code snippets from grep.app and feeds them through the
existing private-key extractor. Results are checksummed and deduplicated.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import threading
import time
from typing import Callable, Iterator
from urllib.parse import urlencode

from src.hunter.extract import (
    extract_brainwallet_phrases,
    extract_ethereum_private_keys,
    extract_solana_keypairs,
)
from src.utils.retry import (
    DEFAULT_BASE_DELAY,
    DEFAULT_MAX_DELAY,
    DEFAULT_MAX_RETRIES,
    call as retry_call,
)

API_URL = "https://grep.app/api/search"
MIN_GAP = 15
_last_call: float | None = None
_rate_limit_lock = threading.Lock()


def _wait_for_min_gap(sleep: Callable[[float], None] | None = None) -> None:
    global _last_call
    if sleep is None:
        sleep = time.sleep
    with _rate_limit_lock:
        now = time.monotonic()
        if _last_call is not None:
            remaining = MIN_GAP - (now - _last_call)
            if remaining > 0:
                sleep(remaining)
        _last_call = time.monotonic()


def build_search_url(query: str) -> str:
    """Build the grep.app API URL for a query."""
    return f"{API_URL}?{urlencode({'q': query})}"


def _fetch_json(url: str, timeout: float = 15.0) -> dict:
    def attempt():
        _wait_for_min_gap()
        conn = http.client.HTTPSConnection("grep.app", timeout=timeout)
        try:
            conn.request("GET", url.split("grep.app", 1)[-1], headers={
                "Accept": "application/json",
                "User-Agent": "wallet-lab/1.0",
            })
            response = conn.getresponse()
            body = response.read().decode("utf-8", "replace")
            if response.status >= 400:
                raise RuntimeError(f"HTTP {response.status}")
            return json.loads(body)
        finally:
            conn.close()
    return retry_call(attempt, max_retries=DEFAULT_MAX_RETRIES,
                      base_delay=DEFAULT_BASE_DELAY, max_delay=DEFAULT_MAX_DELAY)


def _snippets_from_hits(payload: dict) -> Iterator[str]:
    hits = payload.get("hits", payload.get("results", []))
    if isinstance(hits, dict):
        hits = hits.get("hits", [])
    if not isinstance(hits, list):
        return
    for hit in hits:
        if not isinstance(hit, dict):
            continue
        snippet = hit.get("snippet") or hit.get("content") or hit.get("text")
        if isinstance(snippet, str):
            yield snippet
        elif isinstance(snippet, dict):
            for v in snippet.values():
                if isinstance(v, str):
                    yield v


def _checksum(candidate: str) -> str:
    return hashlib.sha256(candidate.encode("utf-8")).hexdigest()


def fetch_candidates(query: str = "private key", seen: set[str] | None = None) -> list[str]:
    """Fetch snippets, extract candidates, checksum + dedupe, return new ones."""
    if seen is None:
        seen = set()
    url = build_search_url(query)
    payload = _fetch_json(url)
    found: list[str] = []
    for snippet in _snippets_from_hits(payload):
        for key in extract_ethereum_private_keys(snippet):
            c = _checksum(key)
            if c not in seen:
                seen.add(c)
                found.append(key)
        for phrase in extract_brainwallet_phrases(snippet):
            c = _checksum(phrase)
            if c not in seen:
                seen.add(c)
                found.append(phrase)
        for kp in extract_solana_keypairs(snippet):
            text = json.dumps(kp)
            c = _checksum(text)
            if c not in seen:
                seen.add(c)
                found.append(text)
    return found


def iter_grepapp_blobs(query: str = "private key") -> Iterator[str]:
    """Yield candidate strings (same shape as github blobs) for the extractor."""
    for candidate in fetch_candidates(query):
        yield candidate
