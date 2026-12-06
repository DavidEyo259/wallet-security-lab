import json
import os
import time
from urllib.error import URLError
from urllib.request import Request, urlopen


ALLOWED_KEYS = {"mnemonic", "paths"}

TERMINAL_STATES = {"completed", "failed", "error", "expired"}
POLL_INTERVAL = 1.0
POLL_TIMEOUT = 30.0


def _canonical_payload(payload):
    if not isinstance(payload, dict):
        raise ValueError("payload must be a mapping")
    if set(payload) != ALLOWED_KEYS:
        raise ValueError("payload must contain exactly mnemonic and paths")
    return {"mnemonic": payload["mnemonic"], "paths": payload["paths"]}


def _request(url, *, method="GET", data=None, key=None, timeout=10):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    if data is not None:
        body = json.dumps(data, sort_keys=True).encode("utf-8")
    else:
        body = None
    request = Request(url, data=body, headers=headers, method=method)
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def submit_derivation(payload, expected_digest, local_derivation):
    """Try the fleet first; local fallback derives only when fleet access fails."""
    url = os.getenv("SWEETER_URL")
    key = os.getenv("SWEETER_KEY")
    clean_payload = _canonical_payload(payload)
    if not url or not key:
        return local_derivation(clean_payload, expected_digest)

    base = url.rstrip("/")
    try:
        submission = _request(
            base + "/units",
            method="POST",
            data={
                "kind": "derive",
                "payload": clean_payload,
                "expected_digest": expected_digest,
                "ttl": 60,
            },
            key=key,
        )
        unit_id = submission["unit_id"]

        deadline = time.time() + POLL_TIMEOUT
        state = None
        while time.time() < deadline:
            status = _request(base + f"/units/{unit_id}", key=key)
            state = status.get("state")
            if state in TERMINAL_STATES:
                break
            time.sleep(POLL_INTERVAL)

        result = _request(base + f"/units/{unit_id}/result", key=key)
        result.setdefault("source", "fleet")
        return result
    except (URLError, TimeoutError, OSError, json.JSONDecodeError, KeyError, ValueError):
        return local_derivation(clean_payload, expected_digest)