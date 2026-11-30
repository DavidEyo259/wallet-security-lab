import sqlite3, time, asyncio
from src.db.connection import connect, init_schema
from src.watch import enqueue, due_rows, poll_once


def test_enqueue_persists_across_reopen(tmp_path):
    db = tmp_path / "w.db"
    conn = connect(str(db)); init_schema(conn)
    enqueue(conn, "ethereum", "0xabc", "key")
    conn.close()
    conn2 = connect(str(db)); init_schema(conn2)
    rows = conn2.execute("SELECT * FROM watched_wallets").fetchall()
    assert len(rows) == 1
    assert rows[0]["address"] == "0xabc"
    conn2.close()


def test_poll_selects_only_due_rows(tmp_path):
    conn = connect(":memory:"); init_schema(conn)
    enqueue(conn, "ethereum", "0xabc", "key")
    # make not due
    conn.execute("UPDATE watched_wallets SET next_poll=? WHERE address='0xabc'", (time.time()+1000,))
    conn.commit()
    assert due_rows(conn) == []
    # due
    conn.execute("UPDATE watched_wallets SET next_poll=? WHERE address='0xabc'", (time.time()-1,))
    conn.commit()
    assert len(due_rows(conn)) == 1


def test_balance_triggers_sweep(tmp_path):
    conn = connect(":memory:"); init_schema(conn)
    enqueue(conn, "ethereum", "0xabc", "key")
    swept = []
    async def bal(chain, addr): return 5
    async def sw(chain, addr, key): swept.append((chain, addr))
    asyncio.run(poll_once(conn, balance_fn=bal, sweep_fn=sw))
    assert swept == [("ethereum", "0xabc")]
    assert conn.execute("SELECT COUNT(*) c FROM watched_wallets").fetchone()["c"] == 0


def test_failure_doubles_backoff(tmp_path):
    conn = connect(":memory:"); init_schema(conn)
    enqueue(conn, "ethereum", "0xabc", "key")
    async def bal(chain, addr): return 0
    before = conn.execute("SELECT next_poll FROM watched_wallets").fetchone()["next_poll"]
    asyncio.run(poll_once(conn, balance_fn=bal))
    after = conn.execute("SELECT next_poll, attempts FROM watched_wallets").fetchone()
    assert after["attempts"] == 1
    assert after["next_poll"] > before


def test_success_deletes(tmp_path):
    conn = connect(":memory:"); init_schema(conn)
    enqueue(conn, "ethereum", "0xabc", "key")
    async def bal(chain, addr): return 10
    async def sw(chain, addr, key): pass
    asyncio.run(poll_once(conn, balance_fn=bal, sweep_fn=sw))
    assert conn.execute("SELECT COUNT(*) c FROM watched_wallets").fetchone()["c"] == 0
