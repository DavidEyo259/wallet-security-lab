import importlib

import pytest


@pytest.mark.parametrize(
    ("module_path", "expected_gap"),
    (("src.scout.github", 6), ("src.scouts.grepapp", 15)),
)
def test_scout_enforces_minimum_gap(module_path, expected_gap, monkeypatch):
    module = importlib.import_module(module_path)
    now = [100.0]
    sleeps = []

    def fake_sleep(duration):
        sleeps.append(duration)
        now[0] += duration

    monkeypatch.setattr(module.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(module, "_last_call", None)
    module._wait_for_min_gap(fake_sleep)

    now[0] += expected_gap - 2
    module._wait_for_min_gap(fake_sleep)

    assert module.MIN_GAP == expected_gap
    assert sleeps == [2]
