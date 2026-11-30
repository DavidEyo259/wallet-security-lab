import http.client

import pytest

import src.scout.github as github_module
from src.scout.github import (
    GithubError,
    build_code_search_query,
    search_code,
)


@pytest.fixture(autouse=True)
def disable_request_spacing(monkeypatch):
    monkeypatch.setattr(github_module, "_wait_for_min_gap", lambda: None)


class FakeResponse:
    status = 403

    def read(self):
        return b'{"message": "rate limit"}'


class FakeConnection:
    def __init__(self):
        self.request_headers = None

    def request(self, method, path, body=None, headers=None):
        self.request_headers = headers
        self.path = path

    def getresponse(self):
        return FakeResponse()

    def close(self):
        pass


def test_scout_query_builder_and_authenticated_header():
    assert build_code_search_query("PRIVATE_KEY=0x").startswith("/search/code?")
    connection = FakeConnection()
    original = http.client.HTTPSConnection
    http.client.HTTPSConnection = lambda host, timeout=None: connection
    try:
        try:
            search_code("PRIVATE_KEY=0x", token="test-token", max_retries=1)
        except GithubError:
            pass
    finally:
        http.client.HTTPSConnection = original
    assert connection.request_headers["Authorization"] == "Bearer test-token"
    assert connection.request_headers["Accept"] == "application/vnd.github.text-match+json"
    assert connection.request_headers["User-Agent"] == "wallet-lab/1.0"


def test_scout_query_403_backoff_not_stop(monkeypatch):
    sleeps = []
    connections = []

    def factory(host, timeout=None):
        connection = FakeConnection()
        connections.append(connection)
        return connection

    monkeypatch.setattr(http.client, "HTTPSConnection", factory)
    try:
        search_code("mnemonic", max_retries=2, sleep=lambda delay: sleeps.append(delay))
    except GithubError as error:
        assert "403" in str(error)
    assert len(connections) == 3
    assert len(sleeps) == 2
