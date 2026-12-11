"""The technical stack every repository of the project shares, and the check that keeps it so.

The registry ``sdlc/repos.json`` (:mod:`coreforge.repos`) carries a ``stack`` section: the lowest
Python the packages support, the Python CI runs, the Quarto version, the runner image and the
lowest version of each GitHub Action. A repository entry may override any of these with its own
``stack``. :func:`check_stack` reads a checkout (``pyproject.toml`` and every
``.github/workflows/*.yml``, including nested ones such as a template's) and reports where it
differs; its result's ``data["found"]`` lists what the repository uses, so a site can show one
table of versions for every product.

The workflow reading is line-based on purpose: values written as expressions
(``${{ matrix.python }}``) are left alone, only literals are checked.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .result import Problem, Result, Severity

_USES = re.compile(r"uses:\s*([A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+?)@([0-9a-f]{40})(?:\s*#\s*(v?\d+(?:\.\d+)*))?")
_PYTHON = re.compile(r"""^\s*-?\s*python-version:\s*["']?([0-9][0-9.]*)["']?\s*(?:#.*)?$""")
_RUNS_ON = re.compile(r"""^\s*runs-on:\s*["']?([A-Za-z0-9._-]+)["']?\s*(?:#.*)?$""")
_QUARTO_LITERAL = re.compile(r"""^\s*(?:quarto-version|QUARTO_VERSION):\s*["']?([0-9][0-9.]*)["']?\s*(?:#.*)?$""")
_VERSION_KEY = re.compile(r"""^(\s*)version:\s*["']?([^"'\s#]+)["']?""")
_SKIP_DIRS = {".git", "node_modules", ".venv", "build", "dist", "_site"}
QUARTO_SETUP = "quarto-dev/quarto-actions/setup"


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.lstrip("v").split(".") if part.isdigit())


def expected_stack(registry: Mapping[str, Any], repo: str | None) -> dict[str, Any]:
    """The registry's ``stack``, with the repository's own ``stack`` laid over it."""

    stack: dict[str, Any] = {
        key: (dict(value) if isinstance(value, dict) else value) for key, value in registry.get("stack", {}).items()
    }
    for entry in registry.get("repos", []):
        if entry.get("name") == repo:
            for key, value in entry.get("stack", {}).items():
                if isinstance(value, dict) and isinstance(stack.get(key), dict):
                    stack[key] = {**stack[key], **value}
                else:
                    stack[key] = value
    return stack


def workflow_files(root: Path) -> list[Path]:
    files = []
    for path in sorted(root.rglob("*.y*ml")):
        relative = path.relative_to(root)
        if any(part in _SKIP_DIRS for part in relative.parts):
            continue
        if relative.parent.name == "workflows" and relative.parent.parent.name == ".github":
            files.append(path)
    return files


def _requires_python(root: Path) -> str | None:
    path = root / "pyproject.toml"
    if not path.is_file():
        return None
    project = tomllib.loads(path.read_text(encoding="utf-8")).get("project", {})
    value = project.get("requires-python")
    return str(value) if value else None


def check_stack(root: Path, registry: Mapping[str, Any], *, repo: str | None = None) -> Result:
    """Compare a checkout with the registry's stack; ``data["found"]`` holds what it uses."""

    stack = expected_stack(registry, repo)
    python = stack.get("python", {})
    minimum, ci = python.get("minimum"), python.get("ci")
    quarto, runner = stack.get("quarto"), stack.get("runner")
    action_minimums: dict[str, str] = stack.get("actions", {})
    result = Result(command="stack-check", product="coreforge")

    def problem(code: str, message: str, file: str | None = None, line: int | None = None) -> None:
        result.problems.append(Problem(code, message, Severity.ERROR, file, line))

    requires = _requires_python(root)
    if requires is not None and minimum and requires.replace(" ", "") != f">={minimum}":
        problem(
            "stack-requires-python", f"requires-python is {requires!r}; the stack says '>={minimum}'", "pyproject.toml"
        )

    found_python: set[str] = set()
    found_runners: set[str] = set()
    found_quarto: set[str] = set()
    found_actions: dict[str, set[str]] = {}
    commits: dict[str, set[str]] = {}
    allowed_python = {value for value in (minimum, ci) if value}

    for path in workflow_files(root):
        name = path.relative_to(root).as_posix()
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, text in enumerate(lines, start=1):
            if match := _PYTHON.match(text):
                found_python.add(match.group(1))
                if allowed_python and match.group(1) not in allowed_python:
                    problem(
                        "stack-python",
                        f"python-version {match.group(1)}; the stack says {ci} (or {minimum} "
                        "for the minimum-version job)",
                        name,
                        number,
                    )
            if match := _RUNS_ON.match(text):
                found_runners.add(match.group(1))
                if runner and match.group(1) != runner:
                    problem("stack-runner", f"runs-on {match.group(1)}; the stack says {runner}", name, number)
            if match := _QUARTO_LITERAL.match(text):
                found_quarto.add(match.group(1))
                if quarto and match.group(1) != quarto:
                    problem("stack-quarto", f"Quarto {match.group(1)}; the stack says {quarto}", name, number)
            if not (match := _USES.search(text)):
                continue
            action, commit, version = match.group(1), match.group(2), match.group(3)
            commits.setdefault(action, set()).add(commit)
            found_actions.setdefault(action, set()).add(version or commit[:12])
            if version is None:
                problem("stack-action-unversioned", f"{action}@{commit[:12]} has no '# vX.Y.Z' comment", name, number)
            elif action in action_minimums and version_key(version) < version_key(action_minimums[action]):
                problem(
                    "stack-action-old",
                    f"{action} {version}; the stack needs {action_minimums[action]} or later",
                    name,
                    number,
                )
            if action == QUARTO_SETUP:
                column = text.index("uses:")
                pinned = None
                for following in lines[number : number + 6]:
                    indent = len(following) - len(following.lstrip())
                    if following.strip() and (
                        indent < column - 2 or (following.lstrip().startswith("- ") and indent <= column)
                    ):
                        break
                    if key := _VERSION_KEY.match(following):
                        pinned = key.group(2)
                if pinned is None:
                    problem(
                        "stack-quarto-unpinned",
                        f"quarto-actions/setup without 'version:' installs the latest Quarto; the stack says {quarto}",
                        name,
                        number,
                    )
                elif not pinned.startswith("${{"):
                    found_quarto.add(pinned)
                    if quarto and pinned != quarto:
                        problem("stack-quarto", f"Quarto {pinned}; the stack says {quarto}", name, number)

    for action, shas in sorted(commits.items()):
        if len(shas) > 1:
            problem("stack-action-mixed", f"{action} is pinned to {len(shas)} different commits; use one")

    result.data["repo"] = repo
    result.data["expected"] = stack
    result.data["found"] = {
        "requires_python": requires,
        "python": sorted(found_python, key=version_key),
        "quarto": sorted(found_quarto, key=version_key),
        "runners": sorted(found_runners),
        "actions": {action: sorted(versions) for action, versions in sorted(found_actions.items())},
    }
    return result
