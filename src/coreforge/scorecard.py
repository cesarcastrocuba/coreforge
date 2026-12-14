"""Read OpenSSF Scorecard results for the platform's repositories (``PLAT-DEC-007``, security).

The daily ``scorecard-audit.yml`` runs the Scorecard command line (``scorecard --format=json``)
on every active repository of the registry and passes the JSON files to :func:`check_scorecard`.
The audit reports; it never fails on a score:

- ``scorecard-check-low`` (warning): a check scored below ``minimum`` (default 5 of 10);
- ``scorecard-report`` (error): a result file cannot be read, so the audit itself is broken.

A check that Scorecard could not evaluate (score -1, for example ``Branch-Protection`` without an
administrator token) is listed with no score and raises nothing.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .result import Problem, Result, Severity

DEFAULT_MINIMUM = 5


def _repo_name(document: dict[str, Any], path: Path) -> str:
    name = str((document.get("repo") or {}).get("name") or path.stem)
    return name.rsplit("/", 1)[-1]


def check_scorecard(reports: list[Path], *, minimum: float = DEFAULT_MINIMUM, product: str = "coreforge") -> Result:
    result = Result(command="scorecard", product=product)
    rows: list[dict[str, Any]] = []
    for path in reports:
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
            checks = document["checks"]
            if not isinstance(checks, list):
                raise TypeError("checks is not a list")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            result.problems.append(
                Problem("scorecard-report", f"cannot read the Scorecard result: {exc}", file=str(path))
            )
            continue
        repo = _repo_name(document, path)
        scores: dict[str, int | None] = {}
        for check in checks:
            name = str(check.get("name", "?"))
            raw = check.get("score")
            score = raw if isinstance(raw, int) and raw >= 0 else None
            scores[name] = score
            if score is not None and score < minimum:
                result.add(
                    "scorecard-check-low",
                    f"{repo}: {name} {score}/10: {check.get('reason', '')}".rstrip(": "),
                    Severity.WARNING,
                )
        overall = document.get("score")
        rows.append(
            {
                "repo": repo,
                "score": overall if isinstance(overall, (int, float)) and overall >= 0 else None,
                "checks": scores,
            }
        )
    rows.sort(key=lambda row: row["repo"])
    result.data.update({"minimum": minimum, "repos": rows})
    return result


def summary_table(result: Result) -> str:
    """A job-summary table: one row per repository, its score and the checks below the minimum."""

    minimum = result.data.get("minimum", DEFAULT_MINIMUM)
    lines = [
        "### OpenSSF Scorecard",
        "",
        f"| Repository | Score | Checks below {minimum} |",
        "| --- | --- | --- |",
    ]
    for row in result.data.get("repos", []):
        low = sorted(name for name, score in row["checks"].items() if score is not None and score < minimum)
        score = "–" if row["score"] is None else f"{row['score']:.1f}"
        lines.append(f"| {row['repo']} | {score} | {', '.join(low) or 'none'} |")
    return "\n".join(lines) + "\n"
