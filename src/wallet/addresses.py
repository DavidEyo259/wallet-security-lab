"""Immutable wallet address registry."""

from __future__ import annotations

import re
from enum import Enum
from types import MappingProxyType
from typing import Mapping


class Network(str, Enum):
    """Supported mainnet networks."""

    ETHEREUM_MAINNET = "ethereum"
    BASE = "base"
    SOLANA = "solana"


class WalletRole(str, Enum):
    """Named wallet roles used by the monitoring application."""

    COLD = "cold"
    OPEX = "opex"
    FLOAT = "float"


COLD_ETH = "0x8827B559451E1851612C7E0fa72f745772EfBee6"
OPEX_ETH = "0x8827B559451E1851612C7E0fa72f745772EfBee6"
FLOAT_ETH = "0x8827B559451E1851612C7E0fa72f745772EfBee6"

COLD_BASE = "0x8827B559451E1851612C7E0fa72f745772EfBee6"
OPEX_BASE = "0x8827B559451E1851612C7E0fa72f745772EfBee6"
FLOAT_BASE = "0x8827B559451E1851612C7E0fa72f745772EfBee6"

COLD_SOL = "EZDANJ7ydpsewYXqEqyTFfjcFwMFjpYnStH7cpguPfMR"
FLOAT_SOL = "3Ait9qKo53bCYdJcf3zEHu5563A1WdeJV5kg1PRkiWbz"
OPEX_SOL: str | None = None

WalletMap = Mapping[Network, Mapping[WalletRole, str]]

_EVM_ADDRESS = re.compile(r"^0x[0-9a-fA-F]{40}$")
_BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def validate_ethereum_address(address: str) -> str:
    """Return a syntactically valid EVM address or raise ``ValueError``."""
    if not isinstance(address, str) or not _EVM_ADDRESS.fullmatch(address):
        raise ValueError("Invalid Ethereum-compatible address")
    return address


def validate_base_address(address: str) -> str:
    """Validate an address used on Base (EVM address syntax)."""
    if not isinstance(address, str) or not _EVM_ADDRESS.fullmatch(address):
        raise ValueError("Invalid Base address")
    return address


def validate_solana_address(address: str) -> str:
    """Validate a Base58-encoded 32-byte Solana public key."""
    if not isinstance(address, str) or not address:
        raise ValueError("Invalid Solana address")
    value = 0
    for character in address:
        digit = _BASE58_ALPHABET.find(character)
        if digit < 0:
            raise ValueError("Invalid Solana address")
        value = value * 58 + digit

    decoded = value.to_bytes((value.bit_length() + 7) // 8, "big") if value else b""
    decoded = b"\0" * (len(address) - len(address.lstrip("1"))) + decoded
    if len(decoded) != 32:
        raise ValueError("Invalid Solana address")
    return address


def validate_address(network: Network, address: str) -> str:
    """Validate an address against its network's address syntax."""
    validators = {
        Network.ETHEREUM_MAINNET: validate_ethereum_address,
        Network.BASE: validate_base_address,
        Network.SOLANA: validate_solana_address,
    }
    try:
        validator = validators[Network(network)]
    except (ValueError, KeyError) as error:
        raise ValueError("Unsupported network") from error
    return validator(address)


def build_wallet_registry(opex_sol: str | None = OPEX_SOL) -> WalletMap:
    """Build a deeply immutable registry, optionally including OPEX on Solana."""
    ethereum = {
        WalletRole.COLD: validate_ethereum_address(COLD_ETH),
        WalletRole.OPEX: validate_ethereum_address(OPEX_ETH),
        WalletRole.FLOAT: validate_ethereum_address(FLOAT_ETH),
    }
    base = {
        WalletRole.COLD: validate_base_address(COLD_BASE),
        WalletRole.OPEX: validate_base_address(OPEX_BASE),
        WalletRole.FLOAT: validate_base_address(FLOAT_BASE),
    }
    solana = {
        WalletRole.COLD: validate_solana_address(COLD_SOL),
        WalletRole.FLOAT: validate_solana_address(FLOAT_SOL),
    }
    if opex_sol is not None:
        solana[WalletRole.OPEX] = validate_solana_address(opex_sol)

    return MappingProxyType(
        {
            Network.ETHEREUM_MAINNET: MappingProxyType(ethereum),
            Network.BASE: MappingProxyType(base),
            Network.SOLANA: MappingProxyType(solana),
        }
    )


WALLETS: WalletMap = build_wallet_registry()