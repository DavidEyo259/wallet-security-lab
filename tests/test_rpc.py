import json

import pytest

from src.blockchain.rpc import RpcClient, RpcError


class FakeResponse:
    def __init__(self, status, body=""):
        self.status = status
        self._body = body

    def read(self):
        return self._body.encode() if isinstance(self._body, str) else self._body


class FakeConnection:
    def __init__(self, responses, timeout=None, created=None):
        self.responses = list(responses)
        self.requests = []
        self.timeout = timeout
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


def make_client(connection_responses, sleep=None, limiter=None, timeout=7.5):
    created = []
    factory = lambda endpoint: FakeConnection(connection_responses, timeout=timeout, created=created)
    client = RpcClient(
        ("https://alpha.example/rpc", "https://beta.example/rpc"),
        timeout=timeout,
        max_retries=2,
        host_limiter=limiter,
        connection_factory=factory,
        sleep=sleep or (lambda d: None),
    )
    return client, created


def rpc_ok_response(result):
    return (200, json.dumps({"jsonrpc": "2.0", "id": 1, "result": result}))


def test_successful_call_returns_result():
    client, created = make_client([rpc_ok_response("0x1234")])
    assert client.call("eth_getBalance", ["0x8827B559451E1851612C7E0fa72f745772EfBee6", "latest"]) == "0x1234"
    assert len(created) == 1
    method, path, body, headers = created[0].requests[0]
    assert method == "POST"
    assert path == "/rpc"
    assert headers["Content-Type"] == "application/json"
    decoded = json.loads(body)
    assert decoded["method"] == "eth_getBalance"
    assert decoded["params"] == ["0x8827B559451E1851612C7E0fa72f745772EfBee6", "latest"]


def test_rpc_error_in_body_raises():
    client, _ = make_client([(200, json.dumps({"jsonrpc": "2.0", "id": 1, "error": {"message": "invalid address"}}))])
    with pytest.raises(RpcError, match="invalid address"):
        client.call("eth_getBalance", ["0xbad", "latest"])


def test_http_error_status_raises():
    client, _ = make_client([(500, "internal error")])
    with pytest.raises(RpcError, match="HTTP 500") as excinfo:
        client.call("eth_getBalance", ["0x8827B559451E1851612C7E0fa72f745772EfBee6", "latest"])
    assert excinfo.value.status == 500
    assert excinfo.value.body == "internal error"


def test_invalid_json_raises():
    client, _ = make_client([(200, "not json")])
    with pytest.raises(RpcError, match="invalid JSON"):
        client.call("eth_getBalance", ["0x8827B559451E1851612C7E0fa72f745772EfBee6", "latest"])


def test_connection_error_retries_then_raises():
    sleeps = []
    client, _ = make_client(
        [OSError("connection refused"), OSError("connection refused"), OSError("connection refused")],
        sleep=lambda d: sleeps.append(d),
    )
    with pytest.raises(RpcError, match="connection refused"):
        client.call("eth_getBalance", ["0x8827B559451E1851612C7E0fa72f745772EfBee6", "latest"])
    assert len(sleeps) == 2  # max_retries=2 -> 3 attempts, 2 sleeps


def test_timeout_is_passed_to_connection():
    client, created = make_client([rpc_ok_response("0x0")])
    client.call("eth_getBalance", ["0x8827B559451E1851612C7E0fa72f745772EfBee6", "latest"])
    assert created[-1].timeout == 7.5


def test_one_request_per_second_per_host(monkeypatch):
    class FakeTime:
        def __init__(self, now=0.0):
            self.now = now
            self.sleeps = []

        def monotonic(self):
            return self.now

        def sleep(self, delay):
            self.sleeps.append(delay)
            self.now += delay

    fake = FakeTime(now=1.0)
    monkeypatch.setattr("src.blockchain.rpc.time", fake)
    responses = [rpc_ok_response("0x3e8"), rpc_ok_response("0x3e8")]
    client, _ = make_client(responses, sleep=fake.sleep, timeout=7.5)
    client.call("eth_getBalance", ["0x8827B559451E1851612C7E0fa72f745772EfBee6", "latest"], endpoint="https://same.host.example/rpc")
    client.call("eth_getBalance", ["0x8827B559451E1851612C7E0fa72f745772EfBee6", "latest"], endpoint="https://same.host.example/rpc2")
    assert fake.sleeps == [1.0]
