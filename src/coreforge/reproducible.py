"""Reproducible builds: one source time for every artifact, taken from the commit.

PDF, ZIP and DOCX writers stamp the current time unless ``SOURCE_DATE_EPOCH`` says otherwise
(https://reproducible-builds.org/specs/source-date-epoch/). :func:`source_date_epoch` takes it
from the environment when set, else from the commit's committer time; :func:`reproducible_env`
sets it, with ``TZ=UTC``, for the duration of a build step, and :func:`epoch_datetime` gives the
same instant as an aware UTC ``datetime`` for writers that take one.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path


def source_date_epoch(repo: Path = Path("."), commit: str = "HEAD", environ: Mapping[str, str] | None = None) -> int:
    """``SOURCE_DATE_EPOCH`` if set, else the committer time of ``commit`` in ``repo``."""

    env = os.environ if environ is None else environ
    value = env.get("SOURCE_DATE_EPOCH")
    if value:
        epoch = int(value)
    else:
        out = subprocess.run(
            ["git", "-C", str(repo), "show", "-s", "--format=%ct", commit],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        ).stdout
        epoch = int(out.strip())
    if epoch < 0:
        raise ValueError("SOURCE_DATE_EPOCH must be nonnegative")
    return epoch


def epoch_datetime(epoch: int) -> datetime:
    return datetime.fromtimestamp(epoch, tz=UTC)


@contextmanager
def reproducible_env(epoch: int) -> Iterator[dict[str, str]]:
    """Set ``SOURCE_DATE_EPOCH`` and ``TZ=UTC`` in ``os.environ``; restore them afterwards.

    Yields the variables set, so a caller can also pass them to a subprocess explicitly.
    """

    values = {"SOURCE_DATE_EPOCH": str(epoch), "TZ": "UTC"}
    saved = {key: os.environ.get(key) for key in values}
    os.environ.update(values)
    try:
        yield dict(values)
    finally:
        for key, old in saved.items():
            if old is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old
