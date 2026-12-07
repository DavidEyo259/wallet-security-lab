"""Collapsed collection addresses and live-sweep gating."""

import asyncio

import pytest

from src import sweeper
from src.wallet.addresses import (
    COLD_BASE,
    COLD_ETH,
    FLOAT_BASE,
    FLOAT_ETH,
    OPEX_BASE,
    OPEX_ETH,
    WALLETS,
    Network,
    WalletRole,
)

FLOAT = "0x8827B559451E1851612C7E0fa72f745772EfBee6"
DUMMY_PK = "0x" + "11" * 32


def test_every_evm_role_points_at_the_collection_wallet():
    for constant in (COLD_ETH, OPEX_ETH, FLOAT_ETH, COLD_BASE, OPEX_BASE, FLOAT_BASE):
        assert constant == FLOAT
    assert set(WALLETS[Network.ETHEREUM_MAINNET].values()) == {FLOAT}
    assert set(WALLETS[Network.BASE].values()) == {FLOAT}
    assert WalletRole.OPEX in WALLETS[Network.BASE]


def test_live_sweep_requires_live_mode(monkeypatch):
    monkeypatch.setattr(sweeper.settings, "live_mode", False)
    with pytest.raises(RuntimeError, match="LIVE_MODE"):
        asyncio.run(sweeper.sweep_native(None, FLOAT, FLOAT, DUMMY_PK, dry_run=False))


def test_live_address_sweep_requires_live_mode(monkeypatch):
    monkeypatch.setattr(sweeper.settings, "live_mode", False)
    with pytest.raises(RuntimeError, match="LIVE_MODE"):
        asyncio.run(sweeper.sweep_address(FLOAT, dry_run=False))


def test_sweep_is_allowed_once_live_mode_is_enabled(monkeypatch):
    # live_mode true + dry_run false must not be rejected by the gate; the
    # guard is the only thing under test, so fail later at the RPC/pk stage.
    monkeypatch.setattr(sweeper.settings, "live_mode", True)
    with pytest.raises((ValueError, RuntimeError)) as error:
        asyncio.run(sweeper.sweep_address(FLOAT, dry_run=False))
    assert "LIVE_MODE" not in str(error.value)
