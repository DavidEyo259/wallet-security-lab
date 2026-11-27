"""Extraction helpers.

Extracted values are simulation candidates only; they are never accepted as
credentials or used to sign or broadcast.
"""

from __future__ import annotations

import re
import json
from typing import Iterator

# A 256-bit Ethereum-style private key: 64 hex chars, optional 0x prefix.
_HEX_PRIVATE_KEY = re.compile(r"(?:0x)?[0-9a-fA-F]{64}")

# A BIP39 mnemonic: 12, 15, 18, 21 or 24 lowercase words.
_BIP39_WORD = r"[a-z0-9]{3,}"
_MNEMONIC = re.compile(
    r"\b(" + _BIP39_WORD + r"(?:\s+" + _BIP39_WORD + r"){" + r"11,14" + r"})\b"
)
# A Solana keypair serialized as a JSON array of 64 bytes (0..255).
_SOLANA_KEYPAIR = re.compile(r"\[\s*(?:\d{1,3}\s*,\s*){63}\d{1,3}\s*\]")


def extract_ethereum_private_keys(text: str) -> Iterator[str]:
    for match in _HEX_PRIVATE_KEY.finditer(text):
        yield match.group(0)


def extract_brainwallet_phrases(text: str) -> Iterator[str]:
    for match in _MNEMONIC.finditer(text):
        yield match.group(1)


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
