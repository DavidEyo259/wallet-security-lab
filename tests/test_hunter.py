"""Paper-mode harvester candidates and validation."""

import hashlib

from src.hunter import extract, patterns, validate
from src.hunter.candidates import CandidateWatchList, candidate_checksum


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
