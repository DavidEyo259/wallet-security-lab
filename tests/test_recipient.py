import asyncio

import pytest

import config
from src.config.settings import Settings, settings
from src.sweeper import assert_recipient, broadcast_raw_transaction

COLLECTION_ADDRESS = "0x0000000000000000000000000000000000000001"
OTHER_ADDRESS = "0x0000000000000000000000000000000000000002"


def test_collection_config_loads_environment_values(monkeypatch):
    monkeypatch.setenv("COLLECTION_ADDRESS", COLLECTION_ADDRESS)
    monkeypatch.setenv("DUST_THRESHOLD", "10")
    monkeypatch.setenv("GAS_RESERVE", "20")
    monkeypatch.setenv("PER_TX_CAP", "30")
    monkeypatch.setenv("DRY_RUN", "true")

    monkeypatch.setenv("COLLECTION_ADDRESS", "0x1234567890123456789012345678901234567890")

    config = Settings()

    assert config.collection_address == "0x1234567890123456789012345678901234567890"
    assert config.dry_run is True
    assert config.dust_threshold == 10
    assert config.gas_reserve == 20
    assert config.per_tx_cap == 30


def test_assert_recipient_accepts_collection_address():
    assert_recipient(COLLECTION_ADDRESS, COLLECTION_ADDRESS)


def test_assert_recipient_rejects_other_address():
    with pytest.raises(ValueError):
        assert_recipient(OTHER_ADDRESS, COLLECTION_ADDRESS)


def test_broadcast_refuses_non_collection_recipient(monkeypatch):
    class FakeEth:
        def __init__(self):
            self.broadcasts = []

        async def send_raw_transaction(self, raw_transaction):
            self.broadcasts.append(raw_transaction)

    class FakeWeb3:
        def __init__(self):
            self.eth = FakeEth()

    web3 = FakeWeb3()
    monkeypatch.setattr(settings, "collection_address", COLLECTION_ADDRESS)
    monkeypatch.setattr(config, "COLLECTION_ADDRESS", COLLECTION_ADDRESS)

    with pytest.raises(ValueError, match="COLLECTION_ADDRESS"):
        asyncio.run(broadcast_raw_transaction(web3, b"transaction", OTHER_ADDRESS))

    assert web3.eth.broadcasts == []


def test_broadcast_accepts_collection_recipient(monkeypatch):
    class FakeEth:
        def __init__(self):
            self.broadcasts = []

        async def send_raw_transaction(self, raw_transaction):
            self.broadcasts.append(raw_transaction)
            return "tx-hash"

    class FakeWeb3:
        def __init__(self):
            self.eth = FakeEth()

    web3 = FakeWeb3()
    monkeypatch.setattr(settings, "collection_address", COLLECTION_ADDRESS)
    monkeypatch.setattr(config, "COLLECTION_ADDRESS", COLLECTION_ADDRESS)

    result = asyncio.run(
        broadcast_raw_transaction(web3, b"transaction", COLLECTION_ADDRESS)
    )

    assert result == "tx-hash"
    assert web3.eth.broadcasts == [b"transaction"]


def test_broadcast_uses_config_collection_address(monkeypatch):
    class FakeEth:
        async def send_raw_transaction(self, raw_transaction):
            raise AssertionError("must not broadcast")

    class FakeWeb3:
        eth = FakeEth()

    monkeypatch.setattr(config, "COLLECTION_ADDRESS", COLLECTION_ADDRESS)
    monkeypatch.setattr(settings, "collection_address", OTHER_ADDRESS)

    with pytest.raises(ValueError, match="COLLECTION_ADDRESS"):
        asyncio.run(broadcast_raw_transaction(FakeWeb3(), b"transaction", OTHER_ADDRESS))
