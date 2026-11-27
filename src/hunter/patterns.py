"""Candidate generation.

Generated values are simulation inputs only and are never stored or used for
real signing or broadcasting.
"""

from __future__ import annotations

import hashlib
import itertools
from typing import Iterable, Iterator

DEFAULT_INTEGER_LIMIT = 100_000
DEFAULT_MAX_WORDS = 3
UINT32_SPACE = 2**32


def _to_bytes32(value: int) -> bytes:
    """Encode a non-negative integer as a 32-byte big-endian value."""
    return value.to_bytes(32, "big")


def integer_private_keys(limit: int = DEFAULT_INTEGER_LIMIT) -> Iterator[bytes]:
    if limit < 1:
        raise ValueError("limit must be at least one")
    for value in range(1, limit + 1):
        yield value.to_bytes(32, "big")


def brainwallet_private_keys(phrases: Iterable[str]) -> Iterator[bytes]:
    for phrase in phrases:
        yield hashlib.sha256(phrase.encode("utf-8")).digest()


def word_combination_private_keys(
    words: Iterable[str], max_words: int = DEFAULT_MAX_WORDS
) -> Iterator[bytes]:
    word_list = list(words)
    if not word_list or max_words < 1:
        return
    for count in range(1, max_words + 1):
        for combo in itertools.product(word_list, repeat=count):
            yield hashlib.sha256(" ".join(combo).encode("utf-8")).digest()


def profanity_seed_candidates() -> Iterator[int]:
    for seed in range(UINT32_SPACE):
        yield seed
