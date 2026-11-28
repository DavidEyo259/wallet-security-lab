"""Flashbots bundle assembly and relay submission."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import aiohttp

from src.utils.logging import get_logger

LOGGER = get_logger("wallet_security_lab.bundle")
FLASHBOTS_MAINNET_RELAY = "https://rpc.flashbots.net/fast"


@dataclass(frozen=True)
class FlashbotsBundle:
    transactions: tuple[str, ...]
    block_number: int
    min_timestamp: int = 0
    max_timestamp: int = 0
    reverting_transaction_hashes: tuple[str, ...] = ()

    def rpc_params(self) -> dict[str, Any]:
        return {
            "txs": list(self.transactions),
            "blockNumber": hex(self.block_number),
            "minTimestamp": self.min_timestamp,
            "maxTimestamp": self.max_timestamp,
            "revertingTxHashes": list(self.reverting_transaction_hashes),
        }


def assemble_bundle(
    fund_tx: str,
    token_txs: list[str],
    native_tx: str,
    block_number: int,
) -> FlashbotsBundle:
    """Assemble fund -> token transfers -> native sweep in exact atomic order."""
    transactions = (fund_tx, *token_txs, native_tx)
    bundle = FlashbotsBundle(transactions=transactions, block_number=block_number)
    LOGGER.info(
        "assembled Flashbots bundle",
        extra={"transaction_count": len(transactions), "block_number": block_number},
    )
    return bundle


async def send_bundle(
    bundle: FlashbotsBundle,
    *,
    relay_url: str = FLASHBOTS_MAINNET_RELAY,
    timeout_seconds: float = 15.0,
) -> dict[str, Any]:
    """POST an eth_sendBundle request to the configured Flashbots relay."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "eth_sendBundle",
        "params": [bundle.rpc_params()],
    }
    timeout = aiohttp.ClientTimeout(total=timeout_seconds)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(relay_url, json=payload) as response:
            body = await response.text()
            if response.status >= 400:
                raise RuntimeError(f"Flashbots relay HTTP {response.status}: {body}")
            try:
                result = await response.json()
            except Exception as error:
                raise RuntimeError("Flashbots relay returned invalid JSON") from error
            if "error" in result:
                raise RuntimeError(f"Flashbots relay error: {result['error']}")
            LOGGER.info("submitted Flashbots bundle", extra={"relay": relay_url})
            return result
