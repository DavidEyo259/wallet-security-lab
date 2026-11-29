"""Precision gates for candidate extraction.

Every candidate that leaves the extractor has passed all four gates:

* ``wordlist_gate``  - every word is in the BIP39 English wordlist.
* ``context_gate``   - a wallet keyword sits within 3 lines of the candidate.
* ``key_gate``       - a 64-hex key is ``0x``-prefixed or carries a label.
* ``blocklist_gate`` - the candidate is not a known-empty constant.

Rejections are counted in :data:`METRICS` and logged, one record per reason.
Candidates remain simulation inputs only and are never used to sign.
"""

from __future__ import annotations

import hashlib
import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Mapping

log = logging.getLogger(__name__)

# Blocklist lives beside this module so edits do not require code changes.
BLOCKLIST_PATH = Path(__file__).with_name("data") / "blocklist.txt"

CONTEXT_KEYWORDS = (
    "mnemonic",
    "seed phrase",
    "secret phrase",
    "recovery phrase",
    "private key",
    "private_key",
    "privatekey",
    "wallet",
)

# Rejection reasons, as required by the precision spec.
METRICS: dict[str, int] = {
    "not-wordlist": 0,
    "no-context": 0,
    "bad-checksum": 0,
    "blocklisted": 0,
}


def _record(reason: str, detail: str) -> None:
    """Increment a rejection counter and log it once."""
    METRICS[reason] = METRICS.get(reason, 0) + 1
    log.info("reject reason=%s count=%d detail=%s", reason, METRICS[reason], detail[:120])


def reset_metrics() -> None:
    for key in METRICS:
        METRICS[key] = 0


def log_metrics() -> Mapping[str, int]:
    """Emit a summary line per rejection reason and return the snapshot."""
    for reason, count in METRICS.items():
        log.info("gate-metric reason=%s count=%d", reason, count)
    return dict(METRICS)


@lru_cache(maxsize=1)
def _blocklist() -> frozenset[str]:
    try:
        lines = BLOCKLIST_PATH.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        log.warning("blocklist missing at %s; rejecting nothing on blocklist gate", BLOCKLIST_PATH)
        return frozenset()
    return frozenset(normalize(" ".join(line.split())) for line in lines if line.strip())


@lru_cache(maxsize=1)
def _wordlist_order() -> tuple[str, ...]:
    """Return the BIP39 English wordlist in index order.

    Resolved from the installed ``eth_account`` package rather than a hardcoded
    absolute path, so the wheel location can move without breaking the gate.
    """
    try:
        import eth_account  # local import keeps module import cheap

        path = Path(eth_account.__file__).parent / "hdaccount" / "wordlist" / "english.txt"
        return tuple(
            word.strip() for word in path.read_text(encoding="utf-8").splitlines() if word.strip()
        )
    except (ImportError, OSError) as exc:  # pragma: no cover - dependency invariant
        log.error("BIP39 wordlist unavailable: %s", exc)
        return ()


@lru_cache(maxsize=1)
def _bip39_set() -> frozenset[str]:
    return frozenset(_wordlist_order())


def normalize(text: str) -> str:
    return " ".join(text.lower().split())


def is_bip39_wordlist(words: Iterable[str]) -> bool:
    """True only when *every* word is a BIP39 English word."""
    vocabulary = _bip39_set()
    if not vocabulary:  # fail closed if the list could not be loaded
        return False
    return all(word in vocabulary for word in words)


def wordlist_gate(mnemonic: str) -> bool:
    words = mnemonic.split()
    if not words:
        _record("not-wordlist", mnemonic)
        return False
    for word in words:
        if word not in _bip39_set():
            _record("not-wordlist", word)
            return False
    return True


_CONTEXT_RE = re.compile(
    r"(?<![\w])(" + "|".join(re.escape(k) for k in CONTEXT_KEYWORDS) + r")(?![\w])",
    re.IGNORECASE,
)


def _has_context(lines: list[str], line_index: int) -> bool:
    start = max(0, line_index - 3)
    end = min(len(lines), line_index + 1 + 3)
    return any(_CONTEXT_RE.search(line) for line in lines[start:end])


def context_gate(text: str, line_index: int) -> bool:
    if _has_context(text.splitlines(), line_index):
        return True
    _record("no-context", f"line {line_index}")
    return False


_LABEL_RE = re.compile(r"(private[\s_-]?key|PRIVATE_KEY)", re.IGNORECASE)


def key_gate(line: str, key: str) -> bool:
    """A 64-hex key is accepted only when ``0x``-prefixed or labelled."""
    if key.lower().startswith("0x"):
        return True
    if _LABEL_RE.search(line):
        return True
    _record("no-context", "unlabelled key")
    return False


def blocklist_gate(candidate: str) -> bool:
    if normalize(candidate) in _blocklist():
        _record("blocklisted", candidate)
        return False
    return True


def _bip39_checksum_ok(mnemonic: str) -> bool:
    words = mnemonic.split()
    if len(words) not in (12, 15, 18, 21, 24):
        return False
    order = _wordlist_order()
    if not order:
        return False
    index = {word: i for i, word in enumerate(order)}
    try:
        bits = "".join(format(index[word], "011b") for word in words)
    except KeyError:
        return False
    checksum_bits = len(words) // 3
    entropy_bits = bits[:-checksum_bits]
    checksum = bits[-checksum_bits:]
    entropy = int(entropy_bits, 2).to_bytes(len(entropy_bits) // 8, "big")
    digest = hashlib.sha256(entropy).digest()
    expected = bin(int.from_bytes(digest, "big"))[2:].zfill(256)[:checksum_bits]
    return checksum == expected


def checksum_gate(mnemonic: str) -> bool:
    if _bip39_checksum_ok(mnemonic):
        return True
    _record("bad-checksum", mnemonic)
    return False
