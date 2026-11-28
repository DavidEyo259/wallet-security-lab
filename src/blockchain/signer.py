"""EVM transaction signer backed by ``eth_account``.

Signs raw transactions with a private key loaded from a :class:`KeyStore`.
Broadcasting is the caller's responsibility; this module only produces
signed raw transaction bytes and the resulting transaction hash.
"""

from __future__ import annotations

from typing import Any

from eth_account import Account
from eth_account.signers.local import LocalAccount

from src.wallet.keystore import KeyStore, Network, WalletRole


class EthSigner:
    """Signs EVM native transfers using a private key from a KeyStore.

    How it fails: raises ``KeyError`` when no key is configured for the
    requested network/role; raises ``ValueError`` on malformed transaction
    parameters.
    """

    def __init__(self, keystore: KeyStore, network: Network, role: WalletRole) -> None:
        self._keystore = keystore
        self._network = network
        self._role = role
        self._account: LocalAccount | None = None

    def _account_cached(self) -> LocalAccount:
        if self._account is None:
            pk = self._keystore.private_key(self._network, self._role)
            self._account = Account.from_key(pk)
        return self._account

    @property
    def address(self) -> str:
        """Return the signer's checksummed address."""
        return self._account_cached().address

    def _tx_params(self, tx: dict[str, Any]) -> dict[str, Any]:
        params = {
            "nonce": int(tx["nonce"], 16) if isinstance(tx["nonce"], str) else int(tx["nonce"]),
            "gas": int(tx["gas"], 16) if isinstance(tx["gas"], str) else int(tx["gas"]),
            "gasPrice": int(tx["gasPrice"], 16) if isinstance(tx["gasPrice"], str) else int(tx["gasPrice"]),
            "to": tx["to"],
            "value": int(tx["value"], 16) if isinstance(tx["value"], str) else int(tx["value"]),
            "chainId": int(tx.get("chainId", tx.get("chain_id", 1))),
        }
        if tx.get("data"):
            params["data"] = tx["data"]
        return params

    def sign(self, tx: dict[str, Any]) -> bytes:
        """Sign a transaction dict and return the raw signed bytes."""
        account = self._account_cached()
        signed = account.sign_transaction(self._tx_params(tx))
        return signed.raw_transaction

    def sign_and_hash(self, tx: dict[str, Any]) -> tuple[bytes, str]:
        """Sign once and return (raw_bytes, tx_hash_hex)."""
        account = self._account_cached()
        signed = account.sign_transaction(self._tx_params(tx))
        return signed.raw_transaction, signed.hash.hex()
