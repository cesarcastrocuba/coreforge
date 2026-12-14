"""Documentation that CI verifies (PLAT-DEC-008): every version, command or link a document repeats has an owner.

Four checks read a checkout's Markdown and compare it with the file, registry or program that owns
what it states; ``coreforge docs-check`` runs them together, and each has its own command:

- **Generated blocks** (:func:`check_blocks`, ``coreforge docs-blocks``): a document may hold
  ``<!-- coreforge:<name>:begin -->`` ... ``<!-- coreforge:<name>:end -->``; the block is written
  from CoreForge's registry and the repository's pins (``--write``) and the check fails when it
  differs. Blocks: ``versions`` (this product and the forges it pins), ``links`` (site, repository,
  platform, products it depends on, decisions), ``testing`` (layer, coverage floor and the test
  types the repository's kind requires, PLAT-DEC-007) and ``stack`` (the same table as the stack block of
  ``CONTRIBUTING.md``, :mod:`coreforge.stack`).
- **Documentation currency** (:mod:`coreforge.currency`): versions written in prose, from the
  repository's ``doc-currency.toml``. Every repository has one; a missing file is reported.
- **Commands** (:func:`check_commands`, ``coreforge doc-commands``): a line of a ``bash``,
  ``sh``, ``shell``, ``console`` or ``zsh`` code block that runs a platform CLI (``coreforge``,
  ``handbookforge``, ``docforge``...) must name subcommands and long options that the installed
  CLI's ``--help`` lists. A CLI that is not installed is skipped and reported as information.
- **Links between repositories** (:func:`check_links`, ``coreforge doc-links``): a link to
  ``https://github.com/<owner>/<repo>/blob|tree/main/<path>`` must name a path that exists, in this
  checkout for the repository itself and in a clone (``--clone``) for the other registered ones.

Lines or code blocks that must not be checked carry ``coreforge: no-check`` (in a comment on the
line, or in the info string of the fence: ```` ```bash coreforge: no-check ````). History files
(``CHANGELOG.md``, ``docs/decisions.md`` and those listed under ``history`` in
``doc-currency.toml``) are never checked: they record what was true then.

``doc-currency.toml`` may add a ``[docs]`` table::

    [docs]
    exclude = ["docs/specs/*"]          # files the command and link checks skip
    clis = ["coreforge", "handbookforge"]  # CLIs whose commands are checked (default: the forges)

:func:`check_docs_touched` (``coreforge docs-touched``) is the pull request rule: when code
changes and no documentation does, the pull request body must say why (``Docs: not needed
because ...``).
"""

from __future__ import annotations

import fnmatch
import os
import re
import shlex
import shutil
import subprocess
import tomllib
import urllib.parse
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from .currency import doc_currency
from .result import Problem, Result, Severity
from .stack import (
    DOCS_FILE,
    _found,
    _label,
    _scan,
    _uses,
    declared_uses,
    expected_stack,
    render_stack_docs,
)

CURRENCY_FILE = "doc-currency.toml"
HISTORY = ("CHANGELOG.md", "CHANGELOG*.md", "docs/decisions.md", "*/CHANGELOG.md")
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "build", "dist", "_site", "_book", ".quarto", "_freeze"}
NO_CHECK = "coreforge: no-check"
SHELL_LANGS = {"bash", "sh", "shell", "console", "zsh", "shell-session"}
# Markers count only at the start of a line, so a marker quoted in prose or inline code is text.
BLOCK = re.compile(
    r"^<!-- coreforge:(?P<name>[a-z][a-z0-9-]*):begin -->$.*?^<!-- coreforge:(?P=name):end -->$", re.S | re.M
)
FENCE = re.compile(r"^(?P<indent>\s*)(?P<fence>`{3,}|~{3,})\s*(?P<info>[^`]*)$")
PREFIXES = (("uv", "run"), ("uvx",), ("pipx", "run"), ("python", "-m"), ("python3", "-m"), ("sudo",))
WORD = re.compile(r"^[a-z][a-z0-9_-]*$")
GITHUB_LINK = re.compile(
    r"https://github\.com/(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+)/(?P<kind>blob|tree)/main/"
    r"(?P<path>[^\s)\]>\"'#?`]*)"
)
CODE_GLOBS = (
    "src/*",
    "*.py",
    "pyproject.toml",
    "Makefile",
    "scripts/*",
    ".github/workflows/*",
    "templates/*",
    "sdlc/*",
    "*.lock",
    "requirements*.txt",
)
NOT_CODE_GLOBS = ("tests/*", "*/tests/*", "test_*.py", "*.md", "*.qmd", "docs/*", "uv.lock")
DOC_GLOBS = ("*.md", "*.qmd", "docs/*", "*.rst", "*.txt", "llms.txt")
DOCS_REASON = re.compile(
    r"(?im)^\s*(?:[-*]\s*)?(?:\[[ x]\]\s*)?docs?:\s*(?:not needed|not affected|n/?a|no aplica)\b\W*\S.{2,}"
)


def _matches(path: str, patterns: Iterable[str]) -> bool:
    return any(fnmatch.fnmatch(path, pattern) for pattern in patterns)


def markdown_files(root: Path, *, exclude: Iterable[str] = ()) -> list[Path]:
    """Every Markdown file of the checkout, history files and build folders left out."""

    skipped = (*HISTORY, *exclude)
    found = []
    for path in sorted(root.rglob("*.md")):
        relative = path.relative_to(root)
        if any(part in SKIP_DIRS for part in relative.parts[:-1]) or not path.is_file():
            continue
        if _matches(relative.as_posix(), skipped):
            continue
        found.append(path)
    return found


def load_settings(root: Path) -> dict[str, Any]:
    """The ``[docs]`` table and ``history`` list of ``doc-currency.toml`` (empty when absent)."""

    path = root / CURRENCY_FILE
    if not path.is_file():
        return {}
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    settings = dict(data.get("docs", {}))
    settings["history"] = list(data.get("history", []))
    return settings


# --- generated blocks -------------------------------------------------------------------------


def _own_version(root: Path) -> str | None:
    path = root / "pyproject.toml"
    if not path.is_file():
        return None
    try:
        version = tomllib.loads(path.read_text(encoding="utf-8")).get("project", {}).get("version")
    except tomllib.TOMLDecodeError:
        return None
    return str(version) if version else None


def _entry(registry: Mapping[str, Any], repo: str | None) -> Mapping[str, Any]:
    for entry in registry.get("repos", []):
        if entry.get("name") == repo:
            return dict(entry)
    return {}


def _wrap(name: str, generator: str, body: str) -> str:
    return (
        f"<!-- coreforge:{name}:begin -->\n"
        f"<!-- Generated by `coreforge docs-blocks --write` from {generator}; do not edit. -->\n\n"
        f"{body.rstrip()}\n"
        f"<!-- coreforge:{name}:end -->"
    )


def render_blocks(root: Path, registry: Mapping[str, Any], repo: str | None) -> dict[str, str]:
    """Every block this checkout can carry, by name, as it must read."""

    entry = _entry(registry, repo)
    scan = _scan(root, registry, repo)
    found = _found(scan)
    declared = declared_uses(registry, repo)
    uses = declared if declared is not None else _uses(scan)
    title = str(entry.get("title") or repo or root.name)

    rows = []
    own = _own_version(root)
    if own:
        rows.append(f"| {title} (this repository) | {own} |")
    for forge, versions in sorted(found.get("forges", {}).items()):
        rows.append(f"| {_label(forge)} | {', '.join(versions)} |")
    versions = "| Product | Version |\n| --- | --- |\n" + ("\n".join(rows) if rows else "| (none) | - |")

    owner = str(registry.get("owner", ""))
    by_name = {str(item.get("name")): item for item in registry.get("repos", [])}
    lines = []
    if entry.get("site"):
        lines.append(f"- Site: <{entry['site']}>")
    if repo and owner:
        lines.append(f"- Repository: <https://github.com/{owner}/{repo}>")
    platform = next((item for item in registry.get("repos", []) if item.get("kind") == "platform"), None)
    if platform and platform.get("site") and platform.get("name") != repo:
        lines.append(f"- Platform: [{platform.get('title', 'Forge Platform')}]({platform['site']})")
    depends = [by_name[item] for item in uses if item in by_name]
    if depends:
        links = ", ".join(
            f"[{item.get('title', item['name'])}]({item.get('site') or f'https://github.com/{owner}/{item["name"]}'})"
            for item in depends
        )
        lines.append(f"- Depends on: {links}")
    if repo and owner and (root / "docs" / "decisions.md").is_file():
        lines.append(f"- Decisions: <https://github.com/{owner}/{repo}/blob/main/docs/decisions.md>")
    links_body = "\n".join(lines) if lines else "- (no registry entry)"

    stack = render_stack_docs(expected_stack(registry, repo), found, uses)
    stack_body = stack.split("\n", 1)[1].rsplit("\n", 1)[0].split("\n", 2)[-1]  # table between the markers
    testing = registry.get("testing", {})
    levels = testing.get("kinds", {}).get(entry.get("kind"), {})
    types = testing.get("types", {})
    layer = {item.get("id"): item.get("title") for item in registry.get("layers", [])}.get(entry.get("layer"))
    floor = (entry.get("coverage") or {}).get("floor")
    test_rows = [
        f"| {types.get(name, {}).get('title', name)} | {level} | {types.get(name, {}).get('checks', '')} |"
        for name, level in sorted(levels.items(), key=lambda item: (item[1] != "required", item[0]))
    ]
    facts = [f"Layer: {layer or '-'}", f"coverage floor: {f'{floor} %' if floor is not None else 'none'}"]
    testing_body = (
        "; ".join(facts)
        + " (PLAT-DEC-007).\n\n| Test type | Level | What it checks |\n| --- | --- | --- |\n"
        + ("\n".join(test_rows) if test_rows else "| (none) | - | - |")
    )
    return {
        "testing": _wrap("testing", "CoreForge's registry (PLAT-DEC-007)", testing_body),
        "versions": _wrap("versions", "CoreForge's registry and this repository's pins", versions),
        "links": _wrap("links", "CoreForge's registry", links_body),
        "stack": _wrap("stack", "CoreForge's registry", stack_body),
    }


def check_blocks(
    root: Path, registry: Mapping[str, Any], repo: str | None, *, write: bool = False, exclude: Iterable[str] = ()
) -> Result:
    """Report (or with ``write`` refresh) every generated block of the checkout's Markdown."""

    result = Result(command="docs-blocks", product="coreforge")
    blocks = render_blocks(root, registry, repo)
    changed: list[str] = []
    count = 0
    for path in markdown_files(root, exclude=exclude):
        relative = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        updated = text
        for match in BLOCK.finditer(text):
            name = match.group("name")
            if name == "stack" and (relative == DOCS_FILE or "coreforge stack-docs" in match.group(0)):
                continue  # stack-check owns the stack block of CONTRIBUTING.md
            count += 1
            line = text.count("\n", 0, match.start()) + 1
            want = blocks.get(name)
            if want is None:
                result.add(
                    "docs-block-unknown",
                    f"unknown generated block {name!r}; known: {', '.join(sorted(blocks))}",
                    file=relative,
                    line=line,
                )
                continue
            if match.group(0) != want:
                if write:
                    updated = updated.replace(match.group(0), want)
                else:
                    result.add(
                        "docs-block-stale",
                        f"the {name} block differs from CoreForge's registry; run 'coreforge docs-blocks --write'",
                        file=relative,
                        line=line,
                    )
        if write and updated != text:
            path.write_text(updated, encoding="utf-8")
            changed.append(relative)
    result.data["blocks"] = count
    result.data["written"] = changed
    return result


# --- commands -------------------------------------------------------------------------------


def shell_lines(path: Path) -> list[tuple[int, str]]:
    """The command lines of the shell code blocks of a Markdown file, continuations joined."""

    lines = path.read_text(encoding="utf-8").splitlines()
    found: list[tuple[int, str]] = []
    fence: str | None = None
    active = False
    pending: tuple[int, str] | None = None
    for number, raw in enumerate(lines, start=1):
        match = FENCE.match(raw)
        if fence is None:
            if match:
                fence = match.group("fence")
                info = match.group("info").strip()
                language = info.split()[0].lower() if info else ""
                active = language in SHELL_LANGS and NO_CHECK not in info
            continue
        if match and match.group("fence").startswith(fence[0]) and len(match.group("fence")) >= len(fence):
            if not match.group("info").strip():
                fence, active, pending = None, False, None
                continue
        if not active:
            continue
        text = raw.strip()
        if pending is not None:
            start, before = pending
            text = before + " " + text
            number = start
            pending = None
        if text.endswith("\\"):
            pending = (number, text[:-1].rstrip())
            continue
        if text.startswith(("$ ", "% ", "> ")):
            text = text[2:]
        if text and not text.startswith("#") and NO_CHECK not in text:
            found.append((number, text))
    return found


def invocations(line: str, clis: Iterable[str]) -> list[tuple[str, list[str], list[str]]]:
    """``(cli, words, long options)`` for each segment of a shell line that runs one of ``clis``."""

    wanted = set(clis)
    try:
        tokens = shlex.split(line, comments=True)
    except ValueError:
        return []
    segments: list[list[str]] = [[]]
    for token in tokens:
        if token in {"&&", "||", ";", "|"} or token.endswith(";"):
            if token.endswith(";") and token != ";":  # noqa: S105 (a shell token, not a secret)
                segments[-1].append(token[:-1])
            segments.append([])
        else:
            segments[-1].append(token)
    found = []
    for segment in segments:
        while segment and re.fullmatch(r"[A-Z_][A-Z0-9_]*=.*", segment[0]):
            segment = segment[1:]
        stripped = True
        while stripped:
            stripped = False
            for prefix in PREFIXES:
                if tuple(segment[: len(prefix)]) == prefix:
                    segment = segment[len(prefix) :]
                    stripped = True
        if not segment or segment[0] not in wanted:
            continue
        words: list[str] = []
        options: list[str] = []
        after_option = False
        for token in segment[1:]:
            if re.match(r"^--?[A-Za-z0-9]", token):
                name = token.split("=", 1)[0]
                if name.startswith("--") and name not in {"--help", "--version"}:
                    options.append(name)
                after_option = "=" not in token
                continue
            if WORD.match(token):
                # a word right after an option may be its value: marked with a leading "="
                words.append(f"={token}" if after_option else token)
            elif not after_option:
                break
            after_option = False
        found.append((segment[0], words, sorted(set(options))))
    return found


_ARGPARSE_CHOICES = re.compile(r"^\s+\{([A-Za-z0-9_,.-]+)\}", re.M)
_BOX = re.compile(r"^[\s│|]*")


def help_commands(text: str) -> set[str] | None:
    """The subcommands a ``--help`` text lists (argparse or Click/Typer), or None when it lists none."""

    commands: set[str] = set()
    for choices in _ARGPARSE_CHOICES.findall(text):
        commands.update(choices.split(","))
    section = False
    for line in text.splitlines():
        heading = line.strip().strip("╭╮│─ ").rstrip(":").strip().lower()
        if heading in {"commands", "subcommands", "available commands"}:
            section = True
            continue
        if not section:
            continue
        if not line.strip() or line.lstrip().startswith("╰") or not line[:1].isspace() and not line.startswith("│"):
            section = False
            continue
        word = _BOX.sub("", line).split(" ", 1)[0].strip()
        if WORD.match(word):
            commands.add(word)
    return commands or None


Runner = Callable[[Sequence[str]], str | None]


def run_help(command: Sequence[str]) -> str | None:
    """The ``--help`` output of a command, or None when it does not run."""

    env = {**os.environ, "COLUMNS": "200", "NO_COLOR": "1", "TERM": "dumb", "TERMINAL_WIDTH": "200"}
    try:
        done = subprocess.run([*command, "--help"], capture_output=True, text=True, timeout=60, env=env, check=False)
    except OSError, subprocess.TimeoutExpired:
        return None
    out = done.stdout + done.stderr
    return out if done.returncode == 0 else None


def check_commands(
    root: Path,
    clis: Iterable[str],
    *,
    exclude: Iterable[str] = (),
    runner: Runner | None = None,
    available: Callable[[str], bool] | None = None,
) -> Result:
    """Every platform command in the shell blocks of the documentation exists in the installed CLI."""

    result = Result(command="doc-commands", product="coreforge")
    runner = runner or run_help
    available = available or (lambda cli: shutil.which(cli) is not None)
    cache: dict[tuple[str, ...], str | None] = {}
    clis = list(clis)
    skipped: set[str] = set()
    checked = 0

    def helptext(path: tuple[str, ...]) -> str | None:
        if path not in cache:
            cache[path] = runner(list(path))
        return cache[path]

    for file in markdown_files(root, exclude=exclude):
        relative = file.relative_to(root).as_posix()
        for number, line in shell_lines(file):
            for cli, words, options in invocations(line, clis):
                if not available(cli):
                    skipped.add(cli)
                    continue
                checked += 1
                path: tuple[str, ...] = (cli,)
                text = helptext(path)
                if text is None:
                    result.add("doc-command-help", f"'{cli} --help' does not run", file=relative, line=number)
                    continue
                texts = [text]
                for raw in words:
                    word = raw.lstrip("=")
                    commands = help_commands(text)
                    if commands is None:
                        break  # the rest are arguments
                    if word not in commands:
                        if raw.startswith("="):
                            continue  # the value of the option before it
                        result.add(
                            "doc-command-unknown",
                            f"'{' '.join((*path, word))}': {' '.join(path)} has no command {word!r}",
                            file=relative,
                            line=number,
                        )
                        text = None
                        break
                    path = (*path, word)
                    text = helptext(path)
                    if text is None:
                        break
                    texts.append(text)
                if text is None:
                    continue
                for option in options:
                    pattern = rf"(?<![\w-]){re.escape(option)}(?![\w-])"
                    if not any(re.search(pattern, item or "") for item in texts):
                        result.add(
                            "doc-command-option",
                            f"'{' '.join(path)}' has no option {option}",
                            file=relative,
                            line=number,
                        )
    for cli in sorted(skipped):
        result.add("doc-command-skipped", f"{cli} is not installed; its commands were not checked", Severity.INFO)
    result.data["checked"] = checked
    result.data["skipped"] = sorted(skipped)
    return result


# --- links between repositories ---------------------------------------------------------------


def repo_paths(checkout: Path) -> set[str]:
    """Every file and folder of a checkout, as POSIX paths (``git ls-tree`` when it is a clone)."""

    try:
        out = subprocess.run(
            ["git", "-C", str(checkout), "ls-tree", "-r", "-t", "--name-only", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        return set(out.splitlines())
    except OSError, subprocess.CalledProcessError:
        paths = set()
        for path in checkout.rglob("*"):
            relative = path.relative_to(checkout)
            if ".git" not in relative.parts:
                paths.add(relative.as_posix())
        return paths


def check_links(
    root: Path,
    registry: Mapping[str, Any],
    repo: str | None,
    trees: Mapping[str, set[str]],
    *,
    exclude: Iterable[str] = (),
) -> Result:
    """Links to ``github.com/<owner>/<repo>/blob|tree/main/<path>`` name paths that exist.

    ``trees`` maps a registered repository to its paths; the repository itself is read from
    ``root`` when it is missing there. A registered repository without a tree is skipped.
    """

    result = Result(command="doc-links", product="coreforge")
    owner = str(registry.get("owner", "")).lower()
    names = {str(item.get("name")) for item in registry.get("repos", [])}
    own: set[str] | None = None
    checked = 0
    skipped: set[str] = set()
    for file in markdown_files(root, exclude=exclude):
        relative = file.relative_to(root).as_posix()
        for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), start=1):
            if NO_CHECK in line:
                continue
            for match in GITHUB_LINK.finditer(line):
                target = match.group("repo")
                if match.group("owner").lower() != owner or target not in names:
                    continue
                path = urllib.parse.unquote(match.group("path")).rstrip("/").rstrip(".,;:")
                if target == repo and target not in trees:
                    if own is None:
                        own = repo_paths(root)
                    tree: set[str] | None = own
                else:
                    tree = trees.get(target)
                if tree is None:
                    skipped.add(target)
                    continue
                checked += 1
                if path and path not in tree:
                    result.add(
                        "doc-link-missing",
                        f"{target} has no {path!r} on main ({match.group(0)})",
                        file=relative,
                        line=number,
                    )
    if skipped:
        result.add(
            "doc-link-skipped",
            f"links to {', '.join(sorted(skipped))} were not checked (no clone; use --clone)",
            Severity.INFO,
        )
    result.data["checked"] = checked
    return result


def clone_trees(registry: Mapping[str, Any], names: Iterable[str], target: Path, *, base: str) -> dict[str, set[str]]:
    """Blob-less clones of registered repositories, as path sets (no file contents are fetched)."""

    owner = registry.get("owner")
    trees = {}
    for name in names:
        where = target / name
        done = subprocess.run(
            [
                "git",
                "clone",
                "--quiet",
                "--depth",
                "1",
                "--filter=blob:none",
                "--no-checkout",
                f"{base.rstrip('/')}/{owner}/{name}.git",
                str(where),
            ],
            capture_output=True,
            check=False,
        )
        if done.returncode == 0:
            trees[name] = repo_paths(where)
    return trees


# --- all together ------------------------------------------------------------------------------


def docs_check(
    root: Path,
    registry: Mapping[str, Any],
    repo: str | None,
    *,
    trees: Mapping[str, set[str]] | None = None,
    commands: bool = True,
    runner: Runner | None = None,
    available: Callable[[str], bool] | None = None,
) -> Result:
    """Generated blocks, documentation currency, commands and links, in one result."""

    result = Result(command="docs-check", product="coreforge")
    settings = load_settings(root)
    exclude = [*settings.get("exclude", []), *settings.get("history", [])]
    parts: list[Result] = [check_blocks(root, registry, repo, exclude=settings.get("history", []))]
    if (root / CURRENCY_FILE).is_file():
        currency = doc_currency(root, root / CURRENCY_FILE)
        currency.problems = [_relative(item, root) for item in currency.problems]
        parts.append(currency)
    else:
        result.add(
            "docs-currency-missing",
            f"no {CURRENCY_FILE}; copy CoreForge's sdlc/templates/{CURRENCY_FILE} and name this repository's facts",
            file=CURRENCY_FILE,
        )
    if commands:
        forges = [str(item["name"]) for item in registry.get("repos", []) if item.get("kind") == "forge"]
        parts.append(
            check_commands(root, settings.get("clis", forges), exclude=exclude, runner=runner, available=available)
        )
    parts.append(check_links(root, registry, repo, trees or {}, exclude=exclude))
    for part in parts:
        result.problems.extend(part.problems)
        result.data[part.command] = part.data
    return result


def _relative(problem: Problem, root: Path) -> Problem:
    if problem.file and Path(problem.file).is_absolute():
        try:
            file = Path(problem.file).relative_to(root.resolve()).as_posix()
        except ValueError:
            try:
                file = Path(problem.file).relative_to(root).as_posix()
            except ValueError:
                return problem
        return Problem(problem.code, problem.message, problem.severity, file, problem.line)
    return problem


# --- pull request rule ---------------------------------------------------------------------------


def check_docs_touched(
    changed: Iterable[str],
    body: str,
    *,
    code: Sequence[str] = CODE_GLOBS,
    docs: Sequence[str] = DOC_GLOBS,
    not_code: Sequence[str] = NOT_CODE_GLOBS,
) -> Result:
    """Code changed without documentation: the pull request body must say why."""

    result = Result(command="docs-touched", product="coreforge")
    files = [path for path in changed if path]
    code_files = [path for path in files if _matches(path, code) and not _matches(path, not_code)]
    doc_files = [path for path in files if _matches(path, docs)]
    result.data["code"] = code_files
    result.data["docs"] = doc_files
    if code_files and not doc_files and not DOCS_REASON.search(body or ""):
        listed = ", ".join(code_files[:5]) + (" ..." if len(code_files) > 5 else "")
        result.problems.append(
            Problem(
                "docs-not-touched",
                f"code changed ({listed}) but no documentation did; update the docs, or write "
                "'Docs: not needed because <reason>' in the pull request description",
                Severity.ERROR,
            )
        )
    return result


# --- daily audit -------------------------------------------------------------------------------

ISSUE_LABEL = "docs-audit"


def audit_docs(registry: Mapping[str, Any], checkouts: Mapping[str, Path]) -> Result:
    """Run :func:`docs_check` (without commands) on every checkout; links resolve between them all."""

    result = Result(command="docs-audit", product="coreforge")
    trees = {name: repo_paths(root) for name, root in checkouts.items()}
    rows: dict[str, Any] = {}
    for name, root in checkouts.items():
        checked = docs_check(root, registry, name, trees=trees, commands=False)
        for item in checked.problems:
            file = f"{name}/{item.file}" if item.file else name
            result.problems.append(Problem(item.code, f"{name}: {item.message}", item.severity, file, item.line))
        rows[name] = [item.to_dict() for item in checked.problems if item.severity != Severity.INFO]
    result.data["repos"] = rows
    return result


def issue_body(repo: str, problems: Sequence[Mapping[str, Any]], *, owner: str, run_url: str = "") -> str:
    """The body of the audit issue of one repository: what is stale and how to fix it."""

    lines = [
        f"The daily documentation audit found stale documentation in [{repo}](https://github.com/{owner}/{repo}).",
        "It is updated every day and closed when the repository is clean (PLAT-DEC-008).",
        "",
        "| Where | Check | Finding |",
        "| --- | --- | --- |",
    ]
    for item in problems:
        where = item.get("file") or repo
        if item.get("line"):
            where = f"{where}:{item['line']}"
        message = str(item.get("message", "")).replace("|", "\\|")
        lines.append(f"| `{where}` | {item.get('code')} | {message} |")
    lines += [
        "",
        "Fix: `coreforge docs-blocks --write` refreshes generated blocks; edit the rest by hand.",
    ]
    if run_url:
        lines.append(f"Run: {run_url}")
    return "\n".join(lines) + "\n"


def sync_issues(
    issues_repo: str,
    findings: Mapping[str, Sequence[Mapping[str, Any]]],
    *,
    owner: str,
    http: Any,
    api: str = "https://api.github.com",
    run_url: str = "",
) -> dict[str, str]:
    """One open issue per repository with findings, in ``issues_repo``; closed when clean.

    Returns ``{repo: "created" | "updated" | "closed" | "clean"}``.
    """

    existing: dict[str, Mapping[str, Any]] = {}
    page = 1
    while True:
        batch = http(
            "GET", f"{api}/repos/{issues_repo}/issues?state=open&labels={ISSUE_LABEL}&per_page=100&page={page}", None
        )
        for issue in batch:
            title = str(issue.get("title", ""))
            if title.startswith(f"{ISSUE_LABEL}: "):
                existing[title.removeprefix(f"{ISSUE_LABEL}: ")] = issue
        if len(batch) < 100:
            break
        page += 1
    actions = {}
    for repo, problems in sorted(findings.items()):
        issue = existing.get(repo)
        if problems:
            body = issue_body(repo, problems, owner=owner, run_url=run_url)
            if issue is None:
                http(
                    "POST",
                    f"{api}/repos/{issues_repo}/issues",
                    {"title": f"{ISSUE_LABEL}: {repo}", "body": body, "labels": [ISSUE_LABEL]},
                )
                actions[repo] = "created"
            else:
                http("PATCH", f"{api}/repos/{issues_repo}/issues/{issue['number']}", {"body": body})
                actions[repo] = "updated"
        elif issue is not None:
            http(
                "PATCH",
                f"{api}/repos/{issues_repo}/issues/{issue['number']}",
                {"state": "closed", "state_reason": "completed"},
            )
            actions[repo] = "closed"
        else:
            actions[repo] = "clean"
    return actions
