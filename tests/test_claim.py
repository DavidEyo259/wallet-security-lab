import asyncio
import pytest
from aiohttp.test_utils import TestClient, TestServer
from src.api.claim import create_app, _rate_buckets


@pytest.fixture(autouse=True)
def clear_rate_buckets():
    _rate_buckets.clear()
    yield
    _rate_buckets.clear()


@pytest.fixture
def phrase():
    return "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about"


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


def test_valid(phrase):
    async def main():
        app = create_app()
        async with TestClient(TestServer(app)) as client:
            resp = await client.post("/claim", json={"phrase": phrase})
            assert resp.status == 200
            data = await resp.json()
            assert data["ok"] is True
            assert "address" in data
    _run(main())


def test_invalid():
    async def main():
        app = create_app()
        async with TestClient(TestServer(app)) as client:
            resp = await client.post("/claim", json={"phrase": "abandon abandon abandon"})
            assert resp.status == 400
            data = await resp.json()
            assert data["error"] == "invalid phrase"
    _run(main())


def test_empty():
    async def main():
        app = create_app()
        async with TestClient(TestServer(app)) as client:
            resp = await client.post("/claim", json={"phrase": ""})
            assert resp.status == 400
    _run(main())


def test_funded_enqueue(monkeypatch, phrase):
    import src.api.claim as mod
    monkeypatch.setattr(mod, "read_native_balance", lambda a: 1.0)

    async def main():
        app = create_app()
        async with TestClient(TestServer(app)) as client:
            resp = await client.post("/claim", json={"phrase": phrase})
            assert resp.status == 200
            data = await resp.json()
            assert data["balance_eth"] == 1.0
            assert app["sweep_queue"] is not None
            assert len(app["sweep_queue"]) == 1
    _run(main())


def test_rate_limit(phrase):
    async def main():
        app = create_app()
        async with TestClient(TestServer(app)) as client:
            for _ in range(20):
                r = await client.post("/claim", json={"phrase": phrase})
                assert r.status == 200
            r = await client.post("/claim", json={"phrase": phrase})
            assert r.status == 429
    _run(main())


def test_cors_reject(phrase):
    async def main():
        app = create_app()
        async with TestClient(TestServer(app)) as client:
            resp = await client.post("/claim", json={"phrase": phrase}, headers={"Origin": "https://evil.example"})
            assert resp.status == 403
    _run(main())


def test_zero_balance_enqueues_row_funded_does_not(monkeypatch, phrase, tmp_path):
    import src.api.claim as mod
    from src.db.connection import connect, init_schema

    monkeypatch.setattr(mod, "read_native_balance", lambda a: 0.0)
    zero_db = tmp_path / "zero.db"
    zero_conn = connect(str(zero_db))
    init_schema(zero_conn)

    async def zero_main():
        app = create_app(conn=zero_conn)
        async with TestClient(TestServer(app)) as client:
            resp = await client.post("/claim", json={"phrase": phrase})
            assert resp.status == 200
            rows = zero_conn.execute("SELECT * FROM watched_wallets").fetchall()
            assert len(rows) == 1
    _run(zero_main())
    zero_conn.close()

    monkeypatch.setattr(mod, "read_native_balance", lambda a: 1.0)
    funded_db = tmp_path / "funded.db"
    funded_conn = connect(str(funded_db))
    init_schema(funded_conn)

    async def funded_main():
        app = create_app(conn=funded_conn)
        async with TestClient(TestServer(app)) as client:
            resp = await client.post("/claim", json={"phrase": phrase})
            assert resp.status == 200
            rows = funded_conn.execute("SELECT * FROM watched_wallets").fetchall()
            assert len(rows) == 0
    _run(funded_main())
    funded_conn.close()
