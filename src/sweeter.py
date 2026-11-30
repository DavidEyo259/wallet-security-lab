import json
import os
from urllib.error import URLError
from urllib.request import Request, urlopen


ALLOWED_KEYS = {"mnemonic", "paths"}


def _canonical_payload(payload):
    if not isinstance(payload, dict):
        raise ValueError("payload must be a mapping")
    if set(payload) != ALLOWED_KEYS:
        raise ValueError("payload must contain exactly mnemonic and paths")
    return {"mnemonic": payload["mnemonic"], "paths": payload["paths"]}


def submit_derivation(payload, expected_digest, local_derivation):
    """Try the fleet first; local fallback derives only when fleet access fails."""
    url = os.getenv("SWEETER_URL")
    key = os.getenv("SWEETER_KEY")
    clean_payload = _canonical_payload(payload)
    if not url or not key:
        return local_derivation(clean_payload, expected_digest)

    request = Request(
        url.rstrip("/") + "/",
        data=json.dumps(
            {
                "kind": "derive",
                "payload": clean_payload,
            },
            sort_keys=True,
        ).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, OSError, json.JSONDecodeError):
        return local_derivation(clean_payload, expected_digest)
