"""The technical stack every repository of the project shares, and the checks that keep it so.

The registry ``sdlc/repos.json`` (:mod:`coreforge.repos`) carries a ``stack`` section:

- ``python``: the lowest Python the packages support (``minimum``) and the one CI runs (``ci``);
- ``quarto``, ``uv`` and ``runner``: the one version of each that every workflow uses;
- ``actions``: each GitHub Action as ``{"version": "vX.Y.Z", "sha": "<commit>"}``;
- ``forges``: each forge release the others depend on, in the same shape;
- ``tools``: each quality or build tool the workflows and packages install (ruff, mypy, pytest,
  pip-audit, actionlint, zizmor, gitleaks, typos, editorconfig-checker, markdownlint-cli2,
  lychee, Playwright, ...) as a plain ``"X.Y.Z"``.

Each repository entry says what it uses (``uses``: ``python``, ``quarto``, ``uv`` and the forges
it pins) and may override a value with its own ``stack``.

:func:`check_stack` reads a checkout (``pyproject.toml``, ``requirements*.txt``,
``docforge.lock``, ``uv.lock`` and every ``.github/workflows/*.yml``, nested ones included) and
reports where it differs. A tool counts where its version is a literal: a ``<TOOL>_VERSION:``
variable in a workflow (``PIP_AUDIT_VERSION`` is ``pip-audit``), an exact ``tool==X.Y.Z`` or
``tool@X.Y.Z`` in a workflow, ``pyproject.toml`` or ``requirements*.txt``, or a package of
``uv.lock``; a range (``ruff>=0.6``) pins nothing and is left alone. It runs in two modes:

- **no regression** (default, the hygiene job of every pull request): Python, Quarto, uv and the
  runner are exact; an action or forge is never older than the registry, has one commit per
  repository, and has the registry's commit when it has the registry's version; a tool is never
  older than the registry and has one version per repository;
- **exact** (``exact=True``, the daily audit against CoreForge's ``main``): every action, forge
  and tool is exactly the registry's.

The same reading feeds :func:`render_stack_docs`, the block of versions each repository's
``CONTRIBUTING.md`` carries between ``<!-- coreforge:stack:begin -->`` and
``<!-- coreforge:stack:end -->``; :func:`check_stack` fails when that block is stale, so the
documented versions are the versions in use.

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
_GIT_PIN = re.compile(
    r"github\.com/(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+?)(?:\.git)?@(?P<sha>[0-9a-f]{40})"
)
_COMMENT_VERSION = re.compile(r"#.*?\b(v\d+(?:\.\d+)+)\b")
_PREVIOUS_VERSION = re.compile(r"\b(v\d+(?:\.\d+)+)\b")
_LOCK_REF = re.compile(r"^\s*ref\s*=\s*([0-9a-f]{40})\s*$")
_LOCK_SOURCE = re.compile(r"github\.com/[A-Za-z0-9_.-]+/([A-Za-z0-9_.-]+?)(?:\.git)?\s*$")
_LOCK_TAG = re.compile(r"\btag\s+(v\d+(?:\.\d+)+)\b")
_TOOL_ENV = re.compile(r"""^\s*([A-Z][A-Z0-9_]*?)_VERSION:\s*["']?([^"'\s#]+)["']?""")
_NUMERIC = re.compile(r"\d+(?:\.\d+)*")
_SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "build", "dist", "_site", "_book", ".quarto"}
QUARTO_SETUP = "quarto-dev/quarto-actions/setup"
UV_SETUP = "astral-sh/setup-uv"
COMPONENTS = ("python", "quarto", "uv")
DOCS_FILE = "CONTRIBUTING.md"
DOCS_BEGIN = "<!-- coreforge:stack:begin -->"
DOCS_END = "<!-- coreforge:stack:end -->"


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.lstrip("v").split(".") if part.isdigit())


def _pin(value: Any) -> dict[str, str | None]:
    """An action or forge entry: ``{"version", "sha"}``; a bare string is a version only."""

    if isinstance(value, Mapping):
        return {"version": value.get("version"), "sha": value.get("sha")}
    return {"version": str(value), "sha": None}


def _entry(registry: Mapping[str, Any], repo: str | None) -> Mapping[str, Any]:
    for entry in registry.get("repos", []):
        if entry.get("name") == repo:
            return dict(entry)
    return {}


def expected_stack(registry: Mapping[str, Any], repo: str | None) -> dict[str, Any]:
    """The registry's ``stack``, with the repository's own ``stack`` laid over it."""

    stack: dict[str, Any] = {
        key: (dict(value) if isinstance(value, dict) else value) for key, value in registry.get("stack", {}).items()
    }
    for key, value in _entry(registry, repo).get("stack", {}).items():
        if isinstance(value, dict) and isinstance(stack.get(key), dict):
            stack[key] = {**stack[key], **value}
        else:
            stack[key] = value
    return stack


def declared_uses(registry: Mapping[str, Any], repo: str | None) -> list[str] | None:
    """What the repository's entry says it uses, or None when the entry has no ``uses``."""

    uses = _entry(registry, repo).get("uses")
    return list(uses) if isinstance(uses, list) else None


def _walk(root: Path) -> list[Path]:
    paths = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if any(part in _SKIP_DIRS for part in relative.parts[:-1]) or not path.is_file():
            continue
        paths.append(path)
    return paths


def workflow_files(root: Path) -> list[Path]:
    return [
        path
        for path in _walk(root)
        if path.suffix in {".yml", ".yaml"} and path.parent.name == "workflows" and path.parent.parent.name == ".github"
    ]


def pin_files(root: Path) -> list[Path]:
    """Files that pin a forge: ``pyproject.toml``, ``requirements*.txt`` and ``docforge.lock``."""

    return [
        path
        for path in _walk(root)
        if path.name in {"pyproject.toml", "docforge.lock"}
        or (path.name.startswith("requirements") and path.suffix == ".txt")
    ]


def _requires_python(root: Path) -> str | None:
    path = root / "pyproject.toml"
    if not path.is_file():
        return None
    project = tomllib.loads(path.read_text(encoding="utf-8")).get("project", {})
    value = project.get("requires-python")
    return str(value) if value else None


def _forge_pins(root: Path, owner: str | None, forges: set[str], self_name: str | None) -> list[tuple[Any, ...]]:
    """``(forge, sha, version, file, line)`` for every pin of a forge outside workflows."""

    pins = []
    for path in pin_files(root):
        name = path.relative_to(root).as_posix()
        lines = path.read_text(encoding="utf-8").splitlines()
        if path.name == "docforge.lock":
            text = "\n".join(lines)
            source = next((m.group(1) for line in lines if (m := _LOCK_SOURCE.search(line))), None)
            for number, line in enumerate(lines, start=1):
                if (match := _LOCK_REF.match(line)) and source in forges and source != self_name:
                    tag = _LOCK_TAG.search(text)
                    pins.append((source, match.group(1), tag.group(1) if tag else None, name, number))
            continue
        for number, line in enumerate(lines, start=1):
            for match in _GIT_PIN.finditer(line):
                forge = match.group("repo")
                if forge not in forges or forge == self_name or (owner and match.group("owner") != owner):
                    continue
                comment = _COMMENT_VERSION.search(line[match.end() :])
                if comment is None and number > 1:
                    # A comment line right above the pin may name it: "# HandbookForge v0.28.0 (9ec5857)."
                    above = lines[number - 2].strip()
                    if above.startswith("#") and match.group("sha")[:7] in above:
                        comment = _PREVIOUS_VERSION.search(above)
                pins.append((forge, match.group("sha"), comment.group(1) if comment else None, name, number))
    return pins


def tool_version(value: str) -> str | None:
    """The numeric part of a tool version: ``v8.30.1`` and ``lychee-v0.24.2`` read as ``8.30.1``, ``0.24.2``."""

    match = _NUMERIC.search(value)
    return match.group(0) if match else None


def _tool_literal(tools: set[str]) -> re.Pattern[str] | None:
    """``tool==X.Y.Z`` (an extra allowed: ``tool[x]==``) or ``tool@X.Y.Z`` for a registered tool."""

    if not tools:
        return None
    names = "|".join(re.escape(tool) for tool in sorted(tools, key=len, reverse=True))
    return re.compile(rf"(?<![\w.@/-])({names})(?:\[[^\]]*\])?(?:==|@)v?(\d+(?:\.\d+)*)(?![\w.-]*[*])", re.IGNORECASE)


def _tool_pins(root: Path, tools: set[str]) -> list[tuple[str, str, str, int]]:
    """``(tool, version, file, line)`` for every literal pin of a registered tool."""

    literal = _tool_literal(tools)
    if literal is None:
        return []
    pins: list[tuple[str, str, str, int]] = []
    lowered = {tool.lower(): tool for tool in tools}
    for path in [*workflow_files(root), *pin_files(root)]:
        name = path.relative_to(root).as_posix()
        workflow = path.suffix in {".yml", ".yaml"}
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if line.lstrip().startswith("#"):
                continue
            if workflow and (env := _TOOL_ENV.match(line)):
                tool = lowered.get(env.group(1).lower().replace("_", "-"))
                version = tool_version(env.group(2)) if not env.group(2).startswith("$") else None
                if tool and version:
                    pins.append((tool, version, name, number))
                    continue
            if path.name == "docforge.lock":
                continue
            for match in literal.finditer(line):
                pins.append((lowered[match.group(1).lower()], match.group(2), name, number))
    for path in _walk(root):
        if path.name != "uv.lock":
            continue
        name = path.relative_to(root).as_posix()
        lines = path.read_text(encoding="utf-8").splitlines()
        for package in tomllib.loads("\n".join(lines)).get("package", []):
            tool = lowered.get(str(package.get("name", "")).lower())
            if tool and package.get("version"):
                marker = f'name = "{package["name"]}"'
                at = next((index for index, text in enumerate(lines, start=1) if text.strip() == marker), 1)
                pins.append((tool, str(package["version"]), name, at))
    return pins


def _scan(root: Path, registry: Mapping[str, Any], repo: str | None) -> dict[str, Any]:
    """What the checkout uses, with the line of each finding."""

    stack = registry.get("stack", {})
    owner = registry.get("owner")
    forges = set(stack.get("forges", {}))
    scan: dict[str, Any] = {
        "requires_python": _requires_python(root),
        "python": [],
        "runners": [],
        "quarto": [],
        "quarto_unpinned": [],
        "uv": [],
        "uv_unpinned": [],
        "actions": [],
        "forges": [],
        "tools": _tool_pins(root, set(stack.get("tools", {}))),
    }
    for path in workflow_files(root):
        name = path.relative_to(root).as_posix()
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, text in enumerate(lines, start=1):
            if match := _PYTHON.match(text):
                scan["python"].append((match.group(1), name, number))
            if match := _RUNS_ON.match(text):
                scan["runners"].append((match.group(1), name, number))
            if match := _QUARTO_LITERAL.match(text):
                scan["quarto"].append((match.group(1), name, number))
            if not (match := _USES.search(text)):
                continue
            action, commit, version = match.group(1), match.group(2), match.group(3)
            parts = action.split("/")
            if owner and parts[0] == owner and parts[1] in forges:
                if parts[1] != repo:
                    scan["forges"].append((parts[1], commit, version, name, number))
                continue
            scan["actions"].append((action, commit, version, name, number))
            if action in (QUARTO_SETUP, UV_SETUP):
                pinned = _with_version(lines, number, text.index("uses:"))
                key = "quarto" if action == QUARTO_SETUP else "uv"
                if pinned is None:
                    scan[f"{key}_unpinned"].append((name, number))
                elif not pinned.startswith("${{"):
                    scan[key].append((pinned, name, number))
    scan["forges"].extend(_forge_pins(root, owner, forges, repo))
    return scan


def _with_version(lines: list[str], number: int, column: int) -> str | None:
    """The ``version:`` input of the step whose ``uses:`` is on line ``number``."""

    pinned = None
    for following in lines[number : number + 6]:
        indent = len(following) - len(following.lstrip())
        if following.strip() and (indent < column - 2 or (following.lstrip().startswith("- ") and indent <= column)):
            break
        if key := _VERSION_KEY.match(following):
            pinned = key.group(2)
    return pinned


def _found(scan: Mapping[str, Any]) -> dict[str, Any]:
    def versions(items: list[tuple[Any, ...]]) -> list[str]:
        return sorted({item[0] for item in items}, key=version_key)

    actions: dict[str, set[str]] = {}
    for action, commit, version, *_ in scan["actions"]:
        actions.setdefault(action, set()).add(version or commit[:12])
    forges: dict[str, set[str]] = {}
    for forge, commit, version, *_ in scan["forges"]:
        forges.setdefault(forge, set()).add(version or commit[:12])
    tools: dict[str, set[str]] = {}
    for tool, version, *_ in scan.get("tools", []):
        tools.setdefault(tool, set()).add(version)
    return {
        "requires_python": scan["requires_python"],
        "python": versions(scan["python"]),
        "quarto": versions(scan["quarto"]),
        "uv": versions(scan["uv"]),
        "runners": sorted({item[0] for item in scan["runners"]}),
        "actions": {action: sorted(found, key=version_key) for action, found in sorted(actions.items())},
        "forges": {forge: sorted(found, key=version_key) for forge, found in sorted(forges.items())},
        "tools": {tool: sorted(found, key=version_key) for tool, found in sorted(tools.items())},
    }


def _uses(scan: Mapping[str, Any]) -> list[str]:
    used = set()
    if scan["requires_python"] or scan["python"] or any(a[0] == "actions/setup-python" for a in scan["actions"]):
        used.add("python")
    if scan["quarto"] or scan["quarto_unpinned"]:
        used.add("quarto")
    if scan["uv"] or scan["uv_unpinned"]:
        used.add("uv")
    used.update(forge[0] for forge in scan["forges"])
    return sorted(used, key=lambda item: (item not in COMPONENTS, item))


def check_stack(
    root: Path,
    registry: Mapping[str, Any],
    *,
    repo: str | None = None,
    exact: bool = False,
    docs: bool | None = None,
) -> Result:
    """Compare a checkout with the registry's stack; ``data["found"]`` holds what it uses.

    ``docs`` checks the generated block of ``CONTRIBUTING.md``; by default it is checked when the
    repository's entry has ``uses``.
    """

    stack = expected_stack(registry, repo)
    python = stack.get("python", {})
    minimum, ci = python.get("minimum"), python.get("ci")
    quarto, uv, runner = stack.get("quarto"), stack.get("uv"), stack.get("runner")
    scan = _scan(root, registry, repo)
    result = Result(command="stack-check", product="coreforge")

    def problem(code: str, message: str, file: str | None = None, line: int | None = None) -> None:
        result.problems.append(Problem(code, message, Severity.ERROR, file, line))

    requires = scan["requires_python"]
    if requires is not None and minimum and requires.replace(" ", "") != f">={minimum}":
        problem(
            "stack-requires-python", f"requires-python is {requires!r}; the stack says '>={minimum}'", "pyproject.toml"
        )
    allowed_python = {value for value in (minimum, ci) if value}
    for version, name, number in scan["python"]:
        if allowed_python and version not in allowed_python:
            problem(
                "stack-python",
                f"python-version {version}; the stack says {ci} (or {minimum} for the minimum-version job)",
                name,
                number,
            )
    for version, name, number in scan["runners"]:
        if runner and version != runner:
            problem("stack-runner", f"runs-on {version}; the stack says {runner}", name, number)
    for tool, expected in (("quarto", quarto), ("uv", uv)):
        label = "Quarto" if tool == "quarto" else "uv"
        for version, name, number in scan[tool]:
            if expected and version != expected:
                problem(f"stack-{tool}", f"{label} {version}; the stack says {expected}", name, number)
        for name, number in scan[f"{tool}_unpinned"]:
            if expected:
                setup = "quarto-actions/setup" if tool == "quarto" else "setup-uv"
                problem(
                    f"stack-{tool}-unpinned",
                    f"{setup} without 'version:' installs the latest {label}; the stack says {expected}",
                    name,
                    number,
                )

    for kind, items, registered in (
        ("action", scan["actions"], stack.get("actions", {})),
        ("forge", scan["forges"], stack.get("forges", {})),
    ):
        commits: dict[str, set[str]] = {}
        for name_, commit, version, file, number in items:
            commits.setdefault(name_, set()).add(commit)
            if version is None:
                problem(f"stack-{kind}-unversioned", f"{name_}@{commit[:12]} has no '# vX.Y.Z' comment", file, number)
                continue
            if name_ not in registered:
                continue
            want = _pin(registered[name_])
            if not want["version"]:
                continue
            have, need = version_key(version), version_key(want["version"])
            if exact and have != need:
                problem(f"stack-{kind}-drift", f"{name_} {version}; the stack says {want['version']}", file, number)
            elif have < need:
                problem(
                    f"stack-{kind}-old", f"{name_} {version}; the stack needs {want['version']} or later", file, number
                )
            elif have == need and want["sha"] and commit != want["sha"]:
                problem(
                    f"stack-{kind}-sha",
                    f"{name_} {version} at {commit[:12]}; the stack pins it at {want['sha'][:12]}",
                    file,
                    number,
                )
        for name_, shas in sorted(commits.items()):
            if len(shas) > 1:
                problem(f"stack-{kind}-mixed", f"{name_} is pinned to {len(shas)} different commits; use one")

    tool_versions: dict[str, set[str]] = {}
    for tool, version, file, number in scan["tools"]:
        tool_versions.setdefault(tool, set()).add(version)
        registered = tool_version(str(stack.get("tools", {}).get(tool, "")))
        if not registered:
            continue
        if exact and version_key(version) != version_key(registered):
            problem("stack-tool-drift", f"{tool} {version}; the stack says {registered}", file, number)
        elif version_key(version) < version_key(registered):
            problem("stack-tool-old", f"{tool} {version}; the stack needs {registered} or later", file, number)
    for tool, versions in sorted(tool_versions.items()):
        if len(versions) > 1:
            listed = ", ".join(sorted(versions, key=version_key))
            problem("stack-tool-mixed", f"{tool} is pinned to {len(versions)} different versions ({listed}); use one")

    used = _uses(scan)
    declared = declared_uses(registry, repo)
    if declared is not None:
        for item in used:
            if item not in declared:
                problem("stack-undeclared", f"the repository uses {item} but its registry entry's 'uses' omits it")
        for item in declared:
            if item not in used:
                problem("stack-unused", f"the registry entry's 'uses' names {item}, which the repository does not use")

    found = _found(scan)
    if docs if docs is not None else declared is not None:
        path = root / DOCS_FILE
        current = path.read_text(encoding="utf-8") if path.is_file() else ""
        block = render_stack_docs(stack, found, declared if declared is not None else used)
        if DOCS_BEGIN not in current or DOCS_END not in current:
            problem(
                "stack-docs-missing",
                f"{DOCS_FILE} has no generated stack block; run 'coreforge stack-docs --write'",
                DOCS_FILE,
            )
        elif _current_block(current) != block:
            problem(
                "stack-docs-stale",
                f"the stack block of {DOCS_FILE} differs from the versions in use; run 'coreforge stack-docs --write'",
                DOCS_FILE,
            )

    result.data["repo"] = repo
    result.data["exact"] = exact
    result.data["expected"] = stack
    result.data["uses"] = used
    result.data["found"] = found
    return result


def _label(name: str) -> str:
    return {
        "coreforge": "CoreForge",
        "designforge": "DesignForge",
        "diagramforge": "DiagramForge",
        "docforge": "DocForge",
        "handbookforge": "HandbookForge",
        "mediaforge": "MediaForge",
    }.get(name, name)


def render_stack_docs(stack: Mapping[str, Any], found: Mapping[str, Any], uses: list[str]) -> str:
    """The generated block of versions: what the repository uses, as the registry pins it.

    GitHub Actions are left out: there are many, Dependabot moves them, and the registry and the
    audit list them.
    """

    python = stack.get("python", {})
    rows: list[tuple[str, str]] = []
    if "python" in uses:
        rows.append(("Python supported", f"{python.get('minimum')} or later"))
        rows.append(("Python in CI", str(python.get("ci"))))
    for tool, label in (("quarto", "Quarto"), ("uv", "uv")):
        if tool in uses:
            rows.append((label, ", ".join(found.get(tool) or []) or str(stack.get(tool))))
    if found.get("runners"):
        rows.append(("Runner", ", ".join(found["runners"])))
    for forge, versions in found.get("forges", {}).items():
        rows.append((_label(forge), ", ".join(versions)))
    table = "\n".join(f"| {name} | {value} |" for name, value in rows)
    return (
        f"{DOCS_BEGIN}\n"
        "<!-- Generated by `coreforge stack-docs --write` from CoreForge's registry; do not edit. -->\n\n"
        "| Component | Version |\n"
        "| --- | --- |\n"
        f"{table}\n"
        f"{DOCS_END}"
    )


def _current_block(text: str) -> str:
    start = text.index(DOCS_BEGIN)
    end = text.index(DOCS_END, start) + len(DOCS_END)
    return text[start:end]


def write_stack_docs(root: Path, registry: Mapping[str, Any], *, repo: str | None = None) -> bool:
    """Write or refresh the block in ``CONTRIBUTING.md``; True when the file changed.

    A file without the block gets it appended under a "Technical stack" heading.
    """

    stack = expected_stack(registry, repo)
    scan = _scan(root, registry, repo)
    declared = declared_uses(registry, repo)
    block = render_stack_docs(stack, _found(scan), declared if declared is not None else _uses(scan))
    path = root / DOCS_FILE
    current = path.read_text(encoding="utf-8") if path.is_file() else ""
    if DOCS_BEGIN in current and DOCS_END in current:
        updated = current.replace(_current_block(current), block)
    else:
        intro = (
            "## Technical stack\n\n"
            "The versions below are the ones this repository uses. CoreForge's registry\n"
            "(`sdlc/repos.json`) sets them for every product, and the hygiene check fails when they\n"
            "or this table drift.\n\n"
        )
        updated = (current.rstrip() + "\n\n" if current.strip() else "") + intro + block + "\n"
    if updated == current:
        return False
    path.write_text(updated, encoding="utf-8")
    return True


def repin_stack(root: Path, registry: Mapping[str, Any], *, repo: str | None = None) -> list[dict[str, Any]]:
    """Rewrite every action and forge pin that differs from the registry's stack (CF-DEC-016).

    A pin is ``owner/name@<sha> # vX.Y.Z`` in a workflow or ``github.com/owner/name@<sha>`` in
    ``pyproject.toml`` or ``requirements*.txt``, its version in a comment on the same line or on a
    comment line right above. The commit and the version both move to the registry's; pins the
    registry has no commit for and pins newer than the registry's are left alone. A
    ``docforge.lock`` gets what ``docforge lock pin --tag`` writes: its ``ref``, its ``version``
    and the tag comment; a book's ``book.yaml`` ``toolkit:`` follows its HandbookForge pin. Returns one ``{name, file, line, old, new}`` per rewritten pin.
    """

    stack = expected_stack(registry, repo)
    scan = _scan(root, registry, repo)
    changes: list[dict[str, Any]] = []
    edits: dict[str, list[str]] = {}
    for kind, items in (("actions", scan["actions"]), ("forges", scan["forges"])):
        for name, commit, version, file, number in items:
            want = _pin(stack.get(kind, {}).get(name, {}))
            if not want["sha"] or not want["version"]:
                continue
            if commit == want["sha"] and version == want["version"]:
                continue
            if version and version_key(version) > version_key(want["version"]):
                continue  # never move back: the registry is behind this pin (stack-registry-behind)
            lines = edits.setdefault(file, (root / file).read_text(encoding="utf-8").split("\n"))
            index = number - 1
            if Path(file).name == "docforge.lock":
                bare = want["version"].lstrip("v")
                for at, text in enumerate(lines):
                    text = text.replace(commit, want["sha"])
                    if version:
                        text = re.sub(rf"(?<![\w.]){re.escape(version)}(?![\w.])", want["version"], text)
                    lines[at] = re.sub(r"^version\s*=\s*\S+", f"version = {bare}", text)
                changes.append(
                    {"name": name, "file": file, "line": number, "old": version or commit[:12], "new": want["version"]}
                )
                continue
            lines[index] = lines[index].replace(commit, want["sha"])
            named = rf"(?<![\w.]){re.escape(version or '')}(?![\w.])"
            if version and version != want["version"]:
                if re.search(named, lines[index]):
                    lines[index] = re.sub(named, want["version"], lines[index], count=1)
                elif index > 0 and lines[index - 1].lstrip().startswith("#"):
                    above = re.sub(named, want["version"], lines[index - 1], count=1)
                    lines[index - 1] = above.replace(commit[:7], want["sha"][:7])
            changes.append(
                {"name": name, "file": file, "line": number, "old": version or commit[:12], "new": want["version"]}
            )
    for file, lines in edits.items():
        _grant_attestations(lines)
        (root / file).write_text("\n".join(lines), encoding="utf-8")
    _repin_book_toolkit(root, changes)
    return changes


_CASES_RELEASE = "/reusable-cases-release.yml@"
_ATTESTATIONS = "attestations: write # store the origin seal of every download"


def _grant_attestations(lines: list[str]) -> None:
    """A case site's release job that calls DocForge's ``reusable-cases-release.yml`` must grant
    ``attestations: write``: from DocForge 0.17.0 the reusable workflow seals every download
    (``DOC-DEC-004``), and a caller that withholds the permission fails before the job starts. The
    line goes after the job's ``id-token: write``, as ``docforge lock pin`` writes it."""

    if not any(_CASES_RELEASE in line for line in lines):
        return
    if any(line.strip().startswith("attestations:") for line in lines):
        return
    for index, line in enumerate(lines):
        if _CASES_RELEASE not in line:
            continue
        for at in range(index - 1, -1, -1):
            if lines[at].strip().startswith("id-token:"):
                indent = lines[at][: len(lines[at]) - len(lines[at].lstrip())]
                lines.insert(at + 1, indent + _ATTESTATIONS)
                return
            if lines[at].strip().startswith(("uses:", "steps:")) or not lines[at].startswith(" "):
                return


_BOOK_TOOLKIT = re.compile(r"""^(toolkit:\s*["']?)v?(\d+(?:\.\d+)+)(["']?\s*(?:#.*)?)$""", re.M)


def _repin_book_toolkit(root: Path, changes: list[dict[str, Any]]) -> None:
    """A book's ``book.yaml`` names the HandbookForge it pins (``toolkit:``); a release build
    refuses a toolkit that differs from the installed one, so it moves with the pin."""

    moved = [change for change in changes if change["name"] == "handbookforge"]
    path = root / "book.yaml"
    if not moved or not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    new = str(moved[0]["new"]).lstrip("v")
    updated = _BOOK_TOOLKIT.sub(lambda m: m.group(1) + new + m.group(3), text, count=1)
    if updated != text:
        path.write_text(updated, encoding="utf-8")


def latest_release(url: str) -> str | None:
    """The highest ``vX.Y.Z`` tag of a git remote (``git ls-remote``), or None."""

    import subprocess

    out = subprocess.run(
        ["git", "ls-remote", "--tags", "--refs", url], check=True, capture_output=True, text=True
    ).stdout
    tags = [line.rsplit("/", 1)[-1] for line in out.splitlines()]
    tags = [tag for tag in tags if re.fullmatch(r"v\d+\.\d+\.\d+", tag)]
    return max(tags, key=version_key) if tags else None


def audit_stack(
    registry: Mapping[str, Any],
    checkouts: Mapping[str, Path],
    *,
    latest: Mapping[str, str | None] | None = None,
) -> Result:
    """Check every checkout exactly against the registry; ``data["repos"]`` holds each one's found stack.

    ``latest`` maps a forge to its newest released tag: a registry behind it is reported too, so
    a release that nobody aligned to does not go unnoticed.
    """

    result = Result(command="stack-audit", product="coreforge")
    rows: dict[str, Any] = {}
    for name, root in checkouts.items():
        checked = check_stack(root, registry, repo=name, exact=True)
        for item in checked.problems:
            file = f"{name}/{item.file}" if item.file else name
            result.problems.append(Problem(item.code, f"{name}: {item.message}", item.severity, file, item.line))
        rows[name] = {"ok": checked.ok, "uses": checked.data["uses"], "found": checked.data["found"]}
    for forge, tag in sorted((latest or {}).items()):
        want = _pin(registry.get("stack", {}).get("forges", {}).get(forge, {})).get("version")
        if tag and want and version_key(tag) > version_key(want):
            result.problems.append(
                Problem(
                    "stack-registry-behind",
                    f"{forge} {tag} is released but the registry still pins {want}",
                    Severity.ERROR,
                    "sdlc/repos.json",
                )
            )
    result.data["repos"] = rows
    result.data["expected"] = registry.get("stack", {})
    return result


def audit_markdown(result: Result) -> str:
    """A job-summary table: one row per repository, one column per component."""

    rows = result.data.get("repos", {})
    forges = sorted({forge for row in rows.values() for forge in row["found"]["forges"]})
    header = ["Repository", "OK", "Python", "Quarto", "uv", *(_label(forge) for forge in forges)]
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    for name, row in sorted(rows.items()):
        found = row["found"]
        cells = [
            name,
            "yes" if row["ok"] else "**no**",
            ", ".join(found["python"]) or "-",
            ", ".join(found["quarto"]) or "-",
            ", ".join(found["uv"]) or "-",
            *(", ".join(found["forges"].get(forge, [])) or "-" for forge in forges),
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"
