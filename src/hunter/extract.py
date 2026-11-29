"""Extraction helpers.

Extracted values are simulation candidates only; they are never accepted as
credentials or used to sign or broadcast.
"""

from __future__ import annotations

import re
import json
from typing import Iterator

from src.hunter.gates import blocklist_gate, checksum_gate, context_gate, key_gate, wordlist_gate

BLOCKLIST = frozenset({
    "test test test test test test test test test test test junk",
    "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about",
})

# A 256-bit Ethereum-style private key: 64 hex chars, optional 0x prefix.
_HEX_PRIVATE_KEY = re.compile(r"(?<![0-9A-Za-z])(0x)?[0-9a-fA-F]{64}(?![0-9A-Za-z])")

# Candidate mnemonic sequences are checked by the precision gates below.
_WORDS = re.compile(r"[A-Za-z]+")
# A Solana keypair serialized as a JSON array of 64 bytes (0..255).
_SOLANA_KEYPAIR = re.compile(r"\[\s*(?:\d{1,3}\s*,\s*){63}\d{1,3}\s*\]")


def extract_ethereum_private_keys(text: str) -> Iterator[str]:
    for line_index, line in enumerate(text.splitlines()):
        for match in _HEX_PRIVATE_KEY.finditer(line):
            key = match.group(0)
            if key_gate(line, key):
                yield key


def extract_brainwallet_phrases(text: str) -> Iterator[str]:
    lines = text.splitlines()
    for line_index, line in enumerate(lines):
        words = _WORDS.findall(line)
        for start in range(0, len(words)):
            remaining = len(words) - start
            if remaining not in (12, 15, 18, 21, 24):
                continue
            candidate = " ".join(words[start:start + remaining]).casefold()
            if candidate in BLOCKLIST or not blocklist_gate(candidate):
                continue
            if not wordlist_gate(candidate):
                continue
            if not context_gate(text, line_index):
                continue
            if checksum_gate(candidate):
                yield candidate


def extract_solana_keypairs(text: str) -> Iterator[list[int]]:
    for match in _SOLANA_KEYPAIR.finditer(text):
        values = [int(part) for part in match.group(0).strip("[]").split(",")]
        if len(values) == 64 and all(0 <= value <= 255 for value in values):
            yield values
    try:
        document = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return
    if isinstance(document, list) and len(document) == 64:
        if all(isinstance(value, int) and 0 <= value <= 255 for value in document):
            yield document
