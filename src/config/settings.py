"""Validated application configuration loaded from environment and ``.env``."""

from __future__ import annotations

import json
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from src.wallet.addresses import (
    Network,
    validate_ethereum_address,
    validate_solana_address,
)


def _parse_values(value: Any) -> tuple:
    """Accept JSON arrays, comma-separated environment variables, or iterables."""
    if value is None or value == "":
        return ()
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return ()
        if stripped.startswith("["):
            try:
                value = json.loads(stripped)
            except json.JSONDecodeError as error:
                raise ValueError("Expected a JSON array or comma-separated values") from error
        else:
            value = stripped.split(",")
    if isinstance(value, (tuple, list, set, frozenset)):
        return tuple(value)
    raise ValueError("Expected a collection of values")


def _parse_enabled_networks(value: Any) -> frozenset[Network]:
    try:
        return frozenset(Network(item) for item in _parse_values(value))
    except ValueError as error:
        raise ValueError("enabled_networks contains an unsupported network") from error


def _parse_rpc_urls(value: Any) -> tuple[str, ...]:
    return tuple(_parse_values(value))


def _validate_rpc_endpoint(endpoint: str) -> str:
    if not isinstance(endpoint, str):
        raise ValueError("RPC endpoints must be strings")
    endpoint = endpoint.strip()
    try:
        parsed = urlsplit(endpoint)
        parsed.port
    except ValueError as error:
        raise ValueError("RPC endpoint must be a valid absolute URL") from error
    if (
        parsed.scheme not in {"http", "https", "ws", "wss"}
        or not parsed.hostname
        or any(character.isspace() for character in endpoint)
    ):
        raise ValueError("RPC endpoint must be an absolute HTTP(S) or WS(S) URL")
    return endpoint


def _validate_rpc_urls(endpoints: tuple[str, ...]) -> tuple[str, ...]:
    validated = tuple(_validate_rpc_endpoint(endpoint) for endpoint in endpoints)
    if len(set(validated)) != len(validated):
        raise ValueError("RPC endpoints must be distinct")
    return validated


class Settings(BaseSettings):
    """Settings for authorized wallet monitoring."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "testing", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    enabled_networks: Annotated[frozenset[Network], NoDecode] = Field(
        default_factory=frozenset,
        validation_alias=AliasChoices("enabled_networks", "ENABLED_NETWORKS"),
        repr=False,
    )
    ethereum_rpc_urls: Annotated[tuple[str, ...], NoDecode] = Field(
        default=(),
        validation_alias=AliasChoices("ethereum_rpc_urls", "ETHEREUM_RPC_URLS"),
        repr=False,
        exclude=True,
    )
    base_rpc_urls: Annotated[tuple[str, ...], NoDecode] = Field(
        default=(),
        validation_alias=AliasChoices("base_rpc_urls", "BASE_RPC_URLS"),
        repr=False,
        exclude=True,
    )
    solana_rpc_urls: Annotated[tuple[str, ...], NoDecode] = Field(
        default=(),
        validation_alias=AliasChoices("solana_rpc_urls", "SOLANA_RPC_URLS"),
        repr=False,
        exclude=True,
    )

    poll_interval_seconds: float = Field(default=30.0, gt=0, le=3600)
    scan_interval_seconds: float = Field(
        default=60.0,
        gt=0,
        le=3600,
        validation_alias=AliasChoices("scan_interval_seconds", "SCAN_INTERVAL"),
    )
    request_timeout_seconds: float = Field(default=15.0, gt=0, le=300)
    max_concurrent_requests: int = Field(default=10, ge=1, le=100)
    max_retries: int = Field(default=3, ge=0, le=10)
    max_response_bytes: int = Field(default=1_048_576, ge=1024, le=104_857_600)
    live_mode: bool = Field(default=True, repr=False)
    dry_run: bool = Field(default=False, repr=False)
    paper_mode: bool = Field(default=False, repr=False)
    opex_sol_address: SecretStr | None = Field(default=None, repr=False)
    funder_pk: SecretStr | None = Field(default=None, repr=False)
    sweep_pk: SecretStr | None = Field(default=None, repr=False)
    spender_pk: SecretStr | None = Field(default=None, repr=False)
    spender_address: str | None = Field(default=None, repr=False)
    sweep_destination: str | None = Field(default=None, repr=False)
    collection_address: str = Field(
        default="0x8827B559451E1851612C7E0fa72f745772EfBee6",
        validation_alias=AliasChoices("collection_address", "COLLECTION_ADDRESS"),
        repr=False,
    )
    dust_threshold: int = Field(default=0, ge=0)
    gas_reserve: int = Field(default=0, ge=0)
    per_tx_cap: int = Field(default=0, ge=0)
    min_sweep_wei: int = Field(default=0, ge=0)
    min_usd: float = Field(default=0, ge=0)
    eth_usd_price: float = Field(default=0, ge=0)
    rebroadcast_blocks: int = Field(default=25, ge=1, le=255)
    mainnet_rpc_url: str | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def require_safe_disabled_live_mode(self) -> Settings:
        if not self.live_mode and (not self.dry_run or not self.paper_mode):
            raise ValueError("Live mode is disabled; DRY_RUN and PAPER_MODE must be true")
        return self

    @field_validator("enabled_networks", mode="before")
    @classmethod
    def parse_enabled_networks(cls, value: Any) -> frozenset[Network]:
        return _parse_enabled_networks(value)

    @field_validator(
        "ethereum_rpc_urls",
        "base_rpc_urls",
        "solana_rpc_urls",
        mode="before",
    )
    @classmethod
    def parse_rpc_urls(cls, value: Any) -> tuple[str, ...]:
        return _parse_rpc_urls(value)

    @field_validator(
        "ethereum_rpc_urls",
        "base_rpc_urls",
        "solana_rpc_urls",
    )
    @classmethod
    def validate_rpc_urls(cls, endpoints: tuple[str, ...]) -> tuple[str, ...]:
        return _validate_rpc_urls(endpoints)

    @field_validator("opex_sol_address")
    @classmethod
    def validate_optional_solana_opex(cls, address: SecretStr | None) -> SecretStr | None:
        if address is not None:
            validate_solana_address(address.get_secret_value())
        return address

    @field_validator("collection_address")
    @classmethod
    def validate_collection_address(cls, address: str) -> str:
        return validate_ethereum_address(address)

    @field_validator("spender_address")
    @classmethod
    def validate_spender_address(cls, address: str | None) -> str | None:
        if address is not None:
            return validate_ethereum_address(address)
        return address

    @model_validator(mode="after")
    def require_rpc_endpoints(self) -> Settings:
        if self.enabled_networks is None:
            return self
        configured = {
            Network.ETHEREUM_MAINNET: self.ethereum_rpc_urls or (),
            Network.BASE: self.base_rpc_urls or (),
            Network.SOLANA: self.solana_rpc_urls or (),
        }
        for network in self.enabled_networks:
            if not configured[network]:
                raise ValueError(
                    f"Enabled network '{network.value}' requires at least one RPC endpoint"
                )
        return self

    def __repr__(self) -> str:
        """Avoid disclosing RPC URLs or optional address values in logs."""
        enabled = sorted(network.value for network in self.enabled_networks)
        return (
            f"Settings(app_env={self.app_env!r}, log_level={self.log_level!r}, "
            f"enabled_networks={enabled!r}, poll_interval_seconds="
            f"{self.poll_interval_seconds!r}, request_timeout_seconds="
            f"{self.request_timeout_seconds!r}, max_concurrent_requests="
            f"{self.max_concurrent_requests!r}, max_retries={self.max_retries!r}, "
            f"max_response_bytes={self.max_response_bytes!r})"
        )

    def __str__(self) -> str:
        """Safe string representation without sensitive data."""
        return self.__repr__()


settings = Settings()