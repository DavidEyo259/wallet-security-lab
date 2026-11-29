"""Candidate checksum, dedupe, and watch-list helpers."""

from __future__ import annotations

import hashlib
import time
from typing import Iterable


def candidate_checksum(value: str) -> str:
    """Return a stable digest without retaining the candidate plaintext."""
    return hashlib.sha256(value.strip().encode("utf-8")).hexdigest()


class CandidateWatchList:
    """In-memory dedupe store for candidates observed during a process."""

    def __init__(self) -> None:
        self._seen: dict[str, float] = {}

    def add(self, value: str) -> bool:
        digest = candidate_checksum(value)
        if digest in self._seen:
            return False
        self._seen[digest] = time.time()
        return True

    def contains(self, value: str) -> bool:
        return candidate_checksum(value) in self._seen

    def add_many(self, values: Iterable[str]) -> list[str]:
        return [value for value in values if self.add(value)]
