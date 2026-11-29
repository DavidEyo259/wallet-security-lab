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
