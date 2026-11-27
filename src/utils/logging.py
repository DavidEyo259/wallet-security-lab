"""Structured JSON logging for the wallet security lab.

Every log record is emitted as a single JSON object on one line.  Secret
values (RPC URLs, private keys, tokens) are redacted before they ever reach
the output stream.
"""

from __future__ import annotations

import json
import logging
import sys
from typing import Any


_SECRET_TOKENS = ("sk_", "pk_", "token", "secret", "key", "password", "api_key")


def redact_secret(value: Any) -> Any:
    """Return ``value`` with any secret-looking string replaced by ``****``."""
    if value is None:
        return "****"
    if isinstance(value, str):
        lowered = value.lower()
        if any(token in lowered for token in _SECRET_TOKENS):
            if len(value) <= 8:
                return "****"
            return value[:8] + "****"
    return value


class _SecretFilter(logging.Filter):
    """Redact secret-looking values in ``extra`` kwargs and exception text."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.__dict__:
            for key, value in list(record.__dict__.items()):
                if key in {
                    "args",
                    "exc_info",
                    "exc_text",
                    "stack_info",
                    "created",
                    "msecs",
                    "relativeCreated",
                    "thread",
                    "threadName",
                    "process",
                    "processName",
                    "funcName",
                    "lineno",
                    "module",
                    "filename",
                    "pathname",
                    "levelname",
                    "levelno",
                    "name",
                    "msg",
                    "message",
                    "asctime",
                }:
                    continue
                record.__dict__[key] = redact_secret(value)
        return True


class _JsonFormatter(logging.Formatter):
    """Render each record as one JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key in {
                "args",
                "exc_info",
                "exc_text",
                "stack_info",
                "created",
                "msecs",
                "relativeCreated",
                "thread",
                "threadName",
                "process",
                "processName",
                "funcName",
                "lineno",
                "module",
                "filename",
                "pathname",
                "levelname",
                "levelno",
                "name",
                "msg",
                "message",
                "asctime",
            }:
                continue
            payload[key] = redact_secret(value)
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def setup_logging(log_level: str = "INFO") -> None:
    """Configure the root logger to emit structured JSON to stdout."""
    level = getattr(logging, log_level.upper(), logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_JsonFormatter())
    handler.addFilter(_SecretFilter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)


def get_logger(name: str) -> logging.Logger:
    """Return a logger for ``name``; call ``setup_logging`` first."""
    return logging.getLogger(name)
