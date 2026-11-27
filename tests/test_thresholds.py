"""Tests for the sweep threshold table (phase four)."""

from __future__ import annotations

from src.sweep.thresholds import ThresholdTable, MARGINAL_MULTIPLIER


class TestThresholdTable:
    def test_thresholds_match_the_brief(self):
        table = ThresholdTable()
        assert table.threshold_for("ethereum") == 5_000_000_000_000_000  # 0.005 ETH
        assert table.threshold_for("base") == 100_000_000_000_000  # 0.0001 ETH
        assert table.threshold_for("solana") == 100_000_000  # 0.1 SOL

    def test_clears_threshold_when_balance_exceeds_threshold(self):
        table = ThresholdTable()
        assert table.clears_threshold(5_000_000_000_000_001, "ethereum") is True
        assert table.clears_threshold(5_000_000_000_000_000, "ethereum") is True
        assert table.clears_threshold(4_999_999_999_999_999, "ethereum") is False

    def test_unknown_chain_raises(self):
        table = ThresholdTable()
        with __import__("pytest").raises(KeyError):
            table.threshold_for("bsc")

    def test_marginal_when_recovered_less_than_twice_gas(self):
        table = ThresholdTable()
        assert table.is_marginal(recovered=100, gas_cost=100) is True  # 100 < 200
        assert table.is_marginal(recovered=199, gas_cost=100) is True
        assert table.is_marginal(recovered=200, gas_cost=100) is False  # exactly 2x
        assert table.is_marginal(recovered=201, gas_cost=100) is False

    def test_marginal_multiplier_is_two(self):
        assert MARGINAL_MULTIPLIER == 2
