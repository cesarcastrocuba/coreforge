"""Release checks shared by the forges: semantic versions, changelog sections, version sources.

The release workflows of HandbookForge, DocForge and CoreForge all check the same things before
they tag ``vX.Y.Z``: the version is exact, every file that carries it agrees, the changelog has
its section, and the tag does not exist yet. These helpers are those checks, so a workflow calls
``coreforge release-check`` instead of repeating shell.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

from .result import Result

SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$")
_PYPROJECT_VERSION = re.compile(r'^version\s*=\s*"([^"]+)"', re.MULTILINE)
_DUNDER_VERSION = re.compile(r'^__version__\s*=\s*"([^"]+)"', re.MULTILINE)


def is_semver(version: str, *, allow_prerelease: bool = False) -> bool:
    match = SEMVER.fullmatch(version)
    if match is None:
        return False
    return allow_prerelease or match.group(4) is None


def changelog_section(text: str, version: str) -> str | None:
    """The body of ``## [version]`` in a Keep a Changelog file, or ``None`` when absent."""

    lines = text.splitlines()
    heading = f"## [{version}]"
    for start, line in enumerate(lines):
        if line.startswith(heading):
            body: list[str] = []
            for following in lines[start + 1 :]:
                if following.startswith("## ["):
                    break
                body.append(following)
            section = "\n".join(body).strip()
            return section + "\n" if section else None
    return None


def declared_version(path: Path) -> str | None:
    """The version a ``pyproject.toml``, ``__init__.py`` or one-line ``VERSION`` file declares."""

    text = Path(path).read_text(encoding="utf-8")
    if path.name == "pyproject.toml":
        match = _PYPROJECT_VERSION.search(text)
    elif path.suffix == ".py":
        match = _DUNDER_VERSION.search(text)
    else:
        value = text.strip()
        return value or None
    return match.group(1) if match else None


def release_check(
    version: str,
    *,
    root: Path,
    changelog: str = "CHANGELOG.md",
    version_files: Iterable[str] = (),
    existing_tags: Iterable[str] = (),
    product: str = "coreforge",
    tag_prefix: str = "v",
) -> Result:
    """Everything that must hold before ``{tag_prefix}{version}`` is tagged."""

    result = Result(command="release-check", product=product)
    tag = f"{tag_prefix}{version}"
    result.data.update({"version": version, "tag": tag})
    if not is_semver(version):
        result.add("version-invalid", f"{version!r} is not an exact X.Y.Z version")
    for name in version_files:
        path = Path(root) / name
        if not path.is_file():
            result.add("version-file-missing", "not found", file=name)
            continue
        found = declared_version(path)
        if found != version:
            result.add("version-mismatch", f"declares {found!r}, not {version!r}", file=name)
    changelog_path = Path(root) / changelog
    if not changelog_path.is_file():
        result.add("changelog-missing", "not found", file=changelog)
    else:
        notes = changelog_section(changelog_path.read_text(encoding="utf-8"), version)
        if notes is None:
            result.add("changelog-section-missing", f"no non-empty '## [{version}]' section", file=changelog)
        else:
            result.data["notes"] = notes
    if tag in set(existing_tags):
        result.add("tag-exists", f"{tag} already exists; released tags are never moved")
    return result
