"""Short CI reports: one table in the job summary and one annotation per problem.

A forge's CI step runs its command with ``--json``, or builds a :class:`Result` in Python, and
calls :func:`report`. The job log keeps the full output; the summary shows only the counts and
the first problems, so a red run says why in one screen.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path
from typing import TextIO

from .result import Result, github_annotations

DEFAULT_LIMIT = 20


def summary_markdown(results: Iterable[Result], *, limit: int = DEFAULT_LIMIT) -> str:
    """A Markdown table of every result, then the first ``limit`` errors and warnings."""

    results = list(results)
    lines = ["| Check | Result | Errors | Warnings |", "| --- | --- | ---: | ---: |"]
    shown: list[str] = []
    for result in results:
        counts = result.counts()
        status = "✅ OK" if result.ok else "❌ Failed"
        lines.append(f"| `{result.product} {result.command}` | {status} | {counts['error']} | {counts['warning']} |")
        for problem in sorted(result.problems):
            if problem.severity.value != "info":
                shown.append(f"- `{result.command}` {problem}")
    if shown:
        lines.append("")
        lines.extend(shown[:limit])
        if len(shown) > limit:
            lines.append(f"- … and {len(shown) - limit} more in the job log")
    return "\n".join(lines) + "\n"


def report(
    results: Iterable[Result],
    *,
    stream: TextIO | None = None,
    summary_path: str | os.PathLike[str] | None = None,
    limit: int = DEFAULT_LIMIT,
) -> bool:
    """Print annotations and append the summary to ``$GITHUB_STEP_SUMMARY`` when set.

    Returns ``True`` when every result is ok, so a caller can ``sys.exit(0 if ok else 1)``.
    """

    results = list(results)
    if stream is not None:
        for result in results:
            stream.write(github_annotations(result))
    target = summary_path or os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with Path(target).open("a", encoding="utf-8") as handle:
            handle.write(summary_markdown(results, limit=limit))
    return all(result.ok for result in results)
