"""Wallet keystore (phase two/three).

Holds float and opex private keys only. Cold keys never load into the
application; constructing a KeyStore asserts that no cold-address key is
present in the environment, so a compromised box exposes the float and nothing
else.

Keys are read from environment variables:

* ``WALLET_FLOAT_<NETWORK>_PRIVATE_KEY``
* ``WALLET_OPEX_<NETWORK>_PRIVATE_KEY``

where ``<NETWORK>`` is one of ETH, BASE, SOL.  Values are 32-byte secp256k1
private keys encoded as 64 hex characters with an optional ``0x`` prefix.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping

from src.wallet.addresses import Network, WalletRole

# Cold-key environment variables that must never be present.
_COLD_ENV_VARS = (
    "WALLET_COLD_ETH_PRIVATE_KEY",
    "WALLET_COLD_BASE_PRIVATE_KEY",
    "WALLET_COLD_SOL_PRIVATE_KEY",
)

# Network -> (float env var, opex env var).
_KEY_ENV_VARS: Mapping[Network, tuple[str, str]] = {
    Network.ETHEREUM_MAINNET: (
        "WALLET_FLOAT_ETH_PRIVATE_KEY",
        "WALLET_OPEX_ETH_PRIVATE_KEY",
    ),
    Network.BASE: (
        "WALLET_FLOAT_BASE_PRIVATE_KEY",
        "WALLET_OPEX_BASE_PRIVATE_KEY",
    ),
    Network.SOLANA: (
        "WALLET_FLOAT_SOL_PRIVATE_KEY",
        "WALLET_OPEX_SOL_PRIVATE_KEY",
    ),
}

_HEX_KEY = __import__("re").compile(r"^(0x)?[0-9a-fA-F]{64}$")


def _parse_hex_key(value: str, source: str) -> bytes:
    """Parse a 64-hex-character private key (optional ``0x`` prefix)."""
    if not _HEX_KEY.fullmatch(value):
        raise ValueError(f"invalid private key in {source}: expected 64 hex characters")
    return bytes.fromhex(value.removeprefix("0x").removeprefix("0X"))


@dataclass(frozen=True)
class KeyStore:
    """Immutable in-memory keystore of float and opex private keys.

    How it fails: raises ``ValueError`` at construction if any cold-key
    environment variable is set, or if any configured key is not a valid
    256-bit hex private key.  Missing keys raise ``KeyError`` on lookup.
    """

    _keys: Mapping[Network, Mapping[WalletRole, bytes]] = field(
        default_factory=dict, repr=False
    )

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "_keys",
            MappingProxyType(
                {
                    network: MappingProxyType(roles)
                    for network, roles in dict(self._keys).items()
                }
            ),
        )

    @classmethod
    def from_env(cls) -> "KeyStore":
        """Build a keystore from environment variables.

        How it fails: raises ``ValueError`` if any cold-key env var is present
        (cold keys must never load), or if any configured key fails hex
        validation.
        """
        for cold_var in _COLD_ENV_VARS:
            if os.environ.get(cold_var):
                raise ValueError(
                    f"cold key must never be loaded: {cold_var} is set"
                )

        keys: dict[Network, dict[WalletRole, bytes]] = {}
        for network, (float_var, opex_var) in _KEY_ENV_VARS.items():
            roles: dict[WalletRole, bytes] = {}
            for role, var in ((WalletRole.FLOAT, float_var), (WalletRole.OPEX, opex_var)):
                value = os.environ.get(var)
                if value is None or value == "":
                    continue
                roles[role] = _parse_hex_key(value, var)
            if roles:
                keys[network] = roles
        return cls(_keys=keys)

    def roles_for_network(self, network: Network) -> set[WalletRole]:
        """Return the wallet roles that have keys on ``network``."""
        return set(self._keys.get(Network(network), {}))

    def private_key(self, network: Network, role: WalletRole) -> bytes:
        """Return a copy of the private key for ``network`` and ``role``.

        How it fails: raises ``KeyError`` when no key is configured for the
        given network and role.
        """
        roles = self._keys.get(Network(network))
        if roles is None or role not in roles:
            raise KeyError(f"no {role.value} key configured for {network.value}")
        return bytes(roles[role])
