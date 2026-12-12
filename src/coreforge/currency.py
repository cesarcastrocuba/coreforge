"""Documentation currency: a version written in prose must match the file that owns it.

A status sentence such as "the template pins toolkit `0.33.0`" goes stale silently at the next
release. A forge describes, once, which **facts** its repository declares (a version in
``pyproject.toml``, a heading, a pin) and which **statements** in its documents repeat them;
:func:`check_currency` reports every statement that disagrees with its fact.

- A :class:`Fact` is a named set of accepted values and a short description of where they come
  from (for the message). :func:`read_source` reads one value from a TOML or JSON key or a
  regular expression; a forge with other formats (YAML) builds the fact itself.
- A :class:`Statement` is a pattern whose group names a value. In ``match`` mode the value must be
  one of the fact's values; in ``forbid`` mode the statement is rejected when its value is one of
  them (for example a release tag that only a catalog may state).
- Stale phrases are wording that describes shipped work as future (``"status: planned"``).
- History files (decisions, change logs) are never checked, and a statement may stop at the first
  history heading of a file (``## History``, ``## Changelog``...).

``coreforge doc-currency --config doc-currency.toml`` runs the same check from a TOML file::

    [facts.version]
    source = { file = "pyproject.toml", toml = "project.version" }

    [[statements]]
    fact = "version"
    pattern = 'pins `v(\\d+\\.\\d+\\.\\d+)`'
    files = ["README.md", "docs/*.md"]

    [stale]
    phrases = ["status: planned"]
    files = ["*.md", "docs/*.md"]

    history = ["CHANGELOG.md", "docs/decisions.md"]
"""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .result import Problem, Result

HISTORY_HEADING = re.compile(r"^##\s+(Implemented|History|Changelog|Release notes)\b", re.IGNORECASE)
MATCH = "match"
FORBID = "forbid"
DEFAULT_MESSAGES = {
    MATCH: "states {fact} {found}; {source} says {expected}",
    FORBID: "states {found}, which only {source} may state",
}


class SourceError(Exception):
    """A source of truth is missing or has an unexpected shape."""


@dataclass(frozen=True)
class Fact:
    """The values a repository's own files declare for one name, and where they come from."""

    name: str
    values: frozenset[str]
    source: str

    @property
    def expected(self) -> str:
        return " or ".join(sorted(self.values))


@dataclass(frozen=True)
class Statement:
    """Where prose repeats a fact: a pattern, the group holding the value and the files to read."""

    fact: str
    pattern: re.Pattern[str]
    files: tuple[str, ...]
    group: int = 1
    mode: str = MATCH
    stop_at_history: bool = False
    message: str = ""
    code: str = "doc-currency-version"

    def describe(self, fact: Fact, match: re.Match[str]) -> str:
        template = self.message or DEFAULT_MESSAGES[self.mode]
        return template.format(
            fact=fact.name,
            found=match.group(self.group),
            expected=fact.expected,
            source=fact.source,
            groups=match.groups(),
        )


@dataclass(frozen=True)
class Stale:
    """Phrases that describe shipped work as pending, and the documents that must not use them."""

    phrases: tuple[str, ...] = ()
    files: tuple[str, ...] = ("*.md", "docs/*.md")


@dataclass(frozen=True)
class CurrencyConfig:
    facts: Mapping[str, Fact]
    statements: tuple[Statement, ...]
    stale: Stale = field(default_factory=Stale)
    history: frozenset[str] = frozenset()


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SourceError(f"cannot read {path}: {exc}") from exc


def _dig(data: Any, dotted: str, path: Path) -> str:
    value = data
    for part in dotted.split("."):
        if not isinstance(value, Mapping) or part not in value:
            raise SourceError(f"{path} has no key {dotted!r}")
        value = value[part]
    if not isinstance(value, str | int | float):
        raise SourceError(f"{path} key {dotted!r} is not a scalar")
    return str(value)


def read_source(root: Path, source: Mapping[str, str]) -> str:
    """One value from ``{"file": ..., "toml"|"json"|"regex": ...}``; a regex returns its group 1."""

    path = root / source["file"]
    text = _read(path)
    if "toml" in source:
        try:
            return _dig(tomllib.loads(text), source["toml"], path)
        except tomllib.TOMLDecodeError as exc:
            raise SourceError(f"{path} is not TOML: {exc}") from exc
    if "json" in source:
        try:
            return _dig(json.loads(text), source["json"], path)
        except json.JSONDecodeError as exc:
            raise SourceError(f"{path} is not JSON: {exc}") from exc
    if "regex" in source:
        found = re.search(source["regex"], text, re.MULTILINE)
        if found is None:
            raise SourceError(f"{path} has no match for {source['regex']!r}")
        return found.group(1)
    raise SourceError(f"source for {path} names no toml, json or regex key")


def _files(root: Path, patterns: Iterable[str], history: frozenset[str]) -> list[Path]:
    seen: dict[Path, None] = {}
    for pattern in patterns:
        for path in sorted(root.glob(pattern)):
            if path.is_file() and path.relative_to(root).as_posix() not in history:
                seen.setdefault(path, None)
    return list(seen)


def _lines(path: Path) -> list[tuple[int, str]]:
    return list(enumerate(path.read_text(encoding="utf-8").splitlines(), start=1))


def statement_problems(path: Path, statement: Statement, fact: Fact) -> list[Problem]:
    """The statements of one kind in one file that disagree with their fact."""

    problems: list[Problem] = []
    for number, line in _lines(path):
        if statement.stop_at_history and HISTORY_HEADING.match(line.strip()):
            break
        for match in statement.pattern.finditer(line):
            known = match.group(statement.group) in fact.values
            if known == (statement.mode == FORBID):
                problems.append(Problem(statement.code, statement.describe(fact, match), file=str(path), line=number))
    return problems


def stale_problems(path: Path, phrases: Sequence[str]) -> list[Problem]:
    return [
        Problem("doc-currency-stale", f"describes shipped work as pending: {phrase!r}", file=str(path), line=number)
        for number, line in _lines(path)
        for phrase in phrases
        if phrase in line.lower()
    ]


def check_currency(root: Path, config: CurrencyConfig) -> list[Problem]:
    """Every statement that disagrees with its fact, then every stale phrase, without repeats."""

    problems: list[Problem] = []
    for statement in config.statements:
        fact = config.facts.get(statement.fact)
        if fact is None:
            raise SourceError(f"statement names unknown fact {statement.fact!r}")
        for path in _files(root, statement.files, config.history):
            problems += statement_problems(path, statement, fact)
    if config.stale.phrases:
        for path in _files(root, config.stale.files, config.history):
            problems += stale_problems(path, config.stale.phrases)
    unique: dict[tuple[str | None, int | None, str], Problem] = {}
    for problem in problems:
        unique.setdefault((problem.file, problem.line, problem.message), problem)
    return list(unique.values())


def load_config(root: Path, data: Mapping[str, Any]) -> CurrencyConfig:
    """A :class:`CurrencyConfig` from the TOML shape in the module docstring."""

    facts: dict[str, Fact] = {}
    for name, spec in data.get("facts", {}).items():
        sources = spec.get("sources") or [spec["source"]]
        values = frozenset(read_source(root, source) for source in sources)
        label = spec.get("label") or " and ".join(dict.fromkeys(source["file"] for source in sources))
        facts[name] = Fact(name, values, label)
    statements = tuple(
        Statement(
            fact=item["fact"],
            pattern=re.compile(item["pattern"], re.IGNORECASE if item.get("ignore_case") else 0),
            files=tuple(item["files"]),
            group=int(item.get("group", 1)),
            mode=item.get("mode", MATCH),
            stop_at_history=bool(item.get("stop_at_history", False)),
            message=item.get("message", ""),
        )
        for item in data.get("statements", [])
    )
    for statement in statements:
        if statement.mode not in DEFAULT_MESSAGES:
            raise SourceError(f"statement mode must be match or forbid, not {statement.mode!r}")
    stale = data.get("stale", {})
    return CurrencyConfig(
        facts=facts,
        statements=statements,
        stale=Stale(tuple(stale.get("phrases", ())), tuple(stale.get("files", Stale.files))),
        history=frozenset(data.get("history", ())),
    )


def doc_currency(root: Path, config_path: Path, *, product: str = "coreforge") -> Result:
    """The ``doc-currency`` command: read the TOML config and check the checkout."""

    result = Result(command="doc-currency", product=product)
    try:
        config = load_config(root, tomllib.loads(_read(config_path)))
        result.extend(check_currency(root, config))
    except (SourceError, tomllib.TOMLDecodeError, KeyError, re.error) as exc:
        result.add("doc-currency-source", str(exc), file=str(config_path))
    return result
