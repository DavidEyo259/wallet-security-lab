"""Application clock.

All timestamps are UTC and rendered as ISO-8601 with a trailing ``Z``.
``_now`` is module level so tests can freeze time by monkeypatching
``src.utils.clock._now``.
"""

from __future__ import annotations

import datetime as _dt

_now = _dt.datetime.now


def utc_now() -> str:
    """Return the current UTC time as ``YYYY-MM-DDTHH:MM:SSZ``."""
    return _now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
