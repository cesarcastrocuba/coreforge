"""Reproducible builds: one source time for every artifact, taken from the commit.

PDF, ZIP and DOCX writers stamp the current time unless ``SOURCE_DATE_EPOCH`` says otherwise
(https://reproducible-builds.org/specs/source-date-epoch/). :func:`source_date_epoch` takes it
from the environment when set, else from the commit's committer time; :func:`reproducible_env`
sets it, with ``TZ=UTC``, for the duration of a build step, and :func:`epoch_datetime` gives the
same instant as an aware UTC ``datetime`` for writers that take one. :func:`zip_tree` archives a
directory so that the same tree and epoch always give the same bytes.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

# The earliest time a ZIP entry can carry (1980-01-01T00:00:00Z) and the latest year it can hold.
ZIP_EPOCH = 315532800
ZIP_LAST_YEAR = 2107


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


def zip_tree(source: Path, output: Path, epoch: int, compresslevel: int | None = 9) -> None:
    """Archive the regular files under ``source`` into a new ZIP ``output``, reproducibly.

    Entries are in sorted path order, stamped with ``epoch`` (clamped to the ZIP range), mode 0644
    and deflated. Symlinks, an empty tree and an output inside the source are refused; an existing
    ``output`` is never overwritten.
    """

    source = Path(source).resolve()
    output = Path(output).resolve()
    if type(epoch) is not int or epoch < 0:
        raise ValueError("source epoch must be a nonnegative integer")
    if output == source or source in output.parents:
        raise ValueError("archive output must be outside its source tree")
    moment = datetime.fromtimestamp(max(epoch, ZIP_EPOCH), UTC)
    stamp = (min(moment.year, ZIP_LAST_YEAR), moment.month, moment.day, moment.hour, moment.minute, moment.second)
    paths = sorted(source.rglob("*"))
    if any(path.is_symlink() for path in paths):
        raise ValueError("archive inputs must not contain symlinks")
    files = [path for path in paths if path.is_file()]
    if not files:
        raise ValueError("cannot archive an empty source tree")
    with ZipFile(output, "x", compression=ZIP_DEFLATED, compresslevel=compresslevel) as archive:
        for path in files:
            info = ZipInfo(path.relative_to(source).as_posix(), stamp)
            info.compress_type = ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes(), compresslevel=compresslevel)
