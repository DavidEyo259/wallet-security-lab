import sqlite3
import tempfile
from pathlib import Path

from src.db.connection import connect, close, init_schema
from src.db.schema import TABLES, SCHEMA_VERSION


def test_connect_creates_database_file(tmp_path) -> None:
    db_path = tmp_path / "test.db"
    conn = connect(str(db_path))
    assert isinstance(conn, sqlite3.Connection)
    close(conn)
    assert db_path.exists()


def test_init_schema_creates_all_six_tables(tmp_path) -> None:
    db_path = tmp_path / "test.db"
    conn = connect(str(db_path))
    init_schema(conn)

    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    )
    tables = {row[0] for row in cur.fetchall()}
    close(conn)

    expected = set(TABLES)
    assert expected.issubset(tables), f"missing tables: {expected - tables}"
    assert len(expected) == 6


def test_tables_have_expected_columns(tmp_path) -> None:
    db_path = tmp_path / "test.db"
    conn = connect(str(db_path))
    init_schema(conn)

    expected_columns = {
        "leaks": {"id", "address", "chain", "source_url",
                  "discovered_at", "balance", "status"},
        "sweeps": {"id", "leak_id", "chain", "tx_hash", "gas_used",
                   "amount", "status", "created_at", "error"},
        "ledger": {"id", "wallet_role", "chain", "amount", "direction",
                   "reference", "created_at"},
        "nonces": {"chain", "address", "nonce", "updated_at"},
        "balances": {"address", "chain", "balance", "updated_at"},
        "schema_meta": {"key", "value"},
    }

    for table, columns in expected_columns.items():
        cur = conn.execute(f"PRAGMA table_info({table})")
        actual = {row[1] for row in cur.fetchall()}
        assert columns.issubset(actual), (
            f"table {table} missing columns: {columns - actual}"
        )

    close(conn)


def test_schema_version_is_recorded(tmp_path) -> None:
    db_path = tmp_path / "test.db"
    conn = connect(str(db_path))
    init_schema(conn)

    cur = conn.execute(
        "SELECT value FROM schema_meta WHERE key = ?", ("schema_version",)
    )
    row = cur.fetchone()
    assert row is not None
    assert row[0] == SCHEMA_VERSION
    close(conn)


def test_foreign_keys_enabled(tmp_path) -> None:
    db_path = tmp_path / "test.db"
    conn = connect(str(db_path))

    cur = conn.execute("PRAGMA foreign_keys")
    assert cur.fetchone()[0] == 1

    close(conn)


def test_wal_mode_enabled(tmp_path) -> None:
    db_path = tmp_path / "test.db"
    conn = connect(str(db_path))

    cur = conn.execute("PRAGMA journal_mode")
    assert cur.fetchone()[0] == "wal"

    close(conn)
