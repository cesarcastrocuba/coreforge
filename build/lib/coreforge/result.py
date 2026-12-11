"""The result every forge command returns: problems, data and artifacts, in text or JSON.

A command builds one :class:`Result`. The human CLI prints one line per problem with
:func:`render_text`; ``--json`` prints :meth:`Result.to_json`; CI prints
:func:`github_annotations`. The exit code comes from :func:`exit_code`, so every forge
answers the same way: 0 when there is no error, 1 when a check found an error, 2 when the
command could not run at all.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

RESULT_SCHEMA = "coreforge.result/v1"

EXIT_OK = 0
EXIT_PROBLEMS = 1
EXIT_ERROR = 2


class Severity(StrEnum):
    """How much a problem matters. Only ``error`` makes a result fail."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass(frozen=True, order=True)
class Problem:
    """One finding, stable enough for machines: a code, a severity and where it is."""

    code: str
    message: str
    severity: Severity = Severity.ERROR
    file: str | None = None
    line: int | None = None
    ids: tuple[str, ...] = ()

    @property
    def location(self) -> str:
        if self.file is None:
            return ""
        return f"{self.file}:{self.line}" if self.line is not None else self.file

    def __str__(self) -> str:
        prefix = f"{self.location}: " if self.location else ""
        return f"{prefix}{self.severity.value}[{self.code}]: {self.message}"

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "code": self.code,
            "severity": self.severity.value,
            "message": self.message,
        }
        if self.file is not None:
            data["file"] = self.file
        if self.line is not None:
            data["line"] = self.line
        if self.ids:
            data["ids"] = list(self.ids)
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Problem:
        return cls(
            code=str(data["code"]),
            message=str(data["message"]),
            severity=Severity(data.get("severity", "error")),
            file=data.get("file"),
            line=data.get("line"),
            ids=tuple(data.get("ids", ())),
        )


@dataclass
class Result:
    """The outcome of one command. ``ok`` is derived: no problem of severity ``error``."""

    command: str
    product: str
    problems: list[Problem] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)
    artifacts: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(p.severity is Severity.ERROR for p in self.problems)

    def add(
        self,
        code: str,
        message: str,
        severity: Severity = Severity.ERROR,
        *,
        file: str | None = None,
        line: int | None = None,
        ids: Iterable[str] = (),
    ) -> Problem:
        problem = Problem(code, message, severity, file, line, tuple(ids))
        self.problems.append(problem)
        return problem

    def extend(self, problems: Iterable[Problem]) -> None:
        self.problems.extend(problems)

    def counts(self) -> dict[str, int]:
        counts = {s.value: 0 for s in Severity}
        for problem in self.problems:
            counts[problem.severity.value] += 1
        return counts

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": RESULT_SCHEMA,
            "product": self.product,
            "command": self.command,
            "ok": self.ok,
            "counts": self.counts(),
            "problems": [p.to_dict() for p in sorted(self.problems)],
            "data": self.data,
            "artifacts": sorted(self.artifacts),
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Result:
        if data.get("schema") != RESULT_SCHEMA:
            raise ValueError(f"not a {RESULT_SCHEMA} document")
        return cls(
            command=str(data["command"]),
            product=str(data["product"]),
            problems=[Problem.from_dict(p) for p in data.get("problems", [])],
            data=dict(data.get("data", {})),
            artifacts=list(data.get("artifacts", [])),
        )


def exit_code(result: Result) -> int:
    """0 without errors, 1 with errors. Commands that cannot run return ``EXIT_ERROR``."""

    return EXIT_OK if result.ok else EXIT_PROBLEMS


def render_text(result: Result, *, verbose: bool = False) -> str:
    """One line per problem, sorted, then a one-line summary. ``info`` only when verbose."""

    lines = [str(p) for p in sorted(result.problems) if verbose or p.severity is not Severity.INFO]
    counts = result.counts()
    status = "OK" if result.ok else "FAILED"
    lines.append(
        f"{result.product} {result.command}: {status} ({counts['error']} error(s), {counts['warning']} warning(s))"
    )
    return "\n".join(lines) + "\n"


def _escape_data(value: str) -> str:
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escape_property(value: str) -> str:
    return _escape_data(value).replace(":", "%3A").replace(",", "%2C")


def github_annotations(result: Result) -> str:
    """GitHub Actions workflow commands (``::error file=...::message``) for each problem."""

    kinds = {Severity.ERROR: "error", Severity.WARNING: "warning", Severity.INFO: "notice"}
    lines = []
    for problem in sorted(result.problems):
        props = []
        if problem.file is not None:
            props.append(f"file={_escape_property(problem.file)}")
        if problem.line is not None:
            props.append(f"line={problem.line}")
        props.append(f"title={_escape_property(problem.code)}")
        lines.append(f"::{kinds[problem.severity]} {','.join(props)}::{_escape_data(problem.message)}")
    return "\n".join(lines) + ("\n" if lines else "")
