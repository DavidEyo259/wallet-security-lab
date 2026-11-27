import re

from src.treasury.ledger import append_entry

_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def test_append_entry_writes_row(db):
    entry_id = append_entry(db, "float", "ethereum", "1234.5", "top_up", "ref-1")

    assert entry_id == 1
    row = db.execute("SELECT * FROM ledger WHERE id = ?", (entry_id,)).fetchone()
    assert row["wallet_role"] == "float"
    assert row["chain"] == "ethereum"
    assert row["amount"] == "1234.5"
    assert row["direction"] == "top_up"
    assert row["reference"] == "ref-1"
    assert _ISO.match(row["created_at"]) is not None


def test_append_entry_increments_and_defaults_reference(db):
    first = append_entry(db, "opex", "base", "0", "balance_unavailable")
    second = append_entry(db, "opex", "base", "0", "balance_unavailable")
    assert second == first + 1
    row = db.execute("SELECT reference FROM ledger WHERE id = ?", (second,)).fetchone()
    assert row["reference"] is None
