"""Gas estimation and serialised transaction sending.

Each entry point documents how it fails. When ``dry_run`` is true nothing is
broadcast; when false, transactions are sent for real.
"""

from __future__ import annotations

import sqlite3
import threading
from typing import Callable

from src.blockchain.rpc import RpcClient, RpcError
from src.utils.clock import utc_now

SOLANA_FEE_LAMPORTS = 5_000

Signer = Callable[[dict], bytes]


def estimate_gas(client: RpcClient, from_address: str, to_address: str, value_wei: int) -> int:
    """Estimate gas units for an EVM native transfer.

    How it fails: propagates :class:`RpcError` when the node errors, and
    raises :class:`ValueError` when the result cannot be parsed.  The
    caller aborts; nothing is signed or broadcast.
    """
    params = [{"from": from_address, "to": to_address, "value": hex(value_wei)}]
    result = client.call("eth_estimateGas", params)
    try:
        return int(result, 16)
    except (TypeError, ValueError) as error:
        raise ValueError(f"unparseable gas estimate: {result!r}") from error


def gas_price(client: RpcClient) -> int:
    """Return the current gas price in wei.

    How it fails: propagates :class:`RpcError`; raises :class:`ValueError`
    on an unparseable result.
    """
    result = client.call("eth_gasPrice")
    try:
        return int(result, 16)
    except (TypeError, ValueError) as error:
        raise ValueError(f"unparseable gas price: {result!r}") from error


class TransactionSender:
    """Transaction sender.

    Estimates and optionally invokes a supplied signer for simulation, and
    broadcasts when ``dry_run`` is false.
    """

    def __init__(
        self,
        client: RpcClient,
        chain: str,
        from_address: str,
        conn: sqlite3.Connection,
        *,
        signer: Signer | None = None,
        dry_run: bool = True,
        lock: threading.Lock | None = None,
    ) -> None:
        self.client = client
        self.chain = chain
        self.from_address = from_address
        self.conn = conn
        self.signer = signer
        self.dry_run = dry_run
        self._lock = lock or threading.Lock()

    def _stored_nonce(self) -> int:
        row = self.conn.execute(
            "SELECT nonce FROM nonces WHERE chain = ? AND address = ?",
            (self.chain, self.from_address),
        ).fetchone()
        return int(row[0]) if row is not None else 0

    def _persist_nonce(self, nonce: int) -> None:
        self.conn.execute(
            "INSERT INTO nonces (chain, address, nonce, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(chain, address) DO UPDATE SET nonce = excluded.nonce, updated_at = excluded.updated_at",
            (self.chain, self.from_address, nonce, utc_now()),
        )
        self.conn.commit()

    def _refresh_nonce_from_chain(self) -> int:
        result = self.client.call("eth_getTransactionCount", [self.from_address, "latest"])
        nonce = int(result, 16)
        self._persist_nonce(nonce)
        return nonce

    def send_native(self, to_address: str, value_wei: int) -> str:
        """Send a native transfer and persist the nonce.

        When ``dry_run`` is true the transfer is simulated and a paper hash
        (``0xpaper-...``) is returned without broadcasting. When ``dry_run``
        is false the transaction is broadcast via ``eth_sendTransaction``.
        """
        with self._lock:
            nonce = self._stored_nonce()
            gas = estimate_gas(self.client, self.from_address, to_address, value_wei)
            price = gas_price(self.client)
            tx = {
                "chain": self.chain,
                "from": self.from_address,
                "to": to_address,
                "value": hex(value_wei),
                "gas": hex(gas),
                "gasPrice": hex(price),
                "nonce": hex(nonce),
                "paper": self.dry_run,
            }
            if self.signer is not None:
                self.signer(tx)
            if not self.dry_run:
                broadcast = self.client.call(
                    "eth_sendTransaction",
                    [tx],
                )
                tx_hash = broadcast
            else:
                tx_hash = f"0xpaper-{self.chain}-{nonce:x}"
            self._persist_nonce(nonce + 1)
            return tx_hash
