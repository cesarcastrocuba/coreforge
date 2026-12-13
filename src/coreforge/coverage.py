"""Hold a repository's test coverage to the floor the registry gives it (``PLAT-DEC-007``).

:func:`check_coverage` reads the JSON report of coverage.py (``pytest --cov-report=json``) and
compares its total, lines and branches together, with the repository's ``coverage.floor`` in
``sdlc/repos.json``. The floor starts at the coverage measured when it is introduced, rounded down
to a multiple of five, and only goes up: raising it is a change to the registry.

- ``coverage-below-floor`` (error): the total is under the floor;
- ``coverage-no-floor`` (info): the registry gives no floor yet, so the total is only reported;
- ``coverage-floor-low`` (info): the total is five points or more above the floor, which could
  be raised.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from .result import Problem, Result, Severity


def suggested_floor(percent: float) -> int:
    """The floor for a measured coverage: rounded down to a multiple of five."""

    return int(math.floor(percent / 5) * 5)


def check_coverage(report: Path, *, product: str, floor: float | None) -> Result:
    result = Result(command="coverage", product=product)
    try:
        totals = json.loads(report.read_text(encoding="utf-8"))["totals"]
        percent = float(totals["percent_covered"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result.problems.append(Problem("coverage-report", f"cannot read the coverage report: {exc}", file=str(report)))
        return result
    result.data.update(
        {
            "percent": round(percent, 2),
            "floor": floor,
            "suggested_floor": suggested_floor(percent),
            "lines": totals.get("covered_lines"),
            "statements": totals.get("num_statements"),
            "branches": totals.get("covered_branches"),
            "branches_total": totals.get("num_branches"),
        }
    )
    if floor is None:
        result.add(
            "coverage-no-floor",
            f"coverage {percent:.1f} %; the registry has no floor for {product} yet "
            f"(suggested coverage.floor: {suggested_floor(percent)})",
            Severity.INFO,
        )
    elif percent < floor:
        result.add("coverage-below-floor", f"coverage {percent:.1f} % is below the floor of {floor} %", Severity.ERROR)
    elif percent - floor >= 5:
        result.add(
            "coverage-floor-low",
            f"coverage {percent:.1f} % is well above the floor of {floor} %; "
            f"coverage.floor could be raised to {suggested_floor(percent)}",
            Severity.INFO,
        )
    return result
