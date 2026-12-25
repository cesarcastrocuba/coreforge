"""Keep every repository on the registry's stack without a manual repin wave (``CF-DEC-016``).

Two steps, both run by the ``stack-sync`` workflow:

1. :func:`bump_registry` moves ``stack.forges`` in ``sdlc/repos.json`` to each forge's newest
   release tag, so a release is never left out of the registry. :func:`write_registry` writes it
   to CoreForge's checkout with the packaged copy (``src/coreforge/registry.json``) and CoreForge's
   own pins aligned, so the registry pull request passes CoreForge's own checks.
2. :func:`sync_checkout` rewrites one repository's pins to the registry (:func:`repin_stack`) and
   refreshes its generated blocks and ``uv.lock``; a repository whose pins already match but whose
   generated blocks are stale gets the refreshed blocks alone. The workflow pushes that to one
   branch per repository (:data:`BRANCH`) and opens or updates one pull request
   (:func:`open_pull_request`).

The pull requests run each repository's own checks, so a forge release that breaks a product is
seen in that product's pull request before anything merges.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Callable, Mapping, MutableMapping
from pathlib import Path
from typing import Any

from .stack import repin_stack, version_key

BRANCH = "build/stack-sync"
"""The branch each repository's alignment pull request comes from."""
REGISTRY_BRANCH = "build/stack-registry"
"""The branch of CoreForge's registry pull request."""
TITLE = "build: align pins with the CoreForge registry"
BLOCKS = "generated blocks"
"""The ``name`` of the change :func:`sync_checkout` reports for a refreshed Markdown file."""
REGISTRY_TITLE = "build(registry): the stack follows the latest forge releases"

Http = Callable[[str, str, Any], Any]
_TAG = re.compile(r"^([0-9a-f]{40})\s+refs/tags/(v\d+\.\d+\.\d+)(\^\{\})?$")


def release_tags(url: str) -> dict[str, str]:
    """``{tag: commit}`` for the ``vX.Y.Z`` tags of a git remote; annotated tags are peeled."""

    out = subprocess.run(["git", "ls-remote", "--tags", url], check=True, capture_output=True, text=True).stdout
    tags: dict[str, str] = {}
    peeled: dict[str, str] = {}
    for line in out.splitlines():
        if match := _TAG.match(line.strip()):
            (peeled if match.group(3) else tags)[match.group(2)] = match.group(1)
    return {**tags, **peeled}


def latest_forges(registry: Mapping[str, Any], base: str = "https://github.com") -> dict[str, dict[str, str]]:
    """The newest release of every forge in ``stack.forges``: ``{forge: {version, sha}}``."""

    owner = registry.get("owner")
    latest = {}
    for forge in registry.get("stack", {}).get("forges", {}):
        tags = release_tags(f"{base.rstrip('/')}/{owner}/{forge}.git")
        if tags:
            tag = max(tags, key=version_key)
            latest[forge] = {"version": tag, "sha": tags[tag]}
    return latest


def bump_registry(registry: MutableMapping[str, Any], latest: Mapping[str, Mapping[str, str]]) -> list[str]:
    """Move ``stack.forges`` to newer releases in place; one line per change."""

    forges = registry.setdefault("stack", {}).setdefault("forges", {})
    changes = []
    for forge, release in sorted(latest.items()):
        current = forges.get(forge, {})
        version = current.get("version") if isinstance(current, Mapping) else current
        if version and version_key(release["version"]) <= version_key(str(version)):
            continue
        forges[forge] = {"version": release["version"], "sha": release["sha"]}
        changes.append(f"{forge} {version or 'none'} -> {release['version']}")
    return changes


def sync_checkout(root: Path, registry: Mapping[str, Any], repo: str, *, lock: bool = True) -> list[dict[str, Any]]:
    """Align one checkout with the registry: pins, the stack and versions blocks and ``uv.lock``.

    The generated blocks are refreshed even when no pin moves: a repository whose pins moved by
    other means (a Dependabot or a hand-made pull request) keeps a stale versions block otherwise,
    and the documentation audit stays red. Each refreshed file is one change named :data:`BLOCKS`.
    """

    from .docs import check_blocks, load_settings
    from .stack import DOCS_BEGIN, write_stack_docs

    changes = repin_stack(root, registry, repo=repo)
    contributing = root / "CONTRIBUTING.md"
    if changes and contributing.is_file() and DOCS_BEGIN in contributing.read_text(encoding="utf-8"):
        write_stack_docs(root, registry, repo=repo)
    settings = load_settings(root)
    written = check_blocks(root, registry, repo, write=True, exclude=settings.get("history", [])).data["written"]
    if not changes:
        changes = [{"name": BLOCKS, "old": "stale", "new": "refreshed", "file": path, "line": 1} for path in written]
        return changes
    moved = sorted({str(c["name"]) for c in changes if "/" not in str(c["name"]) and c["name"] != BLOCKS})
    if lock and moved and (root / "uv.lock").is_file() and shutil.which("uv"):
        upgrade = [arg for name in moved for arg in ("--upgrade-package", name)]
        subprocess.run(["uv", "lock", *upgrade], cwd=root, check=True, capture_output=True)
    return changes


def write_registry(root: Path, registry: Mapping[str, Any], repo: str = "coreforge") -> list[dict[str, Any]]:
    """Write a bumped registry to CoreForge's checkout ``root`` so its own checks pass.

    Writes ``sdlc/repos.json`` and the packaged copy ``src/coreforge/registry.json`` (they must be
    identical), then aligns CoreForge's own pins (for example its site's DesignForge) with
    :func:`sync_checkout`. Returns the pin changes.
    """

    text = json.dumps(registry, indent=2, ensure_ascii=False) + "\n"
    (root / "sdlc" / "repos.json").write_text(text, encoding="utf-8")
    packaged = root / "src" / "coreforge" / "registry.json"
    if packaged.is_file():
        packaged.write_text(text, encoding="utf-8")
    return sync_checkout(root, registry, repo)


def describe_failure(exc: BaseException, secret: str = "") -> str:
    """One line for a failed step: a git or uv error carries its stderr, with ``secret`` masked."""

    text = str(exc)
    stderr = getattr(exc, "stderr", None)
    if isinstance(stderr, bytes):
        stderr = stderr.decode("utf-8", "replace")
    if stderr and stderr.strip():
        text += ": " + " ".join(stderr.split())[-600:]
    return text.replace(secret, "***") if secret else text


def pull_request_body(repo: str, changes: list[dict[str, Any]], run_url: str = "") -> str:
    lines = [
        f"The CoreForge registry (`sdlc/repos.json`) moved on; this aligns `{repo}` with it (`CF-DEC-016`).",
        "",
        "| Pin | From | To | Where |",
        "| --- | --- | --- | --- |",
    ]
    for change in changes:
        lines.append(f"| {change['name']} | {change['old']} | {change['new']} | `{change['file']}:{change['line']}` |")
    lines += [
        "",
        "Written by `coreforge stack-sync`: pins, the generated stack and versions blocks and `uv.lock`.",
        "This repository's own checks decide whether the new versions work here.",
    ]
    if run_url:
        lines += ["", f"Run: {run_url}"]
    return "\n".join(lines) + "\n"


def open_pull_request(
    http: Http,
    full_name: str,
    *,
    branch: str,
    title: str,
    body: str,
    base: str = "main",
    api: str = "https://api.github.com",
) -> tuple[str, int]:
    """Create the pull request from ``branch``, or refresh the open one. Returns (action, number)."""

    owner = full_name.split("/", 1)[0]
    found = http("GET", f"{api}/repos/{full_name}/pulls?state=open&head={owner}:{branch}&per_page=10", None)
    if found:
        number = int(found[0]["number"])
        http("PATCH", f"{api}/repos/{full_name}/pulls/{number}", {"title": title, "body": body})
        return "updated", number
    created = http(
        "POST", f"{api}/repos/{full_name}/pulls", {"title": title, "head": branch, "base": base, "body": body}
    )
    return "created", int(created["number"])


def enable_auto_merge(http: Http, node_id: str, api: str = "https://api.github.com") -> None:
    """Squash-merge the pull request by itself once its required checks pass."""

    query = (
        "mutation($id: ID!) { enablePullRequestAutoMerge(input: {pullRequestId: $id, mergeMethod: SQUASH})"
        " { clientMutationId } }"
    )
    http("POST", f"{api}/graphql", {"query": query, "variables": {"id": node_id}})
