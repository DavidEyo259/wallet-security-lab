"""Treasury ladder (phase five).

The ladder runs on cumulative gross across five phases:

* phase 0 — native only (gross < $25)
* phase 1 — float armed, token sweeps enabled ($25–$60)
* phase 2 — proxies added ($60–$150)
* phase 3 — concurrency doubled ($150–$400)
* phase 4 — second region opened ($400+)

Phase increases wait six hours.  Decreases are immediate when the float is
under ten dollars, three losing sweeps occur in a row, opex exceeds a quarter
of the treasury in a day, or the RPC error rate exceeds ten percent.

The current phase is a pure function of cumulative gross, so boot resumes the
ladder by replaying the append-only ledger to recompute gross.  The last
increase timestamp is held in memory and re-established from ledger phase
change entries at boot.
"""

from __future__ import annotations

# Cumulative gross thresholds, in cents ($0 / $25 / $60 / $150 / $400).
PHASE_THRESHOLDS_CENTS = (0, 2_500, 6_000, 15_000, 40_000)

PHASE_NAMES = {
    0: "native only",
    1: "float armed, token sweeps enabled",
    2: "proxies added",
    3: "concurrency doubled",
    4: "second region opened",
}

INCREASE_COOLDOWN_SECONDS = 6 * 3600  # six hours
DISARM_FLOAT_CENTS = 1_000  # $10.00
DISARM_LOSING_STREAK = 3
DISARM_OPEX_FRACTION = 0.25  # opex above a quarter of the treasury in a day
DISARM_RPC_ERROR_RATE = 0.10  # ten percent


class Ladder:
    """Tracks the current treasury phase and its increase/disarm rules."""

    def __init__(self, gross_cents: int = 0, last_increase_at: float | None = None) -> None:
        if gross_cents < 0:
            raise ValueError("gross_cents must be non-negative")
        self.gross_cents = gross_cents
        self.last_increase_at = last_increase_at

    @classmethod
    def phase_for(cls, gross_cents: int) -> int:
        """Return the ladder phase for a cumulative gross, in cents."""
        phase = 0
        for threshold in PHASE_THRESHOLDS_CENTS:
            if gross_cents >= threshold:
                phase += 1
        return min(phase - 1, len(PHASE_THRESHOLDS_CENTS) - 1)

    @property
    def phase(self) -> int:
        return self.phase_for(self.gross_cents)

    @property
    def phase_name(self) -> str:
        return PHASE_NAMES[self.phase]

    def can_increase(self, now: float) -> bool:
        """Return ``True`` if six hours have elapsed since the last increase."""
        if self.last_increase_at is None:
            return True
        return (now - self.last_increase_at) >= INCREASE_COOLDOWN_SECONDS

    def record_increase(self, at: float) -> None:
        """Record that a phase increase happened at ``at`` (epoch seconds)."""
        self.last_increase_at = float(at)

    def should_disarm(
        self,
        *,
        float_cents: int,
        losing_streak: int,
        opex_daily_cents: int,
        treasury_cents: int,
        rpc_error_rate: float,
    ) -> bool:
        """Calculate disarm state."""
        if float_cents < DISARM_FLOAT_CENTS:
            return True
        if losing_streak >= DISARM_LOSING_STREAK:
            return True
        if treasury_cents > 0 and opex_daily_cents > DISARM_OPEX_FRACTION * treasury_cents:
            return True
        return rpc_error_rate > DISARM_RPC_ERROR_RATE
