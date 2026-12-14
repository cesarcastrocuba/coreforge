"""One pull request comment per report, updated in place instead of piling up.

The comment carries a hidden marker, ``<!-- coreforge:<key> -->``. :func:`upsert_comment` edits
the comment that has it, or creates one. A workflow uses it to keep a short CI report at the top
of the conversation: ``coreforge pr-comment --key ci --body-file summary.md``.

It talks to the GitHub REST API with the standard library; the token needs
``pull-requests: write`` (or ``issues: write``).
"""

from __future__ import annotations

import json
import os
import urllib.request
from collections.abc import Callable
from typing import Any

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
Http = Callable[[str, str, dict[str, Any] | None], Any]


def marker(key: str) -> str:
    return f"<!-- coreforge:{key} -->"


def _http(token: str) -> Http:
    def call(method: str, url: str, payload: dict[str, Any] | None) -> Any:
        if not url.startswith("https://"):
            raise ValueError(f"refusing a non-HTTPS API URL: {url}")
        data = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(url, data=data, method=method)  # noqa: S310 (HTTPS checked above)
        request.add_header("Authorization", f"Bearer {token}")
        request.add_header("Accept", "application/vnd.github+json")
        request.add_header("X-GitHub-Api-Version", "2022-11-28")
        if data is not None:
            request.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 (fixed https API URL)
            body = response.read()
        return json.loads(body) if body else None

    return call


def upsert_comment(
    repo: str, number: int, key: str, body: str, *, token: str | None = None, http: Http | None = None
) -> tuple[str, int]:
    """Create or update the marked comment. Returns ``("created" | "updated", comment id)``."""

    if http is None:
        token = token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not token:
            raise ValueError("set GITHUB_TOKEN (or GH_TOKEN) to comment on a pull request")
        http = _http(token)
    tag = marker(key)
    text = f"{tag}\n{body.rstrip()}\n"
    page = 1
    while True:
        comments = http("GET", f"{API}/repos/{repo}/issues/{number}/comments?per_page=100&page={page}", None)
        for comment in comments:
            if tag in (comment.get("body") or ""):
                http("PATCH", f"{API}/repos/{repo}/issues/comments/{comment['id']}", {"body": text})
                return "updated", int(comment["id"])
        if len(comments) < 100:
            break
        page += 1
    created = http("POST", f"{API}/repos/{repo}/issues/{number}/comments", {"body": text})
    return "created", int(created["id"])
