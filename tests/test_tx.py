"""Transaction sending: paper (dry_run) and live (broadcast)."""

from src.blockchain.tx import SOLANA_FEE_LAMPORTS, TransactionSender
from src.wallet.addresses import FLOAT_ETH, OPEX_ETH


class FakeClient:
    def __init__(self):
        self.calls = []

    def call(self, method, params=None, endpoint=None):
        self.calls.append((method, params, endpoint))
        if method == "eth_estimateGas":
            return "0x5208"
        if method == "eth_gasPrice":
            return "0x1"
        if method == "eth_sendTransaction":
            return "0xlive-tx"
        raise AssertionError(f"unexpected RPC call: {method}")


def test_send_native_paper_when_dry_run(db):
    signed = []
    client = FakeClient()
    sender = TransactionSender(
        client, "ethereum", FLOAT_ETH, db,
        signer=lambda tx: signed.append(tx),
        dry_run=True,
    )
    tx_hash = sender.send_native(OPEX_ETH, 1000)
    assert tx_hash.startswith("0xpaper-")
    assert signed[0]["paper"] is True
    assert not any(call[0] == "eth_sendTransaction" for call in client.calls)


def test_send_native_broadcasts_when_live(db):
    signed = []
    client = FakeClient()
    sender = TransactionSender(
        client, "ethereum", FLOAT_ETH, db,
        signer=lambda tx: signed.append(tx),
        dry_run=False,
    )
    tx_hash = sender.send_native(OPEX_ETH, 1000)
    assert tx_hash == "0xlive-tx"
    assert signed[0]["paper"] is False
    assert any(call[0] == "eth_sendTransaction" for call in client.calls)


def test_solana_fee_constant():
    assert SOLANA_FEE_LAMPORTS == 5_000
