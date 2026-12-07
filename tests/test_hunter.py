"""Paper-mode harvester candidates and validation."""

import hashlib

from src.hunter import extract, patterns, validate
from src.hunter.candidates import CandidateWatchList, candidate_checksum
from src.hunter.gates import (
    METRICS,
    blocklist_gate,
    checksum_gate,
    context_gate,
    key_gate,
    wordlist_gate,
)


def test_integer_candidates_enabled():
    keys = list(patterns.integer_private_keys(limit=5))
    assert len(keys) == 5
    assert keys[0] == b"\x00" * 31 + b"\x01"


def test_brainwallet_candidates_enabled():
    phrase = "correct horse battery staple"
    assert list(patterns.brainwallet_private_keys([phrase])) == [
        hashlib.sha256(phrase.encode()).digest()
    ]


def test_extraction_enabled():
    found = list(extract.extract_ethereum_private_keys("0x" + "02" * 32))
    assert "0x" + "02" * 32 in found


def test_private_key_validation_and_address_derivation_enabled():
    key = b"\x00" * 31 + b"\x01"
    assert validate.is_valid_private_key(key)
    assert validate.private_key_to_address(key).startswith("0x")
    assert validate.private_key_from_hex("01" * 32) == b"\x01" * 32


def test_candidate_checksum_and_deduplication():
    watch = CandidateWatchList()
    assert candidate_checksum(" candidate ") == candidate_checksum("candidate")
    assert watch.add("candidate")
    assert not watch.add("candidate")


def test_harvest_enqueues_derived_address_and_private_key(db, caplog):
    from src.monitor import run_harvest_scan
    import logging

    key = "02" * 32
    with caplog.at_level(logging.INFO, logger="wallet_security_lab.monitor"):
        found = run_harvest_scan([f"PRIVATE_KEY={key}"], conn=db)

    row = db.execute("SELECT * FROM watched_wallets").fetchone()
    assert len(found["ethereum"]) == 1
    assert row["address"] == validate.private_key_to_address(b"\x02" * 32)
    assert row["key"] == key
    assert "harvest fired" in caplog.messages
    assert "derive fired" in caplog.messages


def test_precision_gates_reject_prose_and_accept_real_mnemonic_with_context():
    for key in METRICS:
        METRICS[key] = 0

    prose = "mnemonic: this is ordinary prose with exactly twelve words in this sentence"
    candidates = list(extract.extract_brainwallet_phrases(prose))
    assert candidates == []
    assert METRICS["not-wordlist"] > 0

    real = "legal winner thank year wave sausage worth useful legal winner thank yellow"
    text = "recovery phrase\n" + real
    assert list(extract.extract_brainwallet_phrases(text)) == [real]


def test_hardhat_mnemonic_is_blocklisted():
    mnemonic = "test test test test test test test test test test test junk"
    assert not blocklist_gate(mnemonic)
    assert list(extract.extract_brainwallet_phrases(
        "mnemonic:\n" + mnemonic
    )) == []


def test_unprefixed_hex_key_requires_private_key_label():
    key = "02" * 32
    assert not key_gate("wallet value", key)
    assert key_gate("PRIVATE_KEY=02" + "00" * 31, "02" * 32)
    assert list(extract.extract_ethereum_private_keys(key)) == []


def test_rejection_counters_are_emitted(caplog):
    from src.hunter import gates

    gates.reset_metrics()
    with caplog.at_level("INFO", logger="src.hunter.gates"):
        assert not wordlist_gate("this is ordinary prose with twelve words in it")
        assert not context_gate("legal winner thank year wave sausage worth useful legal winner thank yellow", 0)
        assert not checksum_gate("legal winner thank year wave sausage worth useful legal winner thank blue")
        assert not blocklist_gate("test test test test test test test test test test test junk")
        gates.log_metrics()

    reasons = {r.split("reason=")[1].split()[0] for r in caplog.messages if "reason=" in r}
    assert {"not-wordlist", "no-context", "bad-checksum", "blocklisted"} <= reasons
    assert gates.METRICS == {
        "not-wordlist": 1,
        "no-context": 1,
        "bad-checksum": 1,
        "blocklisted": 1,
    }


def test_blocklist_lives_in_a_file_not_inline():
    from src.hunter import gates

    assert gates.BLOCKLIST_PATH.exists()
    entries = gates.BLOCKLIST_PATH.read_text().splitlines()
    assert "test test test test test test test test test test test junk" in entries
    assert any(line.startswith("abandon abandon") for line in entries)


def test_bip39_wordlist_is_resolved_from_installed_package():
    from src.hunter import gates

    words = gates._wordlist_order()
    assert len(words) == 2048
    assert words[0] == "abandon"



def test_harvest_zero_balance_enqueues_row(db, monkeypatch):
    import src.monitor as mod
    from src.monitor import run_harvest_scan

    key = "02" * 32
    monkeypatch.setattr(mod, "read_native_balance", lambda a: 0.0)
    run_harvest_scan([f"PRIVATE_KEY={key}"], conn=db)
    assert db.execute("SELECT COUNT(*) c FROM watched_wallets").fetchone()["c"] == 1


def test_harvest_funded_balance_does_not_enqueue(db, monkeypatch):
    import src.monitor as mod
    from src.monitor import run_harvest_scan

    key = "02" * 32
    monkeypatch.setattr(mod, "read_native_balance", lambda a: 1.0)
    run_harvest_scan([f"PRIVATE_KEY={key}"], conn=db)
    assert db.execute("SELECT COUNT(*) c FROM watched_wallets").fetchone()["c"] == 0
