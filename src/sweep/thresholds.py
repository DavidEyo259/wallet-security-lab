"""Read-only per-chain observation thresholds.

Thresholds are stored in native units (smallest units of the chain's
native token) and are for monitoring/reporting only:

* Ethereum: 0.005 ETH  (~$15)
* Base:     0.0001 ETH (~$0.20)
* Solana:   0.1 SOL

BSC (0.40) and Arbitrum (0.60) appear in the brief as USD figures; those
chains are not in the active registry, so they are recorded here as
indicative references only and are not usable for on-chain decisions.

USD figures are indicative only and are never used to gate a sweep.
"""

from __future__ import annotations

from dataclasses import dataclass

# A sweep is marginal when it recovers less than twice the gas cost; a
# marginal sweep is logged but must not move the ladder.
MARGINAL_MULTIPLIER = 2

# Thresholds expressed in smallest units (wei for EVM chains, lamports for
# Solana), derived from the brief's native-unit figures.
_THRESHOLDS_SMALLEST_UNITS: dict[str, int] = {
    "ethereum": 5_000_000_000_000_000,  # 0.005 ETH in wei
    "base": 100_000_000_000_000,  # 0.0001 ETH in wei
    "solana": 100_000_000,  # 0.1 SOL in lamports
}

# Indicative USD references from the brief for chains not in the active
# registry.  Not used for on-chain decisions.
INDICATIVE_THRESHOLD_USD: dict[str, str] = {
    "bsc": "0.40",
    "arbitrum": "0.60",
}


@dataclass(frozen=True)
class Threshold:
    chain: str
    amount_smallest_units: int
    native_symbol: str


class ThresholdTable:
    """Looks up per-chain sweep thresholds and decides whether a balance clears
    them, and whether a prospective sweep is marginal."""

    def __init__(self, thresholds: dict[str, int] | None = None) -> None:
        self._thresholds = dict(thresholds or _THRESHOLDS_SMALLEST_UNITS)

    def threshold_for(self, chain: str) -> int:
        """Return the sweep threshold for ``chain`` in smallest units.

        How it fails: raises ``KeyError`` for an unknown chain so a sweep is
        never fired against an unsupported network.
        """
        if chain not in self._thresholds:
            raise KeyError(f"no threshold configured for chain: {chain}")
        return self._thresholds[chain]

    def clears_threshold(self, balance_smallest_units: int, chain: str) -> bool:
        """Return ``True`` if ``balance`` meets or exceeds the chain threshold."""
        return balance_smallest_units >= self.threshold_for(chain)

    def is_marginal(self, recovered: int, gas_cost: int) -> bool:
        """Return ``True`` if the sweep recovers less than twice the gas cost.

        How it fails: treats negative gas cost as zero so a malformed input
        cannot sweep everything; never raises for numeric input.
        """
        gas_cost = max(0, gas_cost)
        return recovered < MARGINAL_MULTIPLIER * gas_cost

    def threshold(self, chain: str) -> Threshold:
        symbols = {"ethereum": "ETH", "base": "ETH", "solana": "SOL"}
        return Threshold(
            chain=chain,
            amount_smallest_units=self.threshold_for(chain),
            native_symbol=symbols.get(chain, "native"),
        )
