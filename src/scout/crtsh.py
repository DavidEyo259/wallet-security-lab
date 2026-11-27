"""Certificate transparency log discovery (phase six).

Queries crt.sh for certificates issued in the last day for domains of
interest, so the harvester can prioritise freshly deployed front-ends that
may have leaked keys.

This module is pure network logic: it performs read-only GET requests to the
public crt.sh JSON API and returns matching certificate records. It does not
alter any remote system.
"""

from __future__ import annotations

import http.client
import json
import time
from typing import Any
from urllib.parse import urlencode

from src.utils.retry import DEFAULT_BASE_DELAY, DEFAULT_MAX_DELAY, DEFAULT_MAX_RETRIES, call as retry_call


class CrtshError(Exception):
    """Raised when crt.sh cannot be reached or returns an invalid response.

    How it fails: the last transport or parse error is raised to the caller;
    callers treat the result as "no data" rather than as evidence of a leak.
    """


def _fetch_json(
    host: str,
    path: str,
    *,
    timeout: float = 15.0,
    max_retries: int = DEFAULT_MAX_RETRIES,
    sleep=lambda d: None,
) -> Any:
    """Perform a single GET request to crt.sh and return the parsed JSON.

    How it fails: raises :class:`CrtshError` on transport failure, HTTP error
    status, or invalid JSON.  Retries with jittered backoff.
    """

    def attempt() -> Any:
        conn = http.client.HTTPSConnection(host, timeout=timeout)
        try:
            conn.request("GET", path)
            response = conn.getresponse()
            body = response.read().decode("utf-8", "replace")
        except (OSError, http.client.HTTPException) as error:
            raise CrtshError(str(error)) from error
        finally:
            conn.close()
        if response.status >= 400:
            raise CrtshError(f"HTTP {response.status}")
        try:
            return json.loads(body)
        except json.JSONDecodeError as error:
            raise CrtshError("invalid JSON from crt.sh") from error

    try:
        return retry_call(
            attempt,
            max_retries=max_retries,
            base_delay=DEFAULT_BASE_DELAY,
            max_delay=DEFAULT_MAX_DELAY,
            sleep=sleep,
        )
    except CrtshError:
        raise
    except Exception as error:  # RetryError wrapping the last CrtshError
        last = getattr(error, "last_exception", error)
        raise CrtshError(str(last)) from last


def recent_certificates(
    domain: str,
    *,
    minutes: int = 1440,
    host: str = "crt.sh",
    sleep=lambda d: None,
) -> list[dict[str, Any]]:
    """Return certificates for ``domain`` seen within the last ``minutes``.

    Queries the crt.sh JSON API with a ``?after=`` timestamp so only newly
    issued certificates are returned.  Results are sorted newest first.

    How it fails: raises :class:`CrtshError` if crt.sh is unreachable or
    returns malformed data; the caller treats this as "no fresh certificates".
    """
    after = int(time.time()) - minutes * 60
    query = urlencode({"q": domain, "after": str(after), "output": "json"})
    path = f"/?{query}"
    data = _fetch_json(host, path, sleep=sleep)
    if not isinstance(data, list):
        return []
    records: list[dict[str, Any]] = []
    for entry in data:
        if isinstance(entry, dict):
            records.append(entry)
    records.sort(
        key=lambda item: str(item.get("entry_timestamp", "")),
        reverse=True,
    )
    return records
