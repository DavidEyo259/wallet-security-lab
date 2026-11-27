"""Shared fixtures for the test suite."""

from __future__ import annotations

import pytest

from src.db.connection import connect, init_schema


@pytest.fixture
def db(tmp_path):
    """A fresh SQLite database with the six-table schema initialised."""
    db_path = tmp_path / "lab.db"
    conn = connect(str(db_path))
    init_schema(conn)
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture
def no_sleep(monkeypatch):
    """Replace time.sleep with a no-op so tests run without wall-clock delays."""
    import time

    monkeypatch.setattr(time, "sleep", lambda *args: None)
