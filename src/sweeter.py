import json
import os
from urllib.error import URLError
from urllib.request import Request, urlopen


def submit_derivation(payload, expected_digest, local_derivation):
    """Submit a derivation to Sweeter, or derive locally if it is unavailable."""
    url = os.getenv("SWEETER_URL")
    key = os.getenv("SWEETER_KEY")
    if not url or not key:
        return local_derivation(payload, expected_digest)

    request = Request(
        url.rstrip("/") + "/",
        data=json.dumps(
            {
                "kind": "derive",
                "payload": payload,
                "expected_digest": expected_digest,
            }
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
        return local_derivation(payload, expected_digest)
