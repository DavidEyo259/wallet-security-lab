"""Retry behaviour with jittered exponential backoff.

Every outbound call is retried up to ``max_retries`` times.  Delays grow
exponentially and receive full jitter (uniformly chosen from ``[0,
delay]``) so competing callers do not thump a failing host in unison.
``sleep`` is injectable so tests run without touching the wall clock.
"""

from __future__ import annotations

import random
import time
from typing import Callable, TypeVar

T = TypeVar("T")

DEFAULT_MAX_RETRIES = 3
DEFAULT_BASE_DELAY = 0.5
DEFAULT_MAX_DELAY = 30.0


class RetryError(Exception):
    """Raised when every attempt has failed.

    ``last_exception`` holds the exception from the final attempt.
    """

    def __init__(self, message: str, last_exception: Exception | None = None) -> None:
        super().__init__(message)
        self.last_exception = last_exception


def _jittered_delay(attempt: int, base_delay: float, max_delay: float) -> float:
    backoff = min(base_delay * (2 ** attempt), max_delay)
    return random.uniform(0.0, backoff)


def call(
    func: Callable[..., T],
    *args,
    max_retries: int = DEFAULT_MAX_RETRIES,
    base_delay: float = DEFAULT_BASE_DELAY,
    max_delay: float = DEFAULT_MAX_DELAY,
    sleep: Callable[[float], None] = time.sleep,
    **kwargs,
) -> T:
    """Call ``func(*args, **kwargs)``, retrying with jittered backoff.

    The first attempt plus ``max_retries`` retries are made.  How it
    fails: if every attempt raises, the last exception is wrapped in
    :class:`RetryError` and re-raised with ``last_exception`` set.
    """
    last_exception: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return func(*args, **kwargs)
        except Exception as error:  # noqa: BLE001 - any transport error is retried
            last_exception = error
            if attempt == max_retries:
                break
            sleep(_jittered_delay(attempt, base_delay, max_delay))
    assert last_exception is not None
    raise RetryError(f"failed after {max_retries + 1} attempts", last_exception) from last_exception
