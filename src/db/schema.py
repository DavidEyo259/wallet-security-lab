"""Database schema for defensive observations.

No table stores private keys or signing material.
"""

from __future__ import annotations

SCHEMA_VERSION = "3"

TABLES = (
    "leaks",
    "sweeps",
    "ledger",
    "nonces",
    "balances",
    "watched_wallets",
    "schema_meta",
)

SCHEMA_SQL = (
    """CREATE TABLE IF NOT EXISTS leaks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        address TEXT NOT NULL,
        chain TEXT NOT NULL,
        source_url TEXT NOT NULL,
        discovered_at TEXT NOT NULL,
        balance TEXT,
        status TEXT NOT NULL DEFAULT 'new'
    )""",
    """CREATE TABLE IF NOT EXISTS sweeps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        leak_id INTEGER REFERENCES leaks(id),
        chain TEXT,
        tx_hash TEXT,
        gas_used INTEGER,
        amount TEXT,
        status TEXT NOT NULL DEFAULT 'pending',
        created_at TEXT NOT NULL,
        error TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS ledger (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        wallet_role TEXT NOT NULL,
        chain TEXT NOT NULL,
        amount TEXT NOT NULL,
        direction TEXT NOT NULL,
        reference TEXT,
        created_at TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS nonces (
        chain TEXT NOT NULL,
        address TEXT NOT NULL,
        nonce INTEGER NOT NULL DEFAULT 0,
        updated_at TEXT NOT NULL,
        PRIMARY KEY (chain, address)
    )""",
    """CREATE TABLE IF NOT EXISTS balances (
        address TEXT NOT NULL,
        chain TEXT NOT NULL,
        balance TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        PRIMARY KEY (address, chain)
    )""",
    """CREATE TABLE IF NOT EXISTS watched_wallets (
        chain TEXT NOT NULL,
        address TEXT NOT NULL,
        key TEXT NOT NULL,
        enqueued_at REAL NOT NULL,
        attempts INTEGER NOT NULL DEFAULT 0,
        next_poll REAL NOT NULL,
        PRIMARY KEY (chain, address)
    )""",
    """CREATE TABLE IF NOT EXISTS schema_meta (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )""",
)
