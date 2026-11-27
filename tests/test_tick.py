"""Sweep tick."""

from src.sweep.tick import run_tick


class FakeChainAccess:
    def __init__(self, balance):
        self.balance = balance

    def check_balance(self, chain, address):
        return self.balance


class FakeSender:
    def __init__(self):
        self.sent = []

    def send_native(self, to_address, value_wei):
        self.sent.append((to_address, value_wei))
        return "0xpaper-tx"


class FakeLedger:
    def __init__(self):
        self.entries = []

    def append(self, *args):
        self.entries.append(args)


def test_sweep_runs_and_records(db):
    sender = FakeSender()
    ledger = FakeLedger()
    result = run_tick(
        chain="ethereum",
        address="0xabc",
        chain_access=FakeChainAccess(10**18),
        sender=sender,
        ledger=ledger,
        destination="0xdst",
        gas_cost=10**15,
    )
    assert result.status == "swept"
    assert result.tx_hash == "0xpaper-tx"
    assert len(sender.sent) == 1
    assert len(ledger.entries) == 1
