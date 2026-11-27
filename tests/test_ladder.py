"""Tests for the treasury ladder (phase five)."""

from __future__ import annotations

import pytest

from src.treasury.ladder import Ladder


class TestLadderPhase:
    def test_phase_zero_is_native_only(self):
        assert Ladder(gross_cents=0).phase == 0
        assert Ladder(gross_cents=2499).phase == 0

    def test_phase_thresholds(self):
        assert Ladder(gross_cents=2500).phase == 1
        assert Ladder(gross_cents=5999).phase == 1
        assert Ladder(gross_cents=6000).phase == 2
        assert Ladder(gross_cents=14999).phase == 2
        assert Ladder(gross_cents=15000).phase == 3
        assert Ladder(gross_cents=39999).phase == 3
        assert Ladder(gross_cents=40000).phase == 4

    def test_phase_is_monotonic_in_gross(self):
        phases = [Ladder(gross_cents=g).phase for g in range(0, 50001, 1000)]
        assert phases == sorted(phases)


class TestLadderIncreaseCooldown:
    def test_can_increase_after_six_hours(self):
        ladder = Ladder(gross_cents=6000, last_increase_at=0)
        assert ladder.can_increase(now=6 * 3600) is True
        assert ladder.can_increase(now=6 * 3600 - 1) is False

    def test_can_increase_without_previous_increase(self):
        assert Ladder(gross_cents=6000).can_increase(now=0) is True

    def test_record_increase_advances_cooldown(self):
        ladder = Ladder(gross_cents=6000)
        ladder.record_increase(at=1000)
        assert ladder.can_increase(now=1000 + 6 * 3600 - 1) is False
        assert ladder.can_increase(now=1000 + 6 * 3600) is True


class TestLadderDisarm:
    def test_ladder_disarm_calculation_enabled(self):
        assert Ladder().should_disarm(
            float_cents=999,
            losing_streak=0,
            opex_daily_cents=1000,
            treasury_cents=10000,
            rpc_error_rate=0.05,
        ) is True
