from src.blockchain.chains import ChainAccess, CHAIN_REGISTRY
from src.blockchain.rpc import RpcError
from src.config.settings import Settings
from src.treasury.ledger import append_entry
from src.wallet.addresses import FLOAT_ETH, Network


def test_registry_has_thresholds_for_all_networks():
    assert set(CHAIN_REGISTRY) == {
        Network.ETHEREUM_MAINNET,
        Network.BASE,
        Network.SOLANA,
    }
    assert CHAIN_REGISTRY[Network.ETHEREUM_MAINNET].threshold_native == "0.005"
    assert CHAIN_REGISTRY[Network.BASE].threshold_native == "0.0001"
    assert CHAIN_REGISTRY[Network.SOLANA].threshold_native == "0.1"
    assert CHAIN_REGISTRY[Network.SOLANA].fee_lamports == 5_000


def settings_with_networks():
    return Settings(
        _env_file=None,
        enabled_networks={Network.ETHEREUM_MAINNET, Network.BASE, Network.SOLANA},
        ethereum_rpc_urls=("https://eth-one.example/rpc", "https://eth-two.example/rpc"),
        base_rpc_urls=("https://base-one.example/rpc", "https://base-two.example/rpc"),
        solana_rpc_urls=("https://sol-one.example/rpc", "https://sol-two.example/rpc"),
    )


class FakeRpcClient:
    def __init__(self, results):
        self.results = results
        self.calls = []

    def call(self, method, params=None, endpoint=None):
        self.calls.append((method, params, endpoint))
        result = self.results[endpoint]
        if isinstance(result, Exception):
            raise result
        return result


def test_check_balance_returns_first_endpoint_value_without_comparing(db):
    settings = settings_with_networks()
    results = {
        "https://eth-one.example/rpc": "0x3e8",
        "https://eth-two.example/rpc": "0x3e9",
    }
    client = FakeRpcClient(results)
    access = ChainAccess(settings, conn=db, client_factory=lambda network: client)
    assert access.check_balance(Network.ETHEREUM_MAINNET, FLOAT_ETH) == 1000
    assert [call[2] for call in client.calls] == ["https://eth-one.example/rpc"]


def test_check_balance_falls_back_when_first_endpoint_fails(db):
    settings = settings_with_networks()
    results = {
        "https://eth-one.example/rpc": RpcError("down"),
        "https://eth-two.example/rpc": "0x3e9",
    }
    access = ChainAccess(settings, conn=db, client_factory=lambda network: FakeRpcClient(results))
    assert access.check_balance(Network.ETHEREUM_MAINNET, FLOAT_ETH) == 1001
    assert db.execute("SELECT count(*) FROM ledger").fetchone()[0] == 0


def test_check_balance_all_endpoints_fail_records_unavailable_balance(db):
    settings = settings_with_networks()
    results = {
        "https://eth-one.example/rpc": RpcError("down"),
        "https://eth-two.example/rpc": RpcError("down"),
    }
    access = ChainAccess(settings, conn=db, client_factory=lambda network: FakeRpcClient(results))
    assert access.check_balance(Network.ETHEREUM_MAINNET, FLOAT_ETH) is None

    row = db.execute("SELECT direction, amount, reference FROM ledger ORDER BY id").fetchone()
    assert row["direction"] == "balance_unavailable"
    assert row["amount"] == "0"
    assert row["reference"] == FLOAT_ETH


def test_check_balance_supports_one_configured_endpoint(db):
    settings = Settings(
        _env_file=None,
        enabled_networks={Network.ETHEREUM_MAINNET},
        ethereum_rpc_urls=("https://eth-one.example/rpc",),
    )
    results = {"https://eth-one.example/rpc": "0x3e8"}
    access = ChainAccess(settings, conn=db, client_factory=lambda network: FakeRpcClient(results))
    assert access.check_balance(Network.ETHEREUM_MAINNET, FLOAT_ETH) == 1000


def test_check_balance_unparseable_endpoint_falls_back(db):
    settings = settings_with_networks()
    results = {
        "https://eth-one.example/rpc": "not-a-hex-balance",
        "https://eth-two.example/rpc": "0x3e8",
    }
    access = ChainAccess(settings, conn=db, client_factory=lambda network: FakeRpcClient(results))
    assert access.check_balance(Network.ETHEREUM_MAINNET, FLOAT_ETH) == 1000


def test_check_balance_solana_parses_value_object(db):
    settings = settings_with_networks()
    results = {
        "https://sol-one.example/rpc": {"value": 424242},
        "https://sol-two.example/rpc": {"value": 424242},
    }
    access = ChainAccess(settings, conn=db, client_factory=lambda network: FakeRpcClient(results))
    assert access.check_balance(Network.SOLANA, "3Ait9qKo53bCYdJcf3zEHu5563A1WdeJV5kg1PRkiWbz") == 424242
