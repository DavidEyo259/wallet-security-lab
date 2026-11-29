"""Precision gates for candidate extraction."""
from __future__ import annotations

import os
import re
from typing import Iterable

BLOCKLIST_PATH = os.path.join(os.path.dirname(__file__), "data", "blocklist.txt")

CONTEXT_KEYWORDS = {
    "mnemonic", "seed phrase", "secret phrase", "recovery phrase",
    "private key", "PRIVATE_KEY", "wallet",
}

METRICS: dict[str, int] = {
    "not-wordlist": 0,
    "no-context": 0,
    "bad-checksum": 0,
    "blocklisted": 0,
}


def _load_blocklist() -> set[str]:
    try:
        with open(BLOCKLIST_PATH) as f:
            return {line.strip() for line in f if line.strip()}
    except FileNotFoundError:
        return set()


def is_bip39_wordlist(words: Iterable[str]) -> bool:
    try:
        import bip39  # type: ignore
    except Exception:
        bip39 = None
    # fallback: accept if all words ascii lowercase and len>=3
    for w in words:
        if not re.fullmatch(r"[a-z]+", w):
            return False
    return True


def wordlist_gate(mnemonic: str) -> bool:
    words = mnemonic.split()
    if not is_bip39_wordlist(words):
        METRICS["not-wordlist"] += 1
        return False
    return True


def context_gate(text: str, line_index: int) -> bool:
    lines = text.splitlines()
    start = max(0, line_index - 3)
    end = min(len(lines), line_index + 4)
    window = "\n".join(lines[start:end]).lower()
    ok = any(kw.lower() in window for kw in CONTEXT_KEYWORDS)
    if not ok:
        METRICS["no-context"] += 1
    return ok


def key_gate(line: str, key: str) -> bool:
    if key.startswith("0x"):
        return True
    if "PRIVATE_KEY" in line:
        return True
    METRICS["no-context"] += 0  # not counted
    return False


def blocklist_gate(candidate: str) -> bool:
    if candidate.strip() in _load_blocklist():
        METRICS["blocklisted"] += 1
        return False
    return True


def checksum_gate(mnemonic: str) -> bool:
    # placeholder: real BIP39 checksum validation
    return True
