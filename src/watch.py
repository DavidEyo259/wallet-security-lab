"""Watch path: retain zero-balance wallets and sweep when balance appears."""

from __future__ import annotations

import sqlite3
import time
import asyncio
import logging
from typing import Any, Callable

from src.db.connection import close, connect, init_schema
from src.config.settings import settings
from src.sweeper import assert_recipient, sweep_address
from src.wallet.addresses import Network
import config


BACKOFF = 60.0
LOGGER = logging.getLogger("wallet_security_lab.watch")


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
    assert_recipient(settings.collection_address, config.COLLECTION_ADDRESS)
    now = time.time()
    rows = due_rows(conn, now)
    LOGGER.info("watch fired", extra={"due_wallets": len(rows)})
    for row in rows:
        address = row["address"]
        chain = row["chain"]
        key = row["key"]
        attempts = row["attempts"]
        bal = 0
        try:
            if balance_fn is not None:
                if callable(balance_fn):
                    result = balance_fn(chain, address)
                    bal = await result if asyncio.iscoroutine(result) else result
            elif chain_access is not None:
                bal = chain_access.check_balance(Network(chain), address)
            else:
                bal = 0
            LOGGER.info("watch balance check", extra={"chain": chain, "address": address, "balance": bal})
        except Exception as error:
            LOGGER.warning("watch balance check failed", extra={"chain": chain, "address": address, "error": str(error)})
            bal = 0
        if bal and bal > 0:
            try:
                if sweep_fn is not None:
                    await sweep_fn(chain, address, key)
                else:
                    await sweep_address(address, chain=chain, private_key=key)
                conn.execute("DELETE FROM watched_wallets WHERE chain=? AND address=?", (chain, address))
                conn.commit()
            except Exception as error:
                LOGGER.warning("watch sweep failed", extra={"chain": chain, "address": address, "error": str(error)})
                attempts += 1
                nxt = now + BACKOFF * (2 ** attempts)
                conn.execute("UPDATE watched_wallets SET attempts=?, next_poll=? WHERE chain=? AND address=?", (attempts, nxt, chain, address))
                conn.commit()
        else:
            attempts += 1
            nxt = now + BACKOFF * (2 ** attempts)
            conn.execute("UPDATE watched_wallets SET attempts=?, next_poll=? WHERE chain=? AND address=?", (attempts, nxt, chain, address))
            conn.commit()


def run_watch_loop(conn=None, interval: float = 60.0, chain_access=None, running=None) -> None:
    owns_connection = conn is None
    if owns_connection:
        conn = connect()
        init_schema(conn)
    try:
        LOGGER.info("watch loop opened db session")
        while running() if running is not None else True:
            try:
                asyncio.run(poll_once(conn, chain_access=chain_access))
            except Exception as error:
                LOGGER.warning("watch loop failed", extra={"error": str(error)})
            time.sleep(interval)
    finally:
        if owns_connection:
            close(conn)
