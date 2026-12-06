"""SQLite connection management.

Opens a single connection per process, enables WAL mode and foreign keys,
and runs the schema on first use.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from src.db.schema import SCHEMA_SQL, SCHEMA_VERSION


def connect(db_path: str = ":memory:") -> sqlite3.Connection:
    """Open a SQLite connection with WAL mode and foreign keys enabled."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True) if db_path != ":memory:" else None
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    """Create all six tables and record the schema version."""
    for statement in SCHEMA_SQL:
        conn.execute(statement)
    conn.execute(
        "INSERT OR REPLACE INTO schema_meta (key, value) VALUES (?, ?)",
        ("schema_version", SCHEMA_VERSION),
    )
    conn.commit()


def close(conn: sqlite3.Connection) -> None:
    """Close the connection, rolling back any uncommitted transaction."""
    conn.close()
