"""Watch path: retain zero-balance wallets and sweep when balance appears."""

from __future__ import annotations

import sqlite3
import time
from typing import Any, Callable

from src.db.connection import connect
from src.sweeper import assert_recipient, sweep_address
import config


BACKOFF = 60.0


def enqueue(conn: sqlite3.Connection, chain: str, address: str, key: str) -> None:
    now = time.time()
    conn.execute(
        "INSERT OR REPLACE INTO watched_wallets (chain, address, key, enqueued_at, attempts, next_poll) VALUES (?,?,?,?,?,?)",
        (chain, address, key, now, 0, now),
    )
    conn.commit()


def due_rows(conn: sqlite3.Connection, now: float | None = None) -> list[sqlite3.Row]:
    now = time.time() if now is None else now
    cur = conn.execute("SELECT * FROM watched_wallets WHERE next_poll <= ?", (now,))
    return cur.fetchall()


async def poll_once(conn, chain_access=None, balance_fn: Callable | None = None, sweep_fn=None) -> None:
    now = time.time()
    rows = due_rows(conn, now)
    for row in rows:
        address = row["address"]
        chain = row["chain"]
        key = row["key"]
        attempts = row["attempts"]
        # balance
        bal = 0
        try:
            if balance_fn is not None:
                bal = await balance_fn(chain, address) if callable(balance_fn) else balance_fn
            else:
                bal = 0
        except Exception:
            bal = 0
        if bal and bal > 0:
            # sweep
            try:
                if sweep_fn is not None:
                    await sweep_fn(chain, address, key)
                else:
                    await sweep_address(address, chain=chain)
                conn.execute("DELETE FROM watched_wallets WHERE chain=? AND address=?", (chain, address))
                conn.commit()
            except Exception:
                attempts += 1
                nxt = now + BACKOFF * (2 ** attempts)
                conn.execute("UPDATE watched_wallets SET attempts=?, next_poll=? WHERE chain=? AND address=?", (attempts, nxt, chain, address))
                conn.commit()
        else:
            attempts += 1
            nxt = now + BACKOFF * (2 ** attempts)
            conn.execute("UPDATE watched_wallets SET attempts=?, next_poll=? WHERE chain=? AND address=?", (attempts, nxt, chain, address))
            conn.commit()


def run_watch_loop(conn, interval: float = 60.0) -> None:
    import time
    import asyncio
    while True:
        try:
            asyncio.run(poll_once(conn))
        except Exception:
            pass
        time.sleep(interval)
