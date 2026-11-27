import json
import logging

from src.utils.logging import setup_logging, get_logger, redact_secret


def test_setup_logging_returns_json(capsys) -> None:
    setup_logging(log_level="DEBUG")
    logger = get_logger("test.module")
    logger.info("hello world", extra={"key": "value"})

    captured = capsys.readouterr()
    record = json.loads(captured.out.strip())
    assert record["level"] == "INFO"
    assert record["message"] == "hello world"
    assert record["logger"] == "test.module"
    assert record["key"] == "value"


def test_redact_secret_masks_value() -> None:
    assert redact_secret("sk_live_1234567890abcdef") == "sk_live_****"
    assert redact_secret("pk_test_abc123") == "pk_test_****"
    assert redact_secret("my_secret_value_12345") == "my_secre****"
    assert redact_secret("short") == "short"
    assert redact_secret("") == ""
    assert redact_secret(None) == "****"
    assert redact_secret("public_value") == "public_value"


def test_logger_redacts_secrets_in_extra(capsys) -> None:
    setup_logging(log_level="INFO")
    logger = get_logger("test.redact")

    logger.info("processing", extra={"rpc_url": "https://secret.token@rpc.example"})

    captured = capsys.readouterr()
    record = json.loads(captured.out.strip())
    assert "secret.token" not in record["rpc_url"]
    assert "****" in record["rpc_url"]


def test_get_logger_returns_logging_logger() -> None:
    logger = get_logger("any.name")
    assert isinstance(logger, logging.Logger)
    assert logger.name == "any.name"
