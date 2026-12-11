"""One rule source for branch names, pull request titles, commit messages and release tags.

Local hooks (``commit-msg``, ``pre-push``) and CI call the same checks, so a name that passes on a
laptop passes in CI. The defaults are the SDLC baseline (``sdlc/README.md``): ``<type>/<topic>``
branches, Conventional Commit titles and ``vX.Y.Z`` tags. A repository adds its own types or
limits in ``pyproject.toml``::

    [tool.coreforge.conventions]
    extra-types = ["spec", "data", "golden"]
    branch-max = 60
    header-max = 100
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from .release import is_semver
from .result import Result, Severity

DEFAULT_TYPES = (
    "feat",
    "fix",
    "docs",
    "content",
    "refactor",
    "perf",
    "test",
    "build",
    "ci",
    "chore",
    "release",
    "revert",
)
# Branch prefixes that tools create by default; the hint tells their user what to use instead.
TOOL_PREFIXES = ("claude/", "codex/", "copilot/", "cursor/", "devin/", "jules/")
_TOPIC = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
_SCOPE = re.compile(r"^[a-z0-9._/-]+$")
# Lines git and tools add to a message that are not part of it.
_IGNORED_SUBJECTS = ("Merge ", 'Revert "', "fixup! ", "squash! ", "amend! ")


@dataclass(frozen=True)
class Conventions:
    types: tuple[str, ...] = DEFAULT_TYPES
    branch_max: int = 60
    header_max: int = 100
    exempt_branches: tuple[str, ...] = ("dependabot/",)
    tag_prefix: str = "v"
    allow_prerelease_tags: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    def with_types(self, extra: Iterable[str]) -> Conventions:
        merged = tuple(dict.fromkeys([*self.types, *extra]))
        return replace(self, types=merged)


def load_conventions(root: Path = Path(".")) -> Conventions:
    """Defaults, overridden by ``[tool.coreforge.conventions]`` in ``root/pyproject.toml``."""

    conventions = Conventions()
    pyproject = Path(root) / "pyproject.toml"
    if not pyproject.is_file():
        return conventions
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    table = data.get("tool", {}).get("coreforge", {}).get("conventions", {})
    if not isinstance(table, dict):
        raise ValueError("[tool.coreforge.conventions] must be a table")
    if "types" in table:
        conventions = replace(conventions, types=tuple(table["types"]))
    conventions = conventions.with_types(table.get("extra-types", ()))
    for key, attr in (
        ("branch-max", "branch_max"),
        ("header-max", "header_max"),
        ("tag-prefix", "tag_prefix"),
        ("allow-prerelease-tags", "allow_prerelease_tags"),
    ):
        if key in table:
            conventions = replace(conventions, **{attr: table[key]})
    if "exempt-branches" in table:
        conventions = replace(conventions, exempt_branches=tuple(table["exempt-branches"]))
    return conventions


def _header_pattern(types: Iterable[str]) -> re.Pattern[str]:
    alternatives = "|".join(re.escape(t) for t in types)
    return re.compile(rf"^(?P<type>{alternatives})(?:\((?P<scope>[^)]*)\))?(?P<bang>!)?: (?P<summary>\S.*)$")


def check_branch(name: str, conventions: Conventions = Conventions(), result: Result | None = None) -> Result:
    result = result or Result(command="conventions", product="coreforge")
    if any(name.startswith(prefix) for prefix in conventions.exempt_branches):
        return result
    if len(name) > conventions.branch_max:
        result.add("branch-too-long", f"'{name}' is {len(name)} characters; the limit is {conventions.branch_max}")
    kind, sep, topic = name.partition("/")
    if not sep or kind not in conventions.types or not _TOPIC.fullmatch(topic):
        hint = ""
        if any(name.startswith(prefix) for prefix in TOOL_PREFIXES):
            hint = " Tool prefixes are not types: rename the branch to the kind of change, such as fix/<topic>."
        result.add(
            "branch-name",
            f"'{name}' is not <type>/<topic> in lower case (types: {', '.join(conventions.types)}).{hint}",
        )
    return result


def check_header(
    header: str,
    conventions: Conventions = Conventions(),
    result: Result | None = None,
    *,
    code: str = "title",
    where: str | None = None,
) -> Result:
    """A pull request title or a commit subject: ``type(scope)!: summary``."""

    result = result or Result(command="conventions", product="coreforge")
    match = _header_pattern(conventions.types).fullmatch(header)
    if match is None:
        result.add(
            code,
            f"'{header}' is not a Conventional Commit such as 'fix(portal): keep the search box visible' "
            f"(types: {', '.join(conventions.types)})",
            file=where,
        )
        return result
    scope = match.group("scope")
    if scope is not None and not _SCOPE.fullmatch(scope):
        result.add(
            f"{code}-scope", f"scope '{scope}' must be lower case letters, digits, '.', '_', '/' or '-'", file=where
        )
    if len(header) > conventions.header_max:
        result.add(f"{code}-too-long", f"{len(header)} characters; the limit is {conventions.header_max}", file=where)
    if match.group("summary").rstrip().endswith("."):
        result.add(f"{code}-period", "the summary should not end with a period", Severity.WARNING, file=where)
    return result


def commit_subject(message: str) -> str | None:
    """The first line that is not a comment, or ``None`` for a message git would abort."""

    for line in message.splitlines():
        if line.startswith("#"):
            continue
        if line.strip():
            return line.rstrip()
    return None


def check_commit_message(
    message: str, conventions: Conventions = Conventions(), result: Result | None = None, where: str | None = None
) -> Result:
    result = result or Result(command="conventions", product="coreforge")
    subject = commit_subject(message)
    if subject is None or subject.startswith(_IGNORED_SUBJECTS):
        return result
    check_header(subject, conventions, result, code="commit", where=where)
    lines = [line for line in message.splitlines() if not line.startswith("#")]
    if len(lines) > 1 and lines[1].strip():
        result.add("commit-body", "leave a blank line between the subject and the body", Severity.WARNING, file=where)
    return result


def check_tag(tag: str, conventions: Conventions = Conventions(), result: Result | None = None) -> Result:
    result = result or Result(command="conventions", product="coreforge")
    version = tag.removeprefix(conventions.tag_prefix) if tag.startswith(conventions.tag_prefix) else None
    if version is None or not is_semver(version, allow_prerelease=conventions.allow_prerelease_tags):
        result.add("tag", f"'{tag}' is not {conventions.tag_prefix}X.Y.Z")
    return result
