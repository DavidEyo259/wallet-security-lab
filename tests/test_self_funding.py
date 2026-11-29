import asyncio
from unittest.mock import AsyncMock

from eth_account import Account

from src import sweeper


PRIVATE_KEY = "0x" + "1" * 64
SOURCE = Account.from_key(PRIVATE_KEY).address
GAS_COST = sweeper.GAS_LIMIT * 100


def test_source_wallet_self_funding_avoids_funding_transaction(monkeypatch):
    build_funding = AsyncMock()
    monkeypatch.setattr(sweeper, "build_funding_transaction", build_funding)

    funding, skip_candidate = asyncio.run(
        sweeper.prepare_funding_transaction(
            None,
            PRIVATE_KEY,
            SOURCE,
            GAS_COST * 3,
            100,
            2,
        )
    )

    assert funding is None
    assert not skip_candidate
    build_funding.assert_not_awaited()


def test_empty_gas_wallet_skips_candidate_without_building_funding(monkeypatch):
    build_funding = AsyncMock()
    monkeypatch.setattr(sweeper, "build_funding_transaction", build_funding)
    eth = type("Eth", (), {"get_balance": AsyncMock(return_value=0)})()
    w3 = type("Web3", (), {"eth": eth})()

    funding, skip_candidate = asyncio.run(
        sweeper.prepare_funding_transaction(
            w3,
            PRIVATE_KEY,
            SOURCE,
            GAS_COST * 2,
            100,
            2,
        )
    )

    assert funding is None
    assert skip_candidate
    build_funding.assert_not_awaited()
