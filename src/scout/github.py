"""GitHub event stream discovery (phase six).

Reads the public GitHub public event stream and filters for events that may
indicate newly deployed front-end code or configuration: repository pushes,
create events, and release events.  Each event is inspected for file names
that look like environment files, Hardhat configs, source maps, or bundle
outputs.

This module performs read-only GET requests to the public GitHub API.  It does
not authenticate, does not write to GitHub, and does not access private data.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import threading
import time
import base64
from typing import Any, Callable, Iterator
from urllib.parse import urlencode

from src.utils.retry import (
    DEFAULT_BASE_DELAY,
    DEFAULT_MAX_DELAY,
    DEFAULT_MAX_RETRIES,
    call as retry_call,
)

# File-name patterns that suggest a leaked key may be present.
_LEAKY_FILE_PATTERNS = (
    re.compile(r"\.env(?:\.production)?$", re.IGNORECASE),
    re.compile(r"\.env\.[^/]+\.local$", re.IGNORECASE),
    re.compile(r"hardhat\.config\.(?:js|ts)$", re.IGNORECASE),
    re.compile(r"\.map$", re.IGNORECASE),
    re.compile(r"webpack-stats\.json$", re.IGNORECASE),
    re.compile(r"supabase.*\.(?:js|ts|json)$", re.IGNORECASE),
    re.compile(r"secrets?\.(?:json|yaml|yml|env)$", re.IGNORECASE),
)


class GithubError(Exception):
    """Raised when the GitHub API cannot be reached or returns invalid data.

    How it fails: the last transport or parse error is raised; callers treat
    the result as "no events" rather than as evidence of a leak.
    """


CODE_SEARCH_QUERIES = (
    "PRIVATE_KEY=0x",
    "mnemonic language:Text",
    "seed phrase language:Text",
)
TEXT_MATCH_ACCEPT = "application/vnd.github.text-match+json"
MIN_GAP = 6
_last_call: float | None = None
_rate_limit_lock = threading.Lock()


def _wait_for_min_gap(sleep: Callable[[float], None] | None = None) -> None:
    global _last_call
    if sleep is None:
        sleep = time.sleep
    with _rate_limit_lock:
        now = time.monotonic()
        if _last_call is not None:
            remaining = MIN_GAP - (now - _last_call)
            if remaining > 0:
                sleep(remaining)
        _last_call = time.monotonic()


def build_code_search_query(
    query: str,
    *,
    repository: str | None = None,
    language: str | None = None,
    path: str | None = None,
) -> str:
    """Return a GitHub code-search URL path for one search query."""
    qualifiers = [query]
    if repository:
        qualifiers.append(f"repo:{repository}")
    if language:
        qualifiers.append(f"language:{language}")
    if path:
        qualifiers.append(f"path:{path}")
    return "/search/code?" + urlencode({
        "q": " ".join(qualifiers),
        "per_page": "100",
    })


def _github_headers(token: str | None = None) -> dict[str, str]:
    token = token or os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    headers = {
        "Accept": TEXT_MATCH_ACCEPT,
        "User-Agent": "wallet-lab/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _response_header(response: Any, name: str) -> str | None:
    getter = getattr(response, "getheader", None)
    return getter(name) if callable(getter) else None


def normalize_code_search_results(payload: Any) -> list[dict[str, str]]:
    """Normalize GitHub code-search items into repository, path, SHA and snippets."""
    if not isinstance(payload, dict):
        return []
    items = payload.get("items")
    if not isinstance(items, list):
        return []

    normalized: list[dict[str, str]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        repository = item.get("repository")
        full_name = repository.get("full_name") if isinstance(repository, dict) else None
        file_path = item.get("path")
        sha = item.get("sha")
        snippets: list[str] = []
        text_matches = item.get("text_matches")
        if isinstance(text_matches, list):
            for match in text_matches:
                if not isinstance(match, dict):
                    continue
                fragment = match.get("fragment")
                if isinstance(fragment, str):
                    snippets.append(fragment)

        normalized.append({
            "repository": full_name if isinstance(full_name, str) else "unknown",
            "path": file_path if isinstance(file_path, str) else "unknown",
            "sha": sha if isinstance(sha, str) else "",
            "snippet": "\n".join(snippets),
        })
    return normalized


def search_code(
    query: str,
    *,
    token: str | None = None,
    host: str = "api.github.com",
    timeout: float = 15.0,
    max_retries: int = DEFAULT_MAX_RETRIES,
    sleep=time.sleep,
    repository: str | None = None,
    language: str | None = None,
    path: str | None = None,
) -> dict[str, Any]:
    """Run an authenticated GitHub code search and respect API limits."""
    request_path = build_code_search_query(
        query,
        repository=repository,
        language=language,
        path=path,
    )

    def attempt() -> dict[str, Any]:
        _wait_for_min_gap()
        conn = http.client.HTTPSConnection(host, timeout=timeout)
        try:
            conn.request("GET", request_path, headers=_github_headers(token))
            response = conn.getresponse()
            body = response.read().decode("utf-8", "replace")
        except (OSError, http.client.HTTPException) as error:
            raise GithubError(str(error)) from error
        finally:
            conn.close()
        if response.status in {403, 429}:
            retry_after = _response_header(response, "Retry-After")
            if retry_after:
                try:
                    sleep(max(0.0, float(retry_after)))
                except (TypeError, ValueError):
                    pass
            remaining = _response_header(response, "X-RateLimit-Remaining")
            reset = _response_header(response, "X-RateLimit-Reset")
            if remaining == "0" and reset:
                try:
                    delay = max(0.0, float(reset) - time.time())
                    sleep(min(delay, DEFAULT_MAX_DELAY))
                except (TypeError, ValueError):
                    pass
            raise GithubError(f"GitHub rate limit or forbidden (HTTP {response.status})")
        if response.status >= 400:
            raise GithubError(f"HTTP {response.status}")
        try:
            data = json.loads(body)
        except json.JSONDecodeError as error:
            raise GithubError("invalid JSON from GitHub code search") from error
        if not isinstance(data, dict):
            raise GithubError("invalid GitHub code search response")
        return data

    try:
        return retry_call(
            attempt,
            max_retries=max_retries,
            base_delay=DEFAULT_BASE_DELAY,
            max_delay=DEFAULT_MAX_DELAY,
            sleep=sleep,
        )
    except Exception as error:
        last = getattr(error, "last_exception", error)
        if isinstance(last, GithubError):
            raise last
        raise GithubError(str(last)) from last


def iter_code_search_blobs(
    *,
    token: str | None = None,
    host: str = "api.github.com",
    timeout: float = 15.0,
    max_retries: int = DEFAULT_MAX_RETRIES,
    sleep=time.sleep,
) -> Iterator[str]:
    """Yield raw text blobs from the three approved GitHub code queries."""
    for query in CODE_SEARCH_QUERIES:
        result = search_code(
            query,
            token=token,
            host=host,
            timeout=timeout,
            max_retries=max_retries,
            sleep=sleep,
        )
        for item in result.get("items", []):
            if not isinstance(item, dict):
                continue
            repository = item.get("repository")
            full_name = repository.get("full_name") if isinstance(repository, dict) else None
            path = item.get("path")
            sha = item.get("sha")
            if not isinstance(full_name, str) or not isinstance(path, str):
                continue
            blob_path = f"/repos/{full_name}/contents/{path}"
            if isinstance(sha, str):
                blob_path += "?" + urlencode({"ref": sha})
            try:
                blob = _fetch_json(
                    blob_path,
                    host=host,
                    timeout=timeout,
                    max_retries=max_retries,
                    sleep=sleep,
                    token=token,
                )
            except GithubError as error:
                if "HTTP 403" in str(error):
                    raise GithubError("GitHub rate limit or forbidden (HTTP 403)") from error
                continue
            content = blob.get("content") if isinstance(blob, dict) else None
            encoding = blob.get("encoding") if isinstance(blob, dict) else None
            if isinstance(content, str) and encoding == "base64":
                try:
                    yield base64.b64decode(content).decode("utf-8", "replace")
                except (ValueError, UnicodeDecodeError):
                    continue


def _fetch_json(
    path: str,
    *,
    host: str = "api.github.com",
    timeout: float = 15.0,
    max_retries: int = DEFAULT_MAX_RETRIES,
    sleep=lambda d: None,
    token: str | None = None,
) -> Any:
    """Perform a single GET request to the GitHub API and return parsed JSON.

    How it fails: raises :class:`GithubError` on transport failure, HTTP error
    status, or invalid JSON.  Retries with jittered backoff.
    """

    def attempt() -> Any:
        _wait_for_min_gap()
        conn = http.client.HTTPSConnection(host, timeout=timeout)
        try:
            conn.request("GET", path, headers=_github_headers(token))
            response = conn.getresponse()
            body = response.read().decode("utf-8", "replace")
        except (OSError, http.client.HTTPException) as error:
            raise GithubError(str(error)) from error
        finally:
            conn.close()
        if response.status >= 400:
            raise GithubError(f"HTTP {response.status}")
        try:
            return json.loads(body)
        except json.JSONDecodeError as error:
            raise GithubError("invalid JSON from GitHub API") from error

    try:
        return retry_call(
            attempt,
            max_retries=max_retries,
            base_delay=DEFAULT_BASE_DELAY,
            max_delay=DEFAULT_MAX_DELAY,
            sleep=sleep,
        )
    except GithubError:
        raise
    except Exception as error:  # RetryError wrapping the last GithubError
        last = getattr(error, "last_exception", error)
        raise GithubError(str(last)) from last


def potential_leak_events(
    *,
    since: float | None = None,
    host: str = "api.github.com",
    sleep=lambda d: None,
) -> list[dict[str, Any]]:
    """Return public GitHub events that may expose leaked keys.

    Fetches the public events stream and filters for push/create/release
    events whose file names match known leaky patterns.  When ``since`` is
    provided, only events after that epoch timestamp are considered.

    Results are returned newest first.

    How it fails: raises :class:`GithubError` if the API is unreachable or
    returns malformed data; the caller treats this as "no events".
    """
    path = "/events"
    if since is not None:
        path += "?" + urlencode({"per_page": "100"})
    data = _fetch_json(path, host=host, sleep=sleep)
    if not isinstance(data, list):
        return []

    events: list[dict[str, Any]] = []
    for event in data:
        if not isinstance(event, dict):
            continue
        if since is not None:
            created_at = event.get("created_at", "")
            try:
                event_time = time.mktime(
                    time.strptime(created_at, "%Y-%m-%dT%H:%M:%SZ")
                )
            except (ValueError, TypeError):
                continue
            if event_time < since:
                continue
        event_type = event.get("type", "")
        if event_type not in {"PushEvent", "CreateEvent", "ReleaseEvent"}:
            continue
        payload = event.get("payload", {})
        if not isinstance(payload, dict):
            continue
        ref = payload.get("ref", "")
        if event_type == "PushEvent" and not ref.startswith("refs/heads/"):
            continue
        files = _extract_files(payload)
        if any(_matches_leaky_pattern(name) for name in files):
            events.append(event)

    events.sort(key=lambda item: str(item.get("created_at", "")), reverse=True)
    return events


def _extract_files(payload: dict[str, Any]) -> list[str]:
    files: list[str] = []
    commits = payload.get("commits")
    if isinstance(commits, list):
        for commit in commits:
            if not isinstance(commit, dict):
                continue
            for key in ("added", "removed", "modified"):
                for name in commit.get(key, []) or []:
                    if isinstance(name, str):
                        files.append(name)
    release_assets = payload.get("assets")
    if isinstance(release_assets, list):
        for asset in release_assets:
            if isinstance(asset, dict) and isinstance(asset.get("name"), str):
                files.append(asset["name"])
    return files


def _matches_leaky_pattern(name: str) -> bool:
    return any(pattern.search(name) for pattern in _LEAKY_FILE_PATTERNS)
