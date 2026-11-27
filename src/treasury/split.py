"""Treasury proceeds split (phase five).

The split is driven by cumulative gross, which is reconstructed by replaying
the append-only ledger on boot:

* Below twenty-five dollars of cumulative gross, every cent goes to the
  float wallet (it pays gas and receives sweeps).
* At or above twenty-five dollars the split becomes permanent and cold takes
  the majority.

How it fails: a negative amount raises ``ValueError`` so a negative split can
never credit a wallet; the caller must clamp or reject before calling.
"""

from __future__ import annotations

# Cumulative gross (in cents) below which every cent goes to the float wallet.
SPLIT_BOOTSTRAP_CENTS = 2_500  # $25.00

# Permanent split (applies at/above the bootstrap threshold).  Cold holds the
# majority; opex and float share the remainder.
_PERMANENT_SPLIT = {
    "cold": 0.60,
    "opex": 0.20,
    "float": 0.20,
}


def split_proceeds(*, gross_cents: int, amount_cents: int) -> dict[str, int]:
    """Calculate a proceeds split."""
    if amount_cents < 0 or gross_cents < 0:
        raise ValueError("amount and gross must be non-negative")
    if gross_cents < SPLIT_BOOTSTRAP_CENTS:
        return {"cold": 0, "opex": 0, "float": amount_cents}
    cold = int(amount_cents * _PERMANENT_SPLIT["cold"])
    opex = int(amount_cents * _PERMANENT_SPLIT["opex"])
    return {"cold": cold, "opex": opex, "float": amount_cents - cold - opex}
