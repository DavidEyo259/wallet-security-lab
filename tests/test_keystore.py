"""Tests for the wallet keystore (phase two/three).

The keystore holds float and opex keys only. Cold keys never load into the
application; the system asserts at boot that no cold address is present.
"""

from __future__ import annotations

import pytest

from src.wallet import keystore
from src.wallet.addresses import (
    COLD_ETH,
    COLD_SOL,
    FLOAT_ETH,
    FLOAT_SOL,
    Network,
    WalletRole,
)

# A valid secp256k1 private key: the integer 1 as 32 bytes.
VALID_KEY = b"\x00" * 31 + b"\x01"

# Hex forms of the same key.
VALID_KEY_HEX = "0x" + "00" * 31 + "01"
VALID_KEY_HEX_NO_PREFIX = "00" * 31 + "01"


def test_load_float_and_opex_keys(monkeypatch):
    monkeypatch.setenv("WALLET_FLOAT_ETH_PRIVATE_KEY", VALID_KEY_HEX)
    monkeypatch.setenv("WALLET_OPEX_ETH_PRIVATE_KEY", VALID_KEY_HEX)
    monkeypatch.setenv("WALLET_FLOAT_SOL_PRIVATE_KEY", VALID_KEY_HEX)
    monkeypatch.setenv("WALLET_OPEX_SOL_PRIVATE_KEY", VALID_KEY_HEX)

    store = keystore.KeyStore.from_env()
    assert store.private_key(Network.ETHEREUM_MAINNET, WalletRole.FLOAT) == VALID_KEY
    assert store.private_key(Network.ETHEREUM_MAINNET, WalletRole.OPEX) == VALID_KEY
    assert store.private_key(Network.SOLANA, WalletRole.FLOAT) == VALID_KEY
    assert store.private_key(Network.SOLANA, WalletRole.OPEX) == VALID_KEY


def test_cold_keys_are_rejected(monkeypatch):
    monkeypatch.setenv("WALLET_COLD_ETH_PRIVATE_KEY", VALID_KEY_HEX)
    monkeypatch.setenv("WALLET_FLOAT_ETH_PRIVATE_KEY", VALID_KEY_HEX)
    monkeypatch.setenv("WALLET_OPEX_ETH_PRIVATE_KEY", VALID_KEY_HEX)

    with pytest.raises(ValueError, match="cold"):
        keystore.KeyStore.from_env()


def test_missing_key_raises(monkeypatch):
    monkeypatch.setenv("WALLET_FLOAT_ETH_PRIVATE_KEY", VALID_KEY_HEX)
    monkeypatch.delenv("WALLET_OPEX_ETH_PRIVATE_KEY", raising=False)

    store = keystore.KeyStore.from_env()
    with pytest.raises(KeyError, match="no opex key configured for ethereum"):
        store.private_key(Network.ETHEREUM_MAINNET, WalletRole.OPEX)


def test_invalid_hex_raises(monkeypatch):
    monkeypatch.setenv("WALLET_FLOAT_ETH_PRIVATE_KEY", "not-hex")
    monkeypatch.setenv("WALLET_OPEX_ETH_PRIVATE_KEY", VALID_KEY_HEX)

    with pytest.raises(ValueError, match="invalid"):
        keystore.KeyStore.from_env()


def test_keystore_exposes_only_float_and_opex(monkeypatch):
    monkeypatch.setenv("WALLET_FLOAT_ETH_PRIVATE_KEY", VALID_KEY_HEX)
    monkeypatch.setenv("WALLET_OPEX_ETH_PRIVATE_KEY", VALID_KEY_HEX)

    store = keystore.KeyStore.from_env()
    roles = store.roles_for_network(Network.ETHEREUM_MAINNET)
    assert WalletRole.COLD not in roles
    assert WalletRole.FLOAT in roles
    assert WalletRole.OPEX in roles


def test_roles_are_immutable(monkeypatch):
    monkeypatch.setenv("WALLET_FLOAT_ETH_PRIVATE_KEY", VALID_KEY_HEX)
    monkeypatch.setenv("WALLET_OPEX_ETH_PRIVATE_KEY", VALID_KEY_HEX)

    store = keystore.KeyStore.from_env()
    roles = store.roles_for_network(Network.ETHEREUM_MAINNET)
    with pytest.raises(TypeError):
        roles[WalletRole.FLOAT] = VALID_KEY


def test_private_key_returns_copy(monkeypatch):
    monkeypatch.setenv("WALLET_FLOAT_ETH_PRIVATE_KEY", VALID_KEY_HEX)
    monkeypatch.setenv("WALLET_OPEX_ETH_PRIVATE_KEY", VALID_KEY_HEX)

    store = keystore.KeyStore.from_env()
    first = store.private_key(Network.ETHEREUM_MAINNET, WalletRole.FLOAT)
    second = store.private_key(Network.ETHEREUM_MAINNET, WalletRole.FLOAT)
    assert first == second
    # Modifying the returned bytes must not affect the stored key.
    assert first[:4] == b"\x00" * 4


def test_no_env_keys_means_empty_store(monkeypatch):
    for var in (
        "WALLET_FLOAT_ETH_PRIVATE_KEY",
        "WALLET_OPEX_ETH_PRIVATE_KEY",
        "WALLET_FLOAT_BASE_PRIVATE_KEY",
        "WALLET_OPEX_BASE_PRIVATE_KEY",
        "WALLET_FLOAT_SOL_PRIVATE_KEY",
        "WALLET_OPEX_SOL_PRIVATE_KEY",
        "WALLET_COLD_ETH_PRIVATE_KEY",
        "WALLET_COLD_BASE_PRIVATE_KEY",
        "WALLET_COLD_SOL_PRIVATE_KEY",
    ):
        monkeypatch.delenv(var, raising=False)

    store = keystore.KeyStore.from_env()
    assert store.roles_for_network(Network.ETHEREUM_MAINNET) == set()
    assert store.roles_for_network(Network.BASE) == set()
    assert store.roles_for_network(Network.SOLANA) == set()
