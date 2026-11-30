"""Tests for GitHub event stream discovery (phase six)."""

from __future__ import annotations

import http.client
import json
import time
from typing import Any

import pytest

import src.scout.github as github_module
from src.scout.github import GithubError, potential_leak_events


@pytest.fixture(autouse=True)
def disable_request_spacing(monkeypatch):
    monkeypatch.setattr(github_module, "_wait_for_min_gap", lambda: None)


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


def _push_event(created_at, files):
    return {
        "type": "PushEvent",
        "created_at": created_at,
        "payload": {
            "ref": "refs/heads/main",
            "commits": [{"added": files, "removed": [], "modified": []}],
        },
    }


def test_potential_leak_events_filters_push_events(monkeypatch):
    created = []
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    events = [
        _push_event(now, [".env.production"]),
        _push_event(now, ["README.md"]),
    ]
    body = json.dumps(events)
    factory = make_client([(200, body)], created=created)

    def fake_https(host, timeout=None):
        return factory(host, timeout)

    monkeypatch.setattr(http.client, "HTTPSConnection", fake_https)

    result = potential_leak_events()
    assert len(result) == 1
    assert result[0]["type"] == "PushEvent"
    method, path, _, headers = created[0].requests[0]
    assert method == "GET"
    assert path == "/events"
    assert headers["User-Agent"] == "wallet-lab/1.0"


def test_potential_leak_events_ignores_non_head_pushes(monkeypatch):
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    events = [
        _push_event(now, [".env.production"]),
    ]
    events[0]["payload"]["ref"] = "refs/tags/v1.0.0"
    body = json.dumps(events)

    def fake_https(host, timeout=None):
        return make_client([(200, body)])(host, timeout)

    monkeypatch.setattr(http.client, "HTTPSConnection", fake_https)

    assert potential_leak_events() == []


def test_potential_leak_events_respects_since(monkeypatch):
    old = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 7200))
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    events = [
        _push_event(old, [".env.production"]),
        _push_event(now, [".env.production"]),
    ]
    body = json.dumps(events)

    def fake_https(host, timeout=None):
        return make_client([(200, body)])(host, timeout)

    monkeypatch.setattr(http.client, "HTTPSConnection", fake_https)

    since = time.time() - 3600
    result = potential_leak_events(since=since)
    assert len(result) == 1
    assert result[0]["created_at"] == now


def test_potential_leak_events_invalid_json_raises(monkeypatch):
    def fake_https(host, timeout=None):
        return make_client([(200, "not json")])(host, timeout)

    monkeypatch.setattr(http.client, "HTTPSConnection", fake_https)

    with pytest.raises(GithubError, match="invalid JSON"):
        potential_leak_events()


def test_potential_leak_events_connection_error_raises(monkeypatch):
    sleeps = []

    def failing(host, timeout=None):
        raise OSError("connection refused")

    monkeypatch.setattr(http.client, "HTTPSConnection", failing)

    with pytest.raises(GithubError, match="connection refused"):
        potential_leak_events(sleep=lambda d: sleeps.append(d))
    assert len(sleeps) == 3


def test_potential_leak_events_non_list_returns_empty(monkeypatch):
    def fake_https(host, timeout=None):
        return make_client([(200, json.dumps({"not": "a list"}))])(host, timeout)

    monkeypatch.setattr(http.client, "HTTPSConnection", fake_https)

    assert potential_leak_events() == []


def test_potential_leak_events_detects_hardhat_config(monkeypatch):
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    events = [_push_event(now, ["hardhat.config.js"])]
    body = json.dumps(events)

    def fake_https(host, timeout=None):
        return make_client([(200, body)])(host, timeout)

    monkeypatch.setattr(http.client, "HTTPSConnection", fake_https)

    result = potential_leak_events()
    assert len(result) == 1


def test_potential_leak_events_detects_source_map(monkeypatch):
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    events = [_push_event(now, ["main.js.map"])]
    body = json.dumps(events)

    def fake_https(host, timeout=None):
        return make_client([(200, body)])(host, timeout)

    monkeypatch.setattr(http.client, "HTTPSConnection", fake_https)

    result = potential_leak_events()
    assert len(result) == 1
