import pytest

from src.wallet.addresses import (
    COLD_BASE,
    COLD_ETH,
    COLD_SOL,
    FLOAT_BASE,
    FLOAT_ETH,
    FLOAT_SOL,
    OPEX_BASE,
    OPEX_ETH,
    Network,
    WalletRole,
    WALLETS,
    build_wallet_registry,
    validate_address,
    validate_base_address,
    validate_ethereum_address,
    validate_solana_address,
)


def test_valid_ethereum_and_base_addresses() -> None:
    assert validate_ethereum_address(COLD_ETH) == COLD_ETH
    assert validate_base_address(COLD_BASE) == COLD_BASE
    assert validate_address(Network.BASE, OPEX_BASE) == OPEX_BASE


def test_valid_solana_addresses() -> None:
    assert validate_solana_address(COLD_SOL) == COLD_SOL
    assert validate_solana_address(FLOAT_SOL) == FLOAT_SOL


@pytest.mark.parametrize(
    ("validator", "address"),
    [
        (validate_ethereum_address, "0x1234"),
        (validate_base_address, "0x" + "g" * 40),
        (validate_solana_address, "not-a-solana-address"),
        (validate_solana_address, "1" * 31),
    ],
)
def test_invalid_addresses_are_rejected(validator, address: str) -> None:
    with pytest.raises(ValueError):
        validator(address)


def test_wallet_roles_are_assigned_per_network_and_immutable() -> None:
    assert WALLETS[Network.ETHEREUM_MAINNET] == {
        WalletRole.COLD: COLD_ETH,
        WalletRole.OPEX: OPEX_ETH,
        WalletRole.FLOAT: FLOAT_ETH,
    }
    assert WALLETS[Network.BASE] == {
        WalletRole.COLD: COLD_BASE,
        WalletRole.OPEX: OPEX_BASE,
        WalletRole.FLOAT: FLOAT_BASE,
    }
    assert WALLETS[Network.SOLANA] == {
        WalletRole.COLD: COLD_SOL,
        WalletRole.FLOAT: FLOAT_SOL,
    }
    assert WalletRole.OPEX not in WALLETS[Network.SOLANA]

    with pytest.raises(TypeError):
        WALLETS[Network.BASE][WalletRole.COLD] = COLD_ETH
    with pytest.raises(TypeError):
        WALLETS[Network.BASE] = WALLETS[Network.ETHEREUM_MAINNET]


def test_optional_solana_opex_address() -> None:
    no_opex_registry = build_wallet_registry()
    with_opex_registry = build_wallet_registry(COLD_SOL)

    assert WalletRole.OPEX not in no_opex_registry[Network.SOLANA]
    assert with_opex_registry[Network.SOLANA][WalletRole.OPEX] == COLD_SOL
    with pytest.raises(ValueError):
        build_wallet_registry("invalid")
