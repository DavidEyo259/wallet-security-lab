"""Read-only chain registry and balance retrieval."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from src.blockchain.rpc import RpcClient, RpcError
from src.config.settings import Settings, settings as default_settings
from src.treasury.ledger import append_entry
from src.wallet.addresses import Network


@dataclass(frozen=True)
class ChainConfig:
    network: Network
    label: str
    native_symbol: str
    threshold_native: str  # decimal string in native units (ETH or SOL)
    threshold_usd: str | None  # indicative only; not used for on-chain decisions
    fee_lamports: int | None = None  # Solana fee per signature, in lamports
    ethereum_style: bool = True  # eth_getBalance([address, "latest"]) vs getBalance([address])

    @property
    def balance_method(self) -> str:
        return "eth_getBalance" if self.ethereum_style else "getBalance"


CHAIN_REGISTRY: dict[Network, ChainConfig] = {
    Network.ETHEREUM_MAINNET: ChainConfig(
        network=Network.ETHEREUM_MAINNET,
        label="Ethereum Mainnet",
        native_symbol="ETH",
        threshold_native="0.005",
        threshold_usd="15.00",
    ),
    Network.BASE: ChainConfig(
        network=Network.BASE,
        label="Base",
        native_symbol="ETH",
        threshold_native="0.0001",
        threshold_usd="0.20",
    ),
    Network.SOLANA: ChainConfig(
        network=Network.SOLANA,
        label="Solana Mainnet",
        native_symbol="SOL",
        threshold_native="0.1",
        threshold_usd=None,
        fee_lamports=5_000,
        ethereum_style=False,
    ),
}


def _parse_balance(config: ChainConfig, raw: Any) -> int:
    if not config.ethereum_style and isinstance(raw, dict):
        raw = raw["value"]
    if config.ethereum_style:
        return int(raw, 16)
    return int(raw)


class ChainAccess:
    """Resolves RPC clients per network and retrieves balances."""

    def __init__(
        self,
        app_settings: Settings | None = None,
        conn: Any = None,
        client_factory: Callable[[Network], RpcClient] | None = None,
    ) -> None:
        self.settings = app_settings or default_settings
        self.conn = conn
        self._client_factory = client_factory
        self._clients: dict[Network, RpcClient] = {}

    def client_for(self, network: Network) -> RpcClient:
        if network not in self._clients:
            urls = {
                Network.ETHEREUM_MAINNET: self.settings.ethereum_rpc_urls,
                Network.BASE: self.settings.base_rpc_urls,
                Network.SOLANA: self.settings.solana_rpc_urls,
            }[network]
            if self._client_factory is not None:
                self._clients[network] = self._client_factory(network)
            else:
                self._clients[network] = RpcClient(
                    urls,
                    timeout=self.settings.request_timeout_seconds,
                    max_retries=self.settings.max_retries,
                )
        return self._clients[network]

    def close(self) -> None:
        for client in self._clients.values():
            client.close()
        self._clients.clear()

    def _endpoints(self, network: Network) -> tuple[str, ...]:
        urls = {
            Network.ETHEREUM_MAINNET: self.settings.ethereum_rpc_urls,
            Network.BASE: self.settings.base_rpc_urls,
            Network.SOLANA: self.settings.solana_rpc_urls,
        }[network]
        return tuple(urls)

    def check_balance(self, network: Network, address: str) -> int | None:
        """Return the first valid balance response from configured RPC endpoints.

        Later endpoints are tried only if earlier ones fail or return
        unparseable data. If all fail, an observation is recorded and ``None``
        is returned.
        """
        config = CHAIN_REGISTRY[network]
        client = self.client_for(network)
        params = [address, "latest"] if config.ethereum_style else [address]
        for endpoint in self._endpoints(network):
            try:
                raw = client.call(config.balance_method, params, endpoint=endpoint)
                return _parse_balance(config, raw)
            except (RpcError, ValueError, KeyError, TypeError):
                continue
        if self.conn is not None:
            append_entry(
                self.conn,
                wallet_role="system",
                chain=network.value,
                amount="0",
                direction="balance_unavailable",
                reference=address,
            )
        return None
