"""Pins: how a repository names the exact forge release it uses, and how to move it.

Every forge is installed from Git at a full commit, with the release tag in a comment for people
and for Dependabot::

    handbookforge @ git+https://github.com/cesarcastrocuba/handbookforge@<40-hex> # v0.26.0
    uses: cesarcastrocuba/coreforge/.github/workflows/reusable-hygiene.yml@<40-hex> # v0.1.0

:func:`find_pins` reads those lines from any text file (``requirements.txt``, ``pyproject.toml``,
workflows, ``docforge.lock``); :func:`check_pins` reports pins that are not exact; and
:func:`resolve_tag` / :func:`latest_tag` ask the remote, which ``status`` and ``upgrade``
commands use to say whether a newer release exists.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from .release import SEMVER
from .result import Result, Severity

SHA = re.compile(r"^[0-9a-f]{40}$")
# ``owner/repo`` followed by ``@ref`` in a git URL or a ``uses:`` line, then an optional tag comment.
# The ref stops at a quote or a comma, so a pin inside a TOML string (``pyproject.toml``) reads
# the same as one in ``requirements.txt``.
_PIN = re.compile(
    r"(?:git\+https://github\.com/|uses:\s*)(?P<repo>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?"
    r"(?:/[^@\s]*)?@(?P<ref>[^\s#\"',]+)[\"',]*(?:\s*#\s*(?P<tag>v\d+\.\d+\.\d+\S*))?"
)


@dataclass(frozen=True, order=True)
class Pin:
    file: str
    line: int
    repo: str
    ref: str
    tag: str | None

    @property
    def exact(self) -> bool:
        return bool(SHA.fullmatch(self.ref))


def find_pins(file: str, text: str, repos: Iterable[str] | None = None) -> list[Pin]:
    """Every pin in ``text``; only those of ``repos`` (``owner/name``) when given."""

    wanted = {r.lower() for r in repos} if repos is not None else None
    pins = []
    for number, line in enumerate(text.splitlines(), 1):
        for match in _PIN.finditer(line):
            repo = match.group("repo")
            if wanted is not None and repo.lower() not in wanted:
                continue
            ref = match.group("ref").split("#", 1)[0]
            pins.append(Pin(file, number, repo, ref, match.group("tag")))
    return pins


def check_pins(pins: Iterable[Pin], product: str = "coreforge") -> Result:
    """Errors for pins that are not a full commit; warnings for pins without a tag comment."""

    result = Result(command="check-pins", product=product)
    pins = sorted(pins)
    for pin in pins:
        if not pin.exact:
            result.add("pin-not-exact", f"{pin.repo}@{pin.ref} is not a full commit SHA", file=pin.file, line=pin.line)
        elif pin.tag is None:
            result.add(
                "pin-without-tag",
                f"{pin.repo}@{pin.ref[:7]} has no '# vX.Y.Z' comment",
                Severity.WARNING,
                file=pin.file,
                line=pin.line,
            )
    result.data["pins"] = [{"file": p.file, "line": p.line, "repo": p.repo, "ref": p.ref, "tag": p.tag} for p in pins]
    return result


Runner = Callable[[list[str]], str]


def _git(argv: list[str]) -> str:
    return subprocess.run(argv, capture_output=True, text=True, check=True, timeout=60).stdout


def remote_tags(url: str, runner: Runner = _git) -> dict[str, str]:
    """``{tag: commit}`` for a remote, peeling annotated tags to their commit."""

    tags: dict[str, str] = {}
    for line in runner(["git", "ls-remote", "--tags", url]).splitlines():
        sha, _, ref = line.partition("\t")
        if not ref.startswith("refs/tags/"):
            continue
        name = ref.removeprefix("refs/tags/")
        if name.endswith("^{}"):
            tags[name[:-3]] = sha
        else:
            tags.setdefault(name, sha)
    return tags


def resolve_tag(url: str, tag: str, runner: Runner = _git) -> str:
    tags = remote_tags(url, runner)
    if tag not in tags:
        raise LookupError(f"tag {tag} not found at {url}")
    return tags[tag]


def _key(tag: str, prefix: str) -> tuple[int, ...] | None:
    match = SEMVER.fullmatch(tag.removeprefix(prefix)) if tag.startswith(prefix) else None
    if not match or match.group(4):
        return None
    return tuple(int(match.group(i)) for i in (1, 2, 3))


def latest_tag(url: str, prefix: str = "v", runner: Runner = _git) -> tuple[str, str] | None:
    """The highest stable ``{prefix}X.Y.Z`` tag and its commit, or ``None``."""

    best: tuple[tuple[int, ...], str, str] | None = None
    for name, sha in remote_tags(url, runner).items():
        key = _key(name, prefix)
        if key is not None and (best is None or key > best[0]):
            best = (key, name, sha)
    return (best[1], best[2]) if best else None
