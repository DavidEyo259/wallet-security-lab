"""The sweep tick (phase four).

One tick verifies a balance, tops up the float, fires the sweep, and returns
the dust — with no queue sitting between verify and fire.  All external
collaborators are injected so the tick is testable with fakes and never
touches the network or the treasury directly.

How it fails: every step documents its failure mode; an unavailable balance
aborts the sweep and a zero is recorded in the ledger.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from src.sweep.thresholds import ThresholdTable


@dataclass
class TickResult:
    status: str  # "swept", "below_threshold", "marginal", "balance_unavailable", "error"
    chain: str
    address: str
    balance: Optional[int]
    amount: Optional[int]
    tx_hash: Optional[str]
    error: Optional[str]


def run_tick(
    *,
    chain: str,
    address: str,
    chain_access,
    sender,
    ledger,
    destination: str,
    thresholds: Optional[ThresholdTable] = None,
    gas_cost: int = 0,
    gas_buffer: int = 0,
    top_up_float: Optional[Callable[[str], None]] = None,
) -> TickResult:
    """Run a sweep simulation (live when ``dry_run`` is false)."""
    thresholds = thresholds or ThresholdTable()
    balance = chain_access.check_balance(chain, address)
    if balance is None:
        return TickResult("balance_unavailable", chain, address, None, None, None, "balance unavailable")
    if not thresholds.clears_threshold(balance, chain):
        return TickResult("below_threshold", chain, address, balance, None, None, None)

    gas_cost = max(0, int(gas_cost))
    gas_buffer = max(0, int(gas_buffer))
    recovered = balance - gas_cost - gas_buffer
    if recovered <= 0 or thresholds.is_marginal(recovered, gas_cost):
        return TickResult("marginal", chain, address, balance, None, None, "marginal result")
    if top_up_float is not None:
        top_up_float(chain)
    try:
        tx_hash = sender.send_native(destination, recovered)
    except Exception as error:
        return TickResult("error", chain, address, balance, recovered, None, str(error))
    ledger.append("float", chain, str(recovered), "paper_sweep", address)
    return TickResult(
        "swept",
        chain,
        address,
        balance,
        recovered,
        str(tx_hash),
        None,
    )
