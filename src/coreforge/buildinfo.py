"""Build metadata and checksums shared by every forge.

``build-info.json`` records what produced a set of artifacts: the product and its version, the
source commit and epoch, the tool versions (from ``doctor``), the lock or pin file and its hash,
and each artifact with its SHA-256 and size. ``SHA256SUMS`` is the same list in the format of
``sha256sum``, so anyone can check a download with standard tools
(``sha256sum -c SHA256SUMS``).

Everything here is deterministic: keys and artifacts are sorted, no wall-clock time is written,
and paths are relative and use ``/``.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .result import Result, Severity

BUILD_INFO_SCHEMA = "coreforge.build-info/v1"
BUILD_INFO_FILE = "build-info.json"
CHECKSUMS_FILE = "SHA256SUMS"
_CHUNK = 1 << 20


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True, order=True)
class Artifact:
    path: str
    sha256: str
    bytes: int

    @classmethod
    def of(cls, root: Path, path: Path) -> Artifact:
        full = path if path.is_absolute() else root / path
        rel = full.relative_to(root).as_posix()
        return cls(rel, sha256_file(full), full.stat().st_size)


@dataclass
class BuildInfo:
    product: str
    version: str
    commit: str | None = None
    source_date_epoch: int | None = None
    tools: dict[str, str] = field(default_factory=dict)
    lock: dict[str, str] | None = None
    artifacts: list[Artifact] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "schema": BUILD_INFO_SCHEMA,
            "product": self.product,
            "version": self.version,
            "commit": self.commit,
            "source_date_epoch": self.source_date_epoch,
            "tools": dict(sorted(self.tools.items())),
            "lock": self.lock,
            "artifacts": [{"path": a.path, "sha256": a.sha256, "bytes": a.bytes} for a in sorted(self.artifacts)],
        }
        if self.extra:
            data["extra"] = self.extra
        return data

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> BuildInfo:
        if data.get("schema") != BUILD_INFO_SCHEMA:
            raise ValueError(f"not a {BUILD_INFO_SCHEMA} document")
        return cls(
            product=str(data["product"]),
            version=str(data["version"]),
            commit=data.get("commit"),
            source_date_epoch=data.get("source_date_epoch"),
            tools=dict(data.get("tools", {})),
            lock=data.get("lock"),
            artifacts=[Artifact(a["path"], a["sha256"], int(a["bytes"])) for a in data.get("artifacts", [])],
            extra=dict(data.get("extra", {})),
        )


def lock_entry(root: Path, path: Path) -> dict[str, str]:
    """``{"file": ..., "sha256": ...}`` for the lock or pin file a build used."""

    full = path if path.is_absolute() else root / path
    return {"file": full.relative_to(root).as_posix(), "sha256": sha256_file(full)}


def collect_artifacts(root: Path, paths: Iterable[Path] | None = None) -> list[Artifact]:
    """Hash the given files, or every file under ``root`` except the metadata files."""

    root = Path(root)
    if paths is None:
        skip = {BUILD_INFO_FILE, CHECKSUMS_FILE}
        paths = [p for p in root.rglob("*") if p.is_file() and p.relative_to(root).as_posix() not in skip]
    return sorted(Artifact.of(root, Path(p)) for p in paths)


def checksums_text(artifacts: Iterable[Artifact]) -> str:
    """The ``sha256sum`` format: ``<hash>  <path>`` per line, sorted by path."""

    return "".join(f"{a.sha256}  {a.path}\n" for a in sorted(artifacts))


def write_build_info(root: Path, info: BuildInfo, *, checksums: bool = True) -> list[Path]:
    """Write ``build-info.json`` (and ``SHA256SUMS``) into ``root``; return the files written."""

    root = Path(root)
    written = [root / BUILD_INFO_FILE]
    written[0].write_text(info.to_json(), encoding="utf-8")
    if checksums:
        target = root / CHECKSUMS_FILE
        target.write_text(checksums_text(info.artifacts), encoding="utf-8")
        written.append(target)
    return written


def parse_checksums(text: str) -> dict[str, str]:
    entries: dict[str, str] = {}
    for number, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        digest, sep, name = raw.partition("  ")
        if not sep or len(digest) != 64 or any(c not in "0123456789abcdefABCDEF" for c in digest):
            raise ValueError(f"line {number}: not '<sha256>  <path>'")
        entries[name.lstrip("*")] = digest
    return entries


def verify_checksums(root: Path, product: str = "coreforge") -> Result:
    """Check every file listed in ``root/SHA256SUMS``. Missing, changed or outside files are errors."""

    root = Path(root)
    result = Result(command="verify-checksums", product=product)
    sums = root / CHECKSUMS_FILE
    if not sums.is_file():
        result.add("checksums-missing", f"{CHECKSUMS_FILE} not found", file=str(sums))
        return result
    try:
        entries = parse_checksums(sums.read_text(encoding="utf-8"))
    except ValueError as exc:
        result.add("checksums-invalid", str(exc), file=CHECKSUMS_FILE)
        return result
    resolved_root = root.resolve()
    for name, digest in sorted(entries.items()):
        target = root / name
        # Input safety (PLAT-DEC-007): a listed path never leads outside the folder it describes.
        if not name or Path(name).is_absolute() or not target.resolve().is_relative_to(resolved_root):
            result.add("checksums-unsafe-path", "the path leaves the folder", file=name)
        elif not target.is_file():
            result.add("artifact-missing", "listed but not found", file=name)
        elif sha256_file(target) != digest:
            result.add("artifact-changed", "SHA-256 does not match", file=name)
    result.data["verified"] = len(entries)
    if not entries:
        result.add("checksums-empty", f"{CHECKSUMS_FILE} lists no file", Severity.WARNING, file=CHECKSUMS_FILE)
    return result
