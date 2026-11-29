"""Precision gates for candidate extraction."""
from __future__ import annotations

import os
import re
import hashlib
from pathlib import Path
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


def _wordlist_order() -> list[str]:
    candidates = [
        Path("/home/ubuntu/wallet-security-lab/.venv/lib/python3.12/site-packages/eth_account/hdaccount/wordlist/english.txt"),
        Path("/tmp/wallet-security-lab-venv/lib/python3.12/site-packages/eth_account/hdaccount/wordlist/english.txt"),
    ]
    for p in candidates:
        try:
            return [w.strip() for w in p.read_text().splitlines() if w.strip()]
        except FileNotFoundError:
            continue
    return []


_WORD_ORDER = _wordlist_order()
_BIP39_WORDS = set(_WORD_ORDER)


def is_bip39_wordlist(words: Iterable[str]) -> bool:
    if not _BIP39_WORDS:
        for w in words:
            if not re.fullmatch(r"[a-z]+", w):
                return False
        return True
    for w in words:
        if w not in _BIP39_WORDS:
            return False
    return True


def wordlist_gate(mnemonic: str) -> bool:
    words = mnemonic.split()
    if not words or not is_bip39_wordlist(words):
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
    if key.startswith("0x") or key.startswith("0X"):
        return True
    if "PRIVATE_KEY" in line:
        return True
    METRICS["no-context"] += 1
    return False


def blocklist_gate(candidate: str) -> bool:
    if candidate.strip() in _load_blocklist():
        METRICS["blocklisted"] += 1
        return False
    return True


def _bip39_checksum_ok(mnemonic: str) -> bool:
    words = mnemonic.split()
    if len(words) not in (12, 15, 18, 21, 24):
        return False
    if not is_bip39_wordlist(words):
        return False
    idx_map = {w: i for i, w in enumerate(_WORD_ORDER)}
    try:
        bits = "".join(format(idx_map[w], "011b") for w in words)
    except KeyError:
        return False
    cs_bits = len(words) // 3
    ent_bits = len(bits) - cs_bits
    entropy = bits[:ent_bits]
    checksum = bits[ent_bits:]
    try:
        ent_bytes = int(entropy, 2).to_bytes(ent_bits // 8, "big")
    except ValueError:
        return False
    h = hashlib.sha256(ent_bytes).hexdigest()
    hash_bits = bin(int(h, 16))[2:].zfill(256)
    return checksum == hash_bits[:cs_bits]


def checksum_gate(mnemonic: str) -> bool:
    if not _bip39_checksum_ok(mnemonic):
        METRICS["bad-checksum"] += 1
        return False
    return True
