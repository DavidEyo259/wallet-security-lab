"""Append-only defensive observation ledger."""

from __future__ import annotations

import sqlite3

from src.utils.clock import utc_now


def append_entry(
    conn: sqlite3.Connection,
    wallet_role: str,
    chain: str,
    amount,
    direction: str,
    reference: str | None = None,
) -> int:
    """Append a ledger entry and return its id.

    How it fails: :class:`sqlite3.Error` propagates; the caller must not
    proceed with the money movement until the ledger write succeeds.
    """
    cur = conn.execute(
        "INSERT INTO ledger (wallet_role, chain, amount, direction, reference, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (wallet_role, chain, str(amount), direction, reference, utc_now()),
    )
    conn.commit()
    return int(cur.lastrowid)
