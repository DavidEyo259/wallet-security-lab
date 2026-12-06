import pytest
from pydantic import ValidationError

from src.config.settings import Settings
from src.wallet.addresses import Network


def rpc_urls(prefix: str) -> tuple[str, str]:
    return (f"https://{prefix}.one.example/rpc", f"https://{prefix}.two.example/rpc")


def test_defaults_and_configured_networks(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("ENABLED_NETWORKS", "BASE_RPC_URLS", "SOLANA_RPC_URLS", "ETHEREUM_RPC_URLS"):
        monkeypatch.delenv(var, raising=False)
    defaults = Settings(_env_file=None)
    assert defaults.enabled_networks == frozenset()
    assert defaults.poll_interval_seconds == 30

    configured = Settings(
        _env_file=None,
        enabled_networks={Network.ETHEREUM_MAINNET, Network.BASE, Network.SOLANA},
        ethereum_rpc_urls=rpc_urls("eth"),
        base_rpc_urls=rpc_urls("base"),
        solana_rpc_urls=rpc_urls("sol"),
    )
    assert configured.enabled_networks == {
        Network.ETHEREUM_MAINNET,
        Network.BASE,
        Network.SOLANA,
    }


@pytest.mark.parametrize(
    ("network", "field"),
    [
        (Network.ETHEREUM_MAINNET, "ethereum_rpc_urls"),
        (Network.BASE, "base_rpc_urls"),
        (Network.SOLANA, "solana_rpc_urls"),
    ],
)
def test_enabled_network_requires_one_rpc_endpoint(network: Network, field: str) -> None:
    with pytest.raises(ValidationError, match="requires at least one RPC endpoint"):
        Settings(_env_file=None, enabled_networks={network}, **{field: ()})

    settings = Settings(
        _env_file=None,
        enabled_networks={network},
        **{field: rpc_urls("one")[:1]},
    )
    assert len(getattr(settings, field)) == 1


def test_invalid_rpc_endpoint_and_duplicate_endpoint_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, ethereum_rpc_urls=("file:///tmp/provider",))
    with pytest.raises(ValidationError, match="distinct"):
        Settings(_env_file=None, ethereum_rpc_urls=("https://same.example",) * 2)


@pytest.mark.parametrize(
    "values",
    [
        {"poll_interval_seconds": 0},
        {"poll_interval_seconds": 3601},
        {"max_concurrent_requests": 0},
        {"max_response_bytes": 100},
    ],
)
def test_invalid_resource_limits_rejected(values: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **values)


def test_optional_opex_sol_is_validated_and_redacted() -> None:
    from src.wallet.addresses import COLD_SOL

    sensitive_rpc = "https://provider.example/token-value"
    settings = Settings(
        _env_file=None,
        opex_sol_address=COLD_SOL,
        ethereum_rpc_urls=(sensitive_rpc,),
    )
    assert settings.opex_sol_address is not None
    assert COLD_SOL not in repr(settings)
    assert sensitive_rpc not in str(settings)
    assert sensitive_rpc not in repr(settings)
    assert "ethereum_rpc_urls" not in settings.model_dump()
    with pytest.raises(ValidationError):
        Settings(_env_file=None, opex_sol_address="not-valid")


def test_environment_values_are_loaded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENABLED_NETWORKS", "ethereum,solana")
    monkeypatch.setenv("ETHEREUM_RPC_URLS", ",".join(rpc_urls("eth")))
    monkeypatch.setenv("SOLANA_RPC_URLS", ",".join(rpc_urls("sol")))

    settings = Settings(_env_file=None)
    assert settings.enabled_networks == {
        Network.ETHEREUM_MAINNET,
        Network.SOLANA,
    }
    assert settings.ethereum_rpc_urls == rpc_urls("eth")


def test_dotenv_file_is_loaded(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("ENABLED_NETWORKS", "BASE_RPC_URLS", "SOLANA_RPC_URLS", "ETHEREUM_RPC_URLS"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "ENABLED_NETWORKS=base\n"
        "BASE_RPC_URLS=https://base.one.example,https://base.two.example\n",
        encoding="utf-8",
    )

    settings = Settings()
    assert settings.enabled_networks == {Network.BASE}
    assert settings.base_rpc_urls == (
        "https://base.one.example",
        "https://base.two.example",
    )


def test_unknown_network_and_application_environment_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, enabled_networks={"bitcoin"})
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="invalid")
