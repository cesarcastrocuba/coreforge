"""The project's repository registry: every repository, its kind, its site and its required checks.

One JSON file, ``sdlc/repos.json`` (schema ``coreforge.repos/v1``), lists the repositories of the
project once. ``sdlc/repo-settings.sh`` reads it to know which repositories to configure, which
checks their ``main`` ruleset requires and where CodeQL runs; sites and portals can read it to
link every product. Adding a repository means adding one entry, not editing the script.

What a repository *is* lives here; what a book *publishes* (title of the edition, summary,
releases, reading URL) stays in the hub catalog. A book entry names its catalog slug with
``catalog``, and :func:`check_catalog` checks that both files agree, so neither copies the other.

- ``kinds`` give each kind its default baseline tiers and whether CodeQL runs;
- ``tiers`` map a tier (``hygiene``, ``content``, ``code``) to the check names its jobs report;
- a repository's required checks are its own ``checks`` plus the checks of its tiers;
- ``layers`` order the platform's layers from the base up; a repository's ``layer`` places it, and
  it may only ``use`` repositories of its own layer or a lower one (``coreforge arch-check``);
- ``testing`` names the test types and, per kind, whether each is required or recommended
  (``PLAT-DEC-007``); a repository's ``coverage.floor`` is the line-and-branch coverage its
  tests must keep (``coreforge coverage``);
- ``site_check`` names the pull-request check that builds a repository's site the way its deployment
  builds it (``CF-DEC-015``): an active repository with a ``site`` must name one, and it must be one
  of its required checks (its ``checks`` or a check of its tiers), so the ``main`` ruleset requires it and a site that would fail to deploy fails
  before the merge;
- ``status: pending`` marks a repository that exists but has no CI yet: it gets the settings and
  the rulesets, but no required checks and no CodeQL, so its first pull request is not blocked.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

from .result import Problem, Result

SCHEMA = "coreforge.repos/v1"
DEFAULT_PATH = Path("sdlc/repos.json")
STATUSES = ("active", "pending")
_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


@dataclass(frozen=True)
class Repo:
    name: str
    kind: str
    title: str
    status: str
    site: str | None
    checks: tuple[str, ...]
    tiers: tuple[str, ...]
    codeql: bool
    catalog: str | None = None
    pack: str | None = None
    read_branch: str | None = None
    companion_of: str | None = None
    layer: str | None = None
    uses: tuple[str, ...] = ()
    coverage_floor: float | None = None
    stdlib_only: bool = False
    site_only: tuple[str, ...] = ()
    site_check: str | None = None

    @property
    def code_uses(self) -> tuple[str, ...]:
        """What the repository's code may use: ``uses`` without what only its site build uses."""

        return tuple(used for used in self.uses if used not in self.site_only)

    @property
    def active(self) -> bool:
        return self.status == "active"


@dataclass
class Registry:
    owner: str
    tiers: dict[str, tuple[str, ...]]
    kinds: dict[str, dict[str, Any]]
    repos: list[Repo] = field(default_factory=list)
    layers: tuple[str, ...] = ()
    layer_titles: dict[str, str] = field(default_factory=dict)
    testing: dict[str, Any] = field(default_factory=dict)

    def get(self, name: str) -> Repo:
        for repo in self.repos:
            if repo.name == name:
                return repo
        raise KeyError(name)

    def names(self, kind: str | None = None) -> list[str]:
        return [repo.name for repo in self.repos if kind is None or repo.kind == kind]

    def required_checks(self, name: str) -> list[str]:
        """The checks the ``main`` ruleset requires: none while the repository is pending."""

        repo = self.get(name)
        if not repo.active:
            return []
        checks = list(repo.checks)
        for tier in repo.tiers:
            checks.extend(self.tiers.get(tier, ()))
        return checks

    def codeql(self, name: str) -> bool:
        repo = self.get(name)
        return repo.active and repo.codeql

    def repository(self, name: str) -> str:
        """The repository's address on GitHub."""

        return f"https://github.com/{self.owner}/{self.get(name).name}"

    def companions(self, book: str) -> list[Repo]:
        """Active case sites whose ``companion_of`` names ``book``, in registry order."""

        return [repo for repo in self.repos if repo.active and repo.site and repo.companion_of == book]

    def by_catalog(self, slug: str) -> Repo | None:
        """The book whose ``catalog`` slug is ``slug``."""

        return next((repo for repo in self.repos if repo.catalog == slug), None)

    def layer_rank(self, name: str) -> int | None:
        """The position of a repository's layer from the base (0), or None without a layer."""

        layer = self.get(name).layer
        return self.layers.index(layer) if layer in self.layers else None

    def forges(self) -> list[str]:
        """The names of the forges, which are also the names of their Python packages."""

        return [repo.name for repo in self.repos if repo.kind == "forge"]

    def tests(self, name: str) -> dict[str, str]:
        """Each test type and what the repository's kind asks of it (``required``, ...)."""

        return dict(self.testing.get("kinds", {}).get(self.get(name).kind, {}))

    def sites(self) -> list[Repo]:
        """Active repositories that publish a site, in registry order."""

        return [repo for repo in self.repos if repo.active and repo.site]


def parse_registry(data: Mapping[str, Any]) -> Registry:
    """Build a :class:`Registry`; kind defaults fill in ``tiers`` and ``codeql``."""

    tiers = {name: tuple(checks) for name, checks in data.get("tiers", {}).items()}
    kinds = {name: dict(value) for name, value in data.get("kinds", {}).items()}
    layers = [layer for layer in data.get("layers", []) if isinstance(layer, Mapping)]
    registry = Registry(
        owner=str(data.get("owner", "")),
        tiers=tiers,
        kinds=kinds,
        layers=tuple(str(layer.get("id", "")) for layer in layers),
        layer_titles={str(layer.get("id", "")): str(layer.get("title", "")) for layer in layers},
        testing=dict(data.get("testing", {})),
    )
    for entry in data.get("repos", []):
        kind = kinds.get(entry.get("kind", ""), {})
        coverage = entry.get("coverage") or {}
        registry.repos.append(
            Repo(
                name=entry.get("name", ""),
                kind=entry.get("kind", ""),
                title=entry.get("title", ""),
                status=entry.get("status", "active"),
                site=entry.get("site"),
                checks=tuple(entry.get("checks", ())),
                tiers=tuple(entry.get("tiers", kind.get("tiers", ()))),
                codeql=bool(entry.get("codeql", kind.get("codeql", False))),
                catalog=entry.get("catalog"),
                pack=entry.get("pack"),
                read_branch=entry.get("read_branch"),
                companion_of=entry.get("companion_of"),
                layer=entry.get("layer"),
                uses=tuple(entry.get("uses", ())),
                coverage_floor=coverage.get("floor") if isinstance(coverage, Mapping) else None,
                stdlib_only=bool(entry.get("stdlib_only", False)),
                site_only=tuple(entry.get("site_only", ())),
                site_check=entry.get("site_check"),
            )
        )
    return registry


def load_registry(path: Path | None = None) -> Registry:
    return parse_registry(json.loads((path or DEFAULT_PATH).read_text(encoding="utf-8")))


def packaged_registry() -> Registry:
    """The registry as this CoreForge release shipped it (``coreforge/registry.json``).

    A forge that pins CoreForge reads the sites, case sites and books from here instead of a
    file of its own; ``tests/test_repos.py`` keeps the copy equal to ``sdlc/repos.json``.
    """

    text = resources.files("coreforge").joinpath("registry.json").read_text(encoding="utf-8")
    return parse_registry(json.loads(text))


def check_registry(data: Mapping[str, Any], *, file: str | None = None) -> Result:
    """Check the registry file: schema, unique names, known kinds, tiers and statuses."""

    result = Result(command="repos", product="coreforge")

    def error(code: str, message: str) -> None:
        result.problems.append(Problem(code, message, file=file))

    if data.get("schema") != SCHEMA:
        error("repos-schema", f"schema must be {SCHEMA!r}")
    if not data.get("owner"):
        error("repos-owner", "owner is missing")
    registry = parse_registry(data)
    for kind, value in registry.kinds.items():
        for tier in value.get("tiers", ()):
            if tier not in registry.tiers:
                error("repos-tier-unknown", f"kind {kind}: unknown tier {tier!r}")
    stack = data.get("stack", {})
    known_uses = {"python", "quarto", "uv", *stack.get("forges", {})}
    for group in ("actions", "forges"):
        for name, pin in stack.get(group, {}).items():
            if not (
                isinstance(pin, Mapping)
                and re.fullmatch(r"v\d+(\.\d+)+", str(pin.get("version", "")))
                and re.fullmatch(r"[0-9a-f]{40}", str(pin.get("sha", "")))
            ):
                error("repos-stack-pin", f"stack.{group}.{name}: needs 'version' (vX.Y.Z) and a 40-character 'sha'")
    for name, version in stack.get("tools", {}).items():
        if not (isinstance(version, str) and re.fullmatch(r"\d+(\.\d+)+", version)):
            error("repos-stack-tool", f"stack.tools.{name}: needs a plain version 'X.Y.Z'")
    for entry in data.get("repos", []):
        for item in entry.get("uses", []):
            if item not in known_uses:
                error("repos-uses", f"{entry.get('name')}: 'uses' names {item!r}, not python, quarto, uv or a forge")
    seen: set[str] = set()
    for repo in registry.repos:
        label = repo.name or "(no name)"
        if not _NAME.match(repo.name):
            error("repos-name", f"{label}: not a repository name")
        if repo.name in seen:
            error("repos-duplicate", f"{label}: listed twice")
        seen.add(repo.name)
        if repo.kind not in registry.kinds:
            error("repos-kind-unknown", f"{label}: unknown kind {repo.kind!r}")
        if repo.status not in STATUSES:
            error("repos-status", f"{label}: status must be one of {', '.join(STATUSES)}")
        if not repo.title:
            error("repos-title", f"{label}: title is missing")
        if repo.site is not None and not (repo.site.startswith("https://") and repo.site.endswith("/")):
            error("repos-site", f"{label}: site must be an https URL ending in '/'")
        for tier in repo.tiers:
            if tier not in registry.tiers:
                error("repos-tier-unknown", f"{label}: unknown tier {tier!r}")
        if repo.active and not repo.checks:
            error("repos-checks", f"{label}: an active repository names its own CI checks")
        if repo.active and repo.site and not repo.site_check:
            error(
                "repos-site-check",
                f"{label}: an active repository with a site names the pull-request check that builds it (site_check)",
            )
        tier_checks = [check for tier in repo.tiers for check in registry.tiers.get(tier, ())]
        if repo.site_check and repo.site_check not in (*repo.checks, *tier_checks):
            error("repos-site-check", f"{label}: site_check {repo.site_check!r} is not one of its required checks")
        if repo.site_check and not repo.site:
            error("repos-site-check", f"{label}: site_check without a site")
        if repo.catalog and repo.kind != "book":
            error("repos-catalog", f"{label}: only a book has a catalog slug")
        for field_name, field_value in (
            ("pack", repo.pack),
            ("read_branch", repo.read_branch),
            ("companion_of", repo.companion_of),
        ):
            if field_value is not None and repo.kind != "cases":
                error("repos-cases-field", f"{label}: only a case site has {field_name!r}")
        if repo.companion_of is not None and repo.companion_of not in {
            r.name for r in registry.repos if r.kind == "book"
        }:
            error("repos-companion", f"{label}: companion_of names {repo.companion_of!r}, not a registered book")
    _check_layers_and_testing(registry, error)
    result.data["repos"] = len(registry.repos)
    return result


TEST_LEVELS = ("required", "recommended", "when it draws", "when it publishes a site")


def _check_layers_and_testing(registry: Registry, error: Any) -> None:
    """Layers are known, ``uses`` never points up or round in a circle, test types are known."""

    if len(set(registry.layers)) != len(registry.layers) or "" in registry.layers:
        error("repos-layers", "layers need unique, non-empty ids")
    names = {repo.name for repo in registry.repos}
    for repo in registry.repos:
        if repo.layer is not None and repo.layer not in registry.layers:
            error("repos-layer", f"{repo.name}: unknown layer {repo.layer!r}")
        if repo.kind == "forge" and repo.layer is None and registry.layers:
            error("repos-layer", f"{repo.name}: a forge needs a layer")
        rank = registry.layer_rank(repo.name) if repo.layer in registry.layers else None
        for used in repo.site_only:
            if used not in repo.uses:
                error("repos-site-only", f"{repo.name}: site_only names {used!r}, which is not in its uses")
        for used in repo.code_uses:
            if used not in names or rank is None:
                continue
            used_rank = registry.layer_rank(used)
            if used_rank is not None and used_rank > rank:
                error("repos-layer-upward", f"{repo.name} ({repo.layer}) uses {used}, a higher layer")
        floor = repo.coverage_floor
        if floor is not None and not (isinstance(floor, int | float) and 0 <= floor <= 100):
            error("repos-coverage", f"{repo.name}: coverage.floor must be a number from 0 to 100")
    graph = {repo.name: [used for used in repo.code_uses if used in names] for repo in registry.repos}
    state: dict[str, int] = {}

    def visit(name: str, path: list[str]) -> None:
        state[name] = 1
        for used in graph.get(name, []):
            if state.get(used) == 1:
                error("repos-uses-cycle", "uses go round in a circle: " + " -> ".join([*path, name, used]))
            elif used not in state:
                visit(used, [*path, name])
        state[name] = 2

    for name in graph:
        if name not in state:
            visit(name, [])
    types = registry.testing.get("types", {})
    for kind, levels in registry.testing.get("kinds", {}).items():
        if kind not in registry.kinds:
            error("repos-testing", f"testing.kinds names {kind!r}, not a kind")
        for test, level in dict(levels).items():
            if test not in types:
                error("repos-testing", f"testing.kinds.{kind}: unknown test type {test!r}")
            if level not in TEST_LEVELS:
                error("repos-testing", f"testing.kinds.{kind}.{test}: {level!r} is not one of {', '.join(TEST_LEVELS)}")


def _catalog_repository(book: Mapping[str, Any], owner: str) -> str | None:
    url = str((book.get("latest_release") or {}).get("url", ""))
    match = re.match(rf"https://github\.com/{re.escape(owner)}/([^/]+)/", url)
    return match.group(1) if match else None


def check_catalog(registry: Registry, books: Iterable[Mapping[str, Any]], *, file: str | None = None) -> Result:
    """Check the hub catalog against the registry, so neither drifts from the other.

    Every catalog book must come from a registered ``book`` repository whose ``catalog`` slug is
    the book's slug and whose ``site`` is the book's ``reading_url``; every registry book that
    names a slug must be in the catalog.
    """

    result = Result(command="repos", product="coreforge")
    by_slug = {repo.catalog: repo for repo in registry.repos if repo.catalog}
    listed: set[str] = set()
    for book in books:
        slug = str(book.get("slug", ""))
        listed.add(slug)
        repo = by_slug.get(slug)
        if repo is None:
            result.problems.append(
                Problem("catalog-unregistered", f"{slug}: no registry book names this slug", file=file)
            )
            continue
        source = _catalog_repository(book, registry.owner)
        if source != repo.name:
            result.problems.append(
                Problem("catalog-repository", f"{slug}: released from {source}, registry says {repo.name}", file=file)
            )
        if book.get("reading_url") and book.get("reading_url") != repo.site:
            result.problems.append(
                Problem(
                    "catalog-site", f"{slug}: reading_url {book.get('reading_url')} is not site {repo.site}", file=file
                )
            )
    for slug, repo in by_slug.items():
        if slug not in listed:
            result.problems.append(
                Problem("catalog-missing", f"{repo.name}: catalog slug {slug} is not in the catalog")
            )
    return result
