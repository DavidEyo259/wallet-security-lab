import re
from datetime import datetime, timezone

from src.utils.clock import utc_now

_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def test_utc_now_is_iso8601_with_z() -> None:
    assert _ISO.match(utc_now()) is not None


def test_utc_now_rounds_trips() -> None:
    value = utc_now()
    parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    assert parsed.replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc)


def test_utc_now_can_be_frozen(monkeypatch) -> None:
    fixed = datetime(2026, 11, 25, 3, 56, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("src.utils.clock._now", lambda tz: fixed)
    assert utc_now() == "2026-11-25T03:56:00Z"
