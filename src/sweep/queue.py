"""Generic priority queue retained for defensive monitoring jobs."""

from __future__ import annotations

import dataclasses
import heapq
from typing import Any, Generic, TypeVar

T = TypeVar("T")


@dataclasses.dataclass(frozen=True)
class SweepJob:
    chain: str
    address: str
    priority: int


class PriorityQueue(Generic[T]):
    """A priority queue of items ordered by priority, highest first."""

    def __init__(self) -> None:
        self._heap: list[tuple[int, int, T]] = []
        self._counter = 0

    def push(self, item: T, priority: int | None = None) -> None:
        """Push ``item`` with the given priority.

        If ``priority`` is omitted and the item is a :class:`SweepJob`, its
        own priority is used.
        """
        if priority is None:
            priority = getattr(item, "priority", 0)
        heapq.heappush(self._heap, (-priority, self._counter, item))
        self._counter += 1

    def interrupt(self, item: T, priority: int | None = None) -> None:
        """Promote ``item`` so it is popped next, interrupting everything else.

        When ``priority`` is omitted the item is given a priority above every
        item currently in the queue.
        """
        top_neg = min(entry[0] for entry in self._heap) if self._heap else 0
        # entry[0] is the negated priority; a more negative value pops first.
        new_neg = top_neg - 1
        if priority is not None:
            new_neg = -priority
        heapq.heappush(self._heap, (new_neg, self._counter, item))
        self._counter += 1

    def pop(self) -> T | None:
        """Pop and return the highest-priority item, or ``None`` if empty."""
        if not self._heap:
            return None
        _, _, item = heapq.heappop(self._heap)
        return item

    def is_empty(self) -> bool:
        return len(self._heap) == 0

    def __len__(self) -> int:
        return len(self._heap)

    def __bool__(self) -> bool:
        return not self.is_empty()
