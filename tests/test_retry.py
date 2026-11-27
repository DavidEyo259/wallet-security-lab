import pytest

from src.utils.retry import (
    DEFAULT_BASE_DELAY,
    DEFAULT_MAX_DELAY,
    DEFAULT_MAX_RETRIES,
    RetryError,
    call,
)


def test_first_attempt_success() -> None:
    calls = 0

    def target():
        nonlocal calls
        calls += 1
        return "ok"

    assert call(target) == "ok"
    assert calls == 1


def test_args_and_kwargs_are_forwarded() -> None:
    def target(a, b, scale=1):
        return (a + b) * scale

    assert call(target, 2, 3, scale=10) == 50


def test_retries_then_succeeds() -> None:
    sleeps = []
    invocations = 0

    def target():
        nonlocal invocations
        invocations += 1
        if invocations < 3:
            raise ValueError("transient")
        return "ok"

    assert call(target, sleep=lambda d: sleeps.append(d)) == "ok"
    assert invocations == 3
    assert len(sleeps) == 2
    assert 0 <= sleeps[0] <= DEFAULT_BASE_DELAY
    assert 0 <= sleeps[1] <= DEFAULT_BASE_DELAY * 2


def test_exhaustion_reraises_last_exception() -> None:
    sleeps = []

    def target():
        raise RuntimeError("boom")

    with pytest.raises(RetryError, match=f"failed after {DEFAULT_MAX_RETRIES + 1} attempts") as excinfo:
        call(target, max_retries=DEFAULT_MAX_RETRIES, sleep=lambda d: sleeps.append(d))

    assert len(sleeps) == DEFAULT_MAX_RETRIES
    assert isinstance(excinfo.value.last_exception, RuntimeError)
    assert str(excinfo.value.last_exception) == "boom"
