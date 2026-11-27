"""Paper-mode private-key simulation helpers."""

from __future__ import annotations

import re

from eth_account import Account
from eth_keys import keys as _eth_keys

from src.wallet.addresses import validate_ethereum_address

# secp256k1 curve order, as defined by SEC 2.
SECP256K1_ORDER = int(
    "FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141",
    16,
)

_HEX_PRIVATE_KEY = re.compile(r"^(0x)?[0-9a-fA-F]{64}$")


def is_valid_private_key(private_key: bytes) -> bool:
    if not isinstance(private_key, (bytes, bytearray)):
        raise TypeError("private_key must be bytes")
    if len(private_key) != 32:
        return False
    value = int.from_bytes(private_key, "big")
    return 1 <= value < SECP256K1_ORDER


def private_key_to_address(private_key: bytes) -> str:
    if not is_valid_private_key(private_key):
        raise ValueError("invalid secp256k1 private key")
    return Account.from_key(bytes(private_key)).address


def private_key_from_hex(hex_str: str) -> bytes:
    if not isinstance(hex_str, str) or not _HEX_PRIVATE_KEY.fullmatch(hex_str):
        raise ValueError("private key must be 64 hex characters, optional 0x prefix")
    return bytes.fromhex(hex_str.removeprefix("0x").removeprefix("0X"))


def is_profanity_address(address: str) -> bool:
    """Return ``True`` if an address looks Profanity-signed.

    An address carries the Profanity signature when any single character
    appears three or more times within its last eight characters.

    How it fails: raises ``ValueError`` if the address is not a valid
    Ethereum-compatible address.
    """
    validate_ethereum_address(address)
    tail = address[-8:]
    for character in set(tail):
        if tail.count(character) >= 3:
            return True
    return False
