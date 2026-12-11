"""``doctor``: check that the tools a forge needs are installed, and report their versions.

Each forge declares its own list of :class:`Requirement` (Quarto for HandbookForge,
LibreOffice for DocForge, ffmpeg for MediaForge...) and calls :func:`run_doctor`. A missing
required tool is an error; a missing optional tool is a warning; a version below ``minimum``
is an error for a required tool. The versions found go to ``result.data["tools"]``, which is
what :mod:`coreforge.buildinfo` records.
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Literal

from .result import Result, Severity

Kind = Literal["binary", "python", "font"]
_VERSION = re.compile(r"(\d+(?:\.\d+)+)")


@dataclass(frozen=True)
class Requirement:
    """One tool a forge needs. ``purpose`` says what it is used for, in a few words."""

    name: str
    purpose: str
    kind: Kind = "binary"
    required: bool = True
    version_args: tuple[str, ...] = ("--version",)
    minimum: str | None = None
    # For a Python requirement: the distribution whose version to report, if it differs from
    # the import name (``yaml`` is imported, ``PyYAML`` is installed).
    distribution: str | None = None


@dataclass(frozen=True)
class Probe:
    """What was found for one requirement."""

    requirement: Requirement
    found: bool
    version: str | None = None
    path: str | None = None
    detail: str = ""


def parse_version(text: str) -> tuple[int, ...] | None:
    """The first dotted number in ``text``, as a tuple, or ``None``."""

    match = _VERSION.search(text)
    return tuple(int(part) for part in match.group(1).split(".")) if match else None


def _version_text(text: str) -> str | None:
    match = _VERSION.search(text)
    return match.group(1) if match else None


Runner = Callable[[list[str]], str]


def _run(argv: list[str]) -> str:
    completed = subprocess.run(argv, capture_output=True, text=True, timeout=30, check=False)
    return (completed.stdout or "") + (completed.stderr or "")


def probe(requirement: Requirement, runner: Runner = _run) -> Probe:
    if requirement.kind == "binary":
        path = shutil.which(requirement.name)
        if path is None:
            return Probe(requirement, False, detail="not on PATH")
        try:
            output = runner([path, *requirement.version_args]) if requirement.version_args else ""
        except (OSError, subprocess.SubprocessError) as exc:
            return Probe(requirement, True, None, path, f"cannot read its version: {exc}")
        return Probe(requirement, True, _version_text(output), path)
    if requirement.kind == "python":
        if importlib.util.find_spec(requirement.name) is None:
            return Probe(requirement, False, detail="Python module not installed")
        dist = requirement.distribution or requirement.name
        try:
            version: str | None = importlib.metadata.version(dist)
        except importlib.metadata.PackageNotFoundError:
            version = None
        return Probe(requirement, True, version)
    if requirement.kind == "font":
        fc_list = shutil.which("fc-list")
        if fc_list is None:
            return Probe(requirement, False, detail="fc-list not available to look for fonts")
        output = runner([fc_list, requirement.name])
        return Probe(requirement, bool(output.strip()), detail="" if output.strip() else "font not installed")
    raise ValueError(f"unknown requirement kind: {requirement.kind}")


def run_doctor(
    product: str,
    requirements: Iterable[Requirement],
    *,
    runner: Runner = _run,
) -> Result:
    """Probe every requirement and return a ``doctor`` result."""

    result = Result(command="doctor", product=product)
    tools: dict[str, dict[str, object]] = {
        "python": {"found": True, "version": sys.version.split()[0], "required": True},
    }
    for requirement in requirements:
        found = probe(requirement, runner)
        tools[requirement.name] = {
            "kind": requirement.kind,
            "found": found.found,
            "version": found.version,
            "required": requirement.required,
            "purpose": requirement.purpose,
        }
        severity = Severity.ERROR if requirement.required else Severity.WARNING
        if not found.found:
            result.add(
                "missing-required" if requirement.required else "missing-optional",
                f"{requirement.name} ({requirement.purpose}): {found.detail}",
                severity,
                ids=[requirement.name],
            )
            continue
        if found.detail:
            result.add(
                "version-unknown", f"{requirement.name}: {found.detail}", Severity.WARNING, ids=[requirement.name]
            )
        if requirement.minimum and found.version:
            have, need = parse_version(found.version), parse_version(requirement.minimum)
            if have is not None and need is not None and have < need:
                result.add(
                    "version-too-old",
                    f"{requirement.name} {found.version} is older than {requirement.minimum}",
                    severity,
                    ids=[requirement.name],
                )
    result.data["tools"] = tools
    return result


def tool_versions(result: Result) -> dict[str, str]:
    """``{name: version}`` for every tool a doctor result found, for build metadata."""

    tools = result.data.get("tools", {})
    return {
        name: str(info["version"]) for name, info in sorted(tools.items()) if info.get("found") and info.get("version")
    }
