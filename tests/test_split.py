"""Proceeds split."""

from src.treasury.split import SPLIT_BOOTSTRAP_CENTS, split_proceeds


def test_paper_split_bootstrap():
    assert split_proceeds(gross_cents=0, amount_cents=1000)["float"] == 1000


def test_paper_split_threshold():
    assert SPLIT_BOOTSTRAP_CENTS == 2500
    split = split_proceeds(gross_cents=2500, amount_cents=1000)
    assert sum(split.values()) == 1000
