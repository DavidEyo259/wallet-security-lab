"""Tests for crt.sh discovery (phase six)."""

from __future__ import annotations

import http.client
import json
from typing import Any

import pytest

from src.scout.crtsh import CrtshError, recent_certificates


class FakeResponse:
    def __init__(self, status, body=""):
        self.status = status
        self._body = body

    def read(self):
        return self._body.encode() if isinstance(self._body, str) else self._body


class FakeConnection:
    def __init__(self, responses, timeout=None, host=None, created=None):
        self.responses = list(responses)
        self.requests = []
        self.timeout = timeout
        self.host = host
        if created is not None:
            created.append(self)

    def request(self, method, path, body=None, headers=None):
        self.requests.append((method, path, body, headers))

    def getresponse(self):
        if not self.responses:
            raise AssertionError("no more canned responses")
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return FakeResponse(*item)

    def close(self):
        pass


def make_client(responses, sleep=None, timeout=7.5, created=None):
    factory = lambda host, timeout=timeout: FakeConnection(
        responses, timeout=timeout, host=host, created=created
    )
    return factory


def test_recent_certificates_queries_crtsh(monkeypatch):
    created = []
    records = [
        {"entry_timestamp": "2026-11-25T12:00:00", "name_value": "example.com"},
        {"entry_timestamp": "2026-11-25T11:00:00", "name_value": "example.com"},
    ]
    body = json.dumps(records)
    factory = make_client([(200, body)], created=created)

    def fake_https(host, timeout=None):
        return factory(host, timeout)

    monkeypatch.setattr(http.client, "HTTPSConnection", fake_https)

    result = recent_certificates("example.com", minutes=60)
    assert result == records
    # Sorted newest first.
    assert result[0]["entry_timestamp"] == "2026-11-25T12:00:00"
    method, path, _, _ = created[0].requests[0]
    assert method == "GET"
    assert "q=example.com" in path
    assert "output=json" in path


def test_recent_certificates_invalid_json_raises(monkeypatch):
    factory = make_client([(200, "not json")])

    def fake_https(host, timeout=None):
        return factory(host, timeout)

    monkeypatch.setattr(http.client, "HTTPSConnection", fake_https)

    with pytest.raises(CrtshError, match="invalid JSON"):
        recent_certificates("example.com")


def test_recent_certificates_http_error_raises(monkeypatch):
    factory = make_client([(502, "bad gateway")])

    def fake_https(host, timeout=None):
        return factory(host, timeout)

    monkeypatch.setattr(http.client, "HTTPSConnection", fake_https)

    with pytest.raises(CrtshError, match="HTTP 502"):
        recent_certificates("example.com")


def test_recent_certificates_connection_error_raises(monkeypatch):
    sleeps = []

    def failing(host, timeout=None):
        raise OSError("connection refused")

    monkeypatch.setattr(http.client, "HTTPSConnection", failing)

    with pytest.raises(CrtshError, match="connection refused"):
        recent_certificates("example.com", sleep=lambda d: sleeps.append(d))
    assert len(sleeps) == 3  # default max_retries=3 -> 4 attempts, 3 sleeps


def test_recent_certificates_empty_list_when_non_list(monkeypatch):
    factory = make_client([(200, json.dumps({"not": "a list"}))])

    def fake_https(host, timeout=None):
        return factory(host, timeout)

    monkeypatch.setattr(http.client, "HTTPSConnection", fake_https)

    assert recent_certificates("example.com") == []
