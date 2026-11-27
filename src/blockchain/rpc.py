"""Pooled JSON-RPC client for blockchain nodes.

Every call carries a socket timeout, is rate limited to one request per
second per host, and is retried up to three times with jittered backoff.
"""

from __future__ import annotations

import http.client
import json
import threading
import time
from typing import Any, Callable
from urllib.parse import urlsplit

from src.utils.retry import (
    DEFAULT_BASE_DELAY,
    DEFAULT_MAX_DELAY,
    DEFAULT_MAX_RETRIES,
    RetryError,
    call as retry_call,
)


class RpcError(Exception):
    """Raised when a node cannot be reached or returns an error.

    How it fails: the last transport or response error is raised to the
    caller; a balance from a failing node is treated as unknown and must
    never be used to sign a transaction.
    """

    def __init__(
        self,
        message: str,
        endpoint: str = "",
        status: int | None = None,
        body: str = "",
    ) -> None:
        super().__init__(message)
        self.endpoint = endpoint
        self.status = status
        self.body = body


class _HostLimiter:
    """Allow at most one request per second per host."""

    def __init__(self, min_interval: float = 1.0) -> None:
        self.min_interval = min_interval
        self._last_call: dict[str, float] = {}
        self._lock = threading.Lock()

    def acquire(self, host: str) -> None:
        while True:
            with self._lock:
                now = time.monotonic()
                last = self._last_call.get(host)
                if last is None:
                    # First call to a host is served immediately.
                    self._last_call[host] = now
                    return
                wait = self.min_interval - (now - last)
                if wait <= 0:
                    self._last_call[host] = now
                    return
                delay = wait
            time.sleep(delay)


class _ConnectionPool:
    """One persistent HTTP(S) connection per (scheme, host, port)."""

    def __init__(self, timeout: float) -> None:
        self.timeout = timeout
        self._connections: dict[tuple[str, str, int], http.client.HTTPConnection] = {}
        self._lock = threading.Lock()

    def connection_for(self, endpoint: str) -> http.client.HTTPConnection:
        parsed = urlsplit(endpoint)
        key = (
            parsed.scheme,
            parsed.hostname or "",
            parsed.port or (443 if parsed.scheme == "https" else 80),
        )
        with self._lock:
            conn = self._connections.get(key)
            if conn is None:
                if parsed.scheme == "https":
                    conn = http.client.HTTPSConnection(key[1], key[2], timeout=self.timeout)
                else:
                    conn = http.client.HTTPConnection(key[1], key[2], timeout=self.timeout)
                self._connections[key] = conn
            return conn

    def close(self) -> None:
        with self._lock:
            for conn in self._connections.values():
                try:
                    conn.close()
                except Exception:  # noqa: BLE001 - best effort at shutdown
                    pass
            self._connections.clear()


class RpcClient:
    """JSON-RPC 2.0 client over a pooled connection per host."""

    def __init__(
        self,
        endpoints: tuple[str, ...],
        *,
        timeout: float = 15.0,
        max_retries: int = DEFAULT_MAX_RETRIES,
        host_limiter: _HostLimiter | None = None,
        connection_factory: Callable[[str], http.client.HTTPConnection] | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not endpoints:
            raise ValueError("at least one RPC endpoint is required")
        self.endpoints = tuple(endpoints)
        self.timeout = timeout
        self.max_retries = max_retries
        self._limiter = host_limiter or _HostLimiter()
        self._sleep = sleep
        self._round_robin = 0
        self._rr_lock = threading.Lock()
        self._pool = None if connection_factory is not None else _ConnectionPool(timeout)
        self._connection_factory = connection_factory

    def _conn_for(self, endpoint: str) -> http.client.HTTPConnection:
        if self._connection_factory is not None:
            return self._connection_factory(endpoint)
        assert self._pool is not None
        return self._pool.connection_for(endpoint)

    def _next_endpoint(self) -> str:
        with self._rr_lock:
            endpoint = self.endpoints[self._round_robin % len(self.endpoints)]
            self._round_robin += 1
            return endpoint

    def _request_once(self, endpoint: str, method: str, params: Any) -> Any:
        parsed = urlsplit(endpoint)
        self._limiter.acquire(parsed.hostname or "")
        payload = json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        ).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        conn = self._conn_for(endpoint)
        try:
            conn.request("POST", parsed.path or "/", body=payload, headers=headers)
            response = conn.getresponse()
            body = response.read().decode("utf-8", "replace")
        except (OSError, http.client.HTTPException) as error:
            raise RpcError(str(error), endpoint=endpoint) from error
        if response.status >= 400:
            raise RpcError(
                f"HTTP {response.status}",
                endpoint=endpoint,
                status=response.status,
                body=body,
            )
        try:
            decoded = json.loads(body)
        except json.JSONDecodeError as error:
            raise RpcError("invalid JSON response", endpoint=endpoint, body=body) from error
        if isinstance(decoded, dict) and "error" in decoded:
            err = decoded["error"]
            message = err.get("message", "rpc error") if isinstance(err, dict) else str(err)
            raise RpcError(str(message), endpoint=endpoint, body=body)
        return decoded.get("result") if isinstance(decoded, dict) else None

    def call(self, method: str, params: Any = None, endpoint: str | None = None) -> Any:
        """Run a JSON-RPC method with retries and jittered backoff.

        How it fails: if every attempt fails, the last :class:`RpcError`
        is raised.  A failed node's balance must never be used to sign.
        """
        target = endpoint or self._next_endpoint()

        def attempt() -> Any:
            return self._request_once(target, method, params)

        try:
            return retry_call(
                attempt,
                max_retries=self.max_retries,
                base_delay=DEFAULT_BASE_DELAY,
                max_delay=DEFAULT_MAX_DELAY,
                sleep=self._sleep,
            )
        except RetryError as error:
            raise error.last_exception from error

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
