"""License policy for the Python packages a forge installs.

Code in the project is MIT; a dependency must not force a copyleft license on it. The policy:

- a strong copyleft license (GPL, AGPL) that is the only option is an error;
- LGPL and MPL are allowed (they cover the library, not the code that uses it);
- an expression with an alternative (``MIT OR GPL-3.0``) is allowed, because the permissive
  option can be taken;
- a package whose license cannot be read is a warning, or an error with ``strict``;
- ``exceptions`` (``{distribution: reason}``) record packages reviewed by a person.

The license is read from ``License-Expression`` (PEP 639), then the ``License ::`` classifiers,
then a short ``License`` field.
"""

from __future__ import annotations

import importlib.metadata
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .result import Result, Severity

_STRONG = re.compile(r"\bA?GPL\b|General Public License", re.IGNORECASE)
_WEAK = re.compile(r"\bLGPL\b|Lesser General Public|Library General Public", re.IGNORECASE)


@dataclass(frozen=True, order=True)
class PackageLicense:
    name: str
    version: str
    license: str | None
    source: str


def _field(dist: importlib.metadata.Distribution, key: str) -> str | None:
    # ``PackageMetadata.get`` is not in the 3.11 protocol; ``get_all`` is.
    values = dist.metadata.get_all(key) or []
    return str(values[0]) if values else None


def read_license(dist: importlib.metadata.Distribution) -> PackageLicense:
    meta = dist.metadata
    name, version = _field(dist, "Name") or "?", _field(dist, "Version") or "?"
    expression = _field(dist, "License-Expression")
    if expression:
        return PackageLicense(name, version, expression.strip(), "License-Expression")
    classifiers = [
        c.removeprefix("License :: ") for c in meta.get_all("Classifier") or [] if c.startswith("License ::")
    ]
    classifiers = [c for c in classifiers if c != "OSI Approved"]
    if classifiers:
        return PackageLicense(name, version, " OR ".join(classifiers), "classifier")
    field = (_field(dist, "License") or "").strip()
    if field and len(field) <= 100 and "\n" not in field and field.upper() != "UNKNOWN":
        return PackageLicense(name, version, field, "License")
    return PackageLicense(name, version, None, "none")


def is_copyleft_only(license_text: str) -> bool:
    """True when every alternative of the expression is a strong copyleft license."""

    alternatives = re.split(r"\s+OR\s+|\s*/\s*", license_text, flags=re.IGNORECASE)

    def strong(option: str) -> bool:
        return not _WEAK.search(option) and bool(_STRONG.search(option))

    return all(strong(option) for option in alternatives if option.strip())


def check_licenses(
    packages: Iterable[PackageLicense] | None = None,
    *,
    exceptions: Mapping[str, str] | None = None,
    strict: bool = False,
    product: str = "coreforge",
) -> Result:
    result = Result(command="licenses", product=product)
    exceptions = {k.lower(): v for k, v in (exceptions or {}).items()}
    if packages is None:
        packages = [read_license(d) for d in importlib.metadata.distributions()]
    rows = []
    for package in sorted(set(packages)):
        rows.append({"name": package.name, "version": package.version, "license": package.license})
        reason = exceptions.get(package.name.lower())
        if reason is not None:
            result.add("license-exception", f"{package.name}: {reason}", Severity.INFO, ids=[package.name])
            continue
        if package.license is None:
            result.add(
                "license-unknown",
                f"{package.name} {package.version}: no readable license",
                Severity.ERROR if strict else Severity.WARNING,
                ids=[package.name],
            )
        elif is_copyleft_only(package.license):
            result.add(
                "license-copyleft",
                f"{package.name} {package.version}: {package.license} would apply to the code that uses it",
                ids=[package.name],
            )
    result.data["packages"] = rows
    return result
