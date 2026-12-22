"""Write the CoreForge site (a Quarto website) from the repository.

The site follows the common template of the forge sites (``CF-DEC-017``, DesignForge ``DF-DEC-014``):
six sections in the top bar and the sidebar (Get started, Baseline, Guides, Examples, Reference,
Project), the template's look and page parts, and pages generated from data. The shared parts of
the build come from ``coreforge.sitebuild`` (``CF-DEC-018``).

The two long references stay single files in the repository, where every caller links them:
``sdlc/README.md`` (the SDLC baseline) and ``docs/contract.md`` (the forge contract). The site
cuts them at their headings into short pages (:data:`CUTS`), and a link to a heading of either
file goes to the page that holds it. Around them the build writes:

- Reference > Commands from the ``coreforge`` command's own parser, Workflow inputs from the
  reusable workflows, and Registry from ``sdlc/repos.json``;
- Examples > Callers, every repository of the registry with its tiers and its site;
- the Project pages and Dependencies and versions (``coreforge.projectsite``);
- a page at every address the site had before, which sends the reader to the new page.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Any

from coreforge import projectsite as ps
from coreforge import quartosite as qs
from coreforge import sitebuild as sb
from coreforge.site import Link as LlmsLink
from coreforge.site import llms_txt, robots_txt
from coreforge.sitebuild import demote, header, page_description, slug

REPO = Path(__file__).resolve().parents[1]
DOCS = REPO / "docs"
OUT = REPO / "_docsite"
SITE_URL = "https://cesarcastrocuba.github.io/coreforge/"
OWNER_REPO = "cesarcastrocuba/coreforge"
REPOSITORY = f"https://github.com/{OWNER_REPO}"
RAW = f"https://raw.githubusercontent.com/{OWNER_REPO}/main/"
THEME = "_theme"
LAYER = "coreforge.css"
DESCRIPTION = (
    "CoreForge is the common base of the forges: the SDLC baseline every repository runs, the "
    "registry of repositories and versions, and the stdlib-only coreforge package of shared helpers."
)
SDLC = "sdlc/README.md"
CONTRACT = "docs/contract.md"

PROJECT = ps.Project(
    repo="coreforge",
    title="CoreForge",
    root=REPO,
    package="coreforge",
    stack_page="../get-started/what-is-coreforge.md#tech-stack",
)

ROOT_PAGES = {"README.md": "getting-started.md", "CONTRIBUTING.md": "contributing.md"}
GENERATED = {
    "docs/decisions.md": "project/decisions.qmd",
    "STATUS.md": "project/status.qmd",
    "CHANGELOG.md": "project/changelog.qmd",
    "SECURITY.md": "project/security.qmd",
}


@dataclass(frozen=True)
class Cut:
    """A page cut from the two long references: its site path, title, icon and the headings it
    holds, ``(file, heading)`` in order. A page of one heading takes that heading's text as its
    body; a page of several keeps each heading."""

    path: str
    title: str
    icon: str
    parts: tuple[tuple[str, str], ...]
    lead: str = ""


def _cut(path: str, title: str, icon: str, *parts: tuple[str, str], lead: str = "") -> Cut:
    return Cut(path, title, icon, tuple(parts), lead)


HOW_IT_WORKS = (
    _cut(
        "get-started/tiers.qmd",
        "Tiers and checks",
        "layers",
        (SDLC, "Tiers"),
        (SDLC, "What CoreForge provides"),
    ),
    _cut(
        "get-started/registry-and-stack.qmd",
        "Registry and stack",
        "diagram-3",
        (SDLC, "The repository registry"),
        (SDLC, "The technical stack"),
        (CONTRACT, "Repository registry (`coreforge.repos`)"),
        (CONTRACT, "Technical stack (`coreforge.stack`)"),
    ),
    _cut(
        "get-started/releases-and-pins.qmd",
        "Releases and pins",
        "pin-angle",
        (SDLC, "Release conventions"),
        (CONTRACT, "Pins (`coreforge.pins`)"),
        (CONTRACT, "Versioning"),
    ),
)
SDLC_PAGES = (
    _cut("baseline/repository-settings.qmd", "Repository settings", "sliders", (SDLC, "Repository settings")),
    _cut(
        "baseline/testing.qmd",
        "Testing strategy",
        "clipboard-check",
        (SDLC, "Testing strategy"),
        (SDLC, "Security tests"),
    ),
    _cut(
        "baseline/sites.qmd",
        "Sites",
        "window",
        (SDLC, "Sites: the pull request builds what the deployment builds"),
    ),
    _cut("baseline/content-tier.qmd", "Content tier", "file-earmark-text", (SDLC, "Content tier")),
    _cut(
        "baseline/verified-documentation.qmd",
        "Verified documentation",
        "patch-check",
        (SDLC, "Verified documentation"),
    ),
    _cut(
        "baseline/branches-and-pull-requests.qmd",
        "Branches and pull requests",
        "git",
        (SDLC, "Branches, commits and pull requests"),
    ),
)
PACKAGE_PAGES = (
    _cut(
        "baseline/package/results.qmd",
        "Results and exit codes",
        "check2-square",
        (CONTRACT, "Results, output and exit codes (`coreforge.result`)"),
        (CONTRACT, "The common commands"),
    ),
    _cut(
        "baseline/package/build-info.qmd",
        "Build info and checksums",
        "fingerprint",
        (CONTRACT, "Build metadata (`coreforge.buildinfo`)"),
    ),
    _cut(
        "baseline/package/conventions.qmd",
        "Conventions and reproducible time",
        "rulers",
        (CONTRACT, "Conventions (`coreforge.conventions`)"),
        (CONTRACT, "Reproducible time (`coreforge.reproducible`)"),
    ),
    _cut(
        "baseline/package/pr-reports.qmd",
        "Pull request reports",
        "chat-square-text",
        (CONTRACT, "Pull request reports (`coreforge.prcomment`)"),
    ),
    _cut("baseline/package/licences.qmd", "Licences", "award", (CONTRACT, "Licenses (`coreforge.licenses`)")),
    _cut(
        "baseline/package/sites.qmd",
        "Static sites",
        "globe",
        (CONTRACT, "Static sites (`coreforge.site`, `coreforge.sitecheck`, `coreforge.contrast`)"),
        (CONTRACT, "The common template of the forge sites (`coreforge.quartosite`, `coreforge.projectsite`)"),
        (CONTRACT, "Documentation sites (`coreforge.docsite`)"),
    ),
    _cut(
        "baseline/package/currency.qmd",
        "Documentation currency",
        "calendar-check",
        (CONTRACT, "Documentation currency (`coreforge.currency`)"),
    ),
    _cut(
        "baseline/package/evidence.qmd",
        "Visual evidence",
        "camera",
        (CONTRACT, "Visual evidence (`coreforge.evidence`, extra `evidence`)"),
    ),
    _cut(
        "baseline/package/testing.qmd",
        "Architecture and coverage",
        "diagram-2",
        (CONTRACT, "Testing: architecture and coverage"),
    ),
)
GUIDE_CUTS = (
    _cut(
        "guides/adopt.qmd",
        "Adopt the baseline",
        "box-arrow-in-right",
        (SDLC, "Adopting the baseline in a repository"),
        (CONTRACT, "Adoption"),
    ),
    _cut(
        "guides/blocking.qmd",
        "From report-only to blocking",
        "toggle-on",
        (SDLC, "From report-only to blocking"),
    ),
    _cut("guides/update-a-tool.qmd", "Update a tool version", "arrow-repeat", (SDLC, "Updating a tool version")),
    _cut(
        "guides/from-handbookforge.qmd",
        "Move a caller from HandbookForge",
        "signpost-2",
        (SDLC, "Moving a caller from HandbookForge to CoreForge"),
    ),
)
SUMMARIES = {
    "baseline/repository-settings.qmd": "What repo-settings.sh sets on every repository: merges, rulesets, required checks.",
    "baseline/testing.qmd": "The test types each kind of repository owes, and the security tests.",
    "baseline/sites.qmd": "A pull request builds the site as the deployment does; the deployed site is checked.",
    "baseline/content-tier.qmd": "The checks of the books, the template and the case sites.",
    "baseline/verified-documentation.qmd": "Versions, commands and links that a document repeats are compared with their owner.",
    "baseline/branches-and-pull-requests.qmd": "Branch names, Conventional Commit titles and what a pull request records.",
    "baseline/package/results.qmd": "One result model for every command, and the exit codes 0, 1 and 2.",
    "baseline/package/build-info.qmd": "build-info.json, SHA256SUMS and reproducible archives beside every artifact.",
    "baseline/package/conventions.qmd": "One rule source for branch names, titles and tags; SOURCE_DATE_EPOCH.",
    "baseline/package/pr-reports.qmd": "One pull request comment per report, updated in place.",
    "baseline/package/licences.qmd": "The licences of the installed packages, against an allow list.",
    "baseline/package/sites.qmd": "Site files, the deployed-site check, contrast, and the common template of the sites.",
    "baseline/package/currency.qmd": "Pages that must be reviewed when the files they describe change.",
    "baseline/package/evidence.qmd": "Screenshots of pages and documents, and their comparison.",
    "baseline/package/testing.qmd": "Layer rules for imports, and the coverage floor of each repository.",
}

CUTS = (*HOW_IT_WORKS, *SDLC_PAGES, *PACKAGE_PAGES, *GUIDE_CUTS)
"""Every page cut from the two references. Install takes ``Installing``; the Baseline overview
takes the text before the first heading of each file and ``Rollout``."""
WHOLE = {
    (CONTRACT, "Installing"): "get-started/install.md",
    (SDLC, "Rollout"): "baseline/index.qmd",
}

Page = tuple[str, str, str]
GET_STARTED: list[tuple[str, list[Page]]] = [
    ("", [("getting-started.md", "Overview", "signpost")]),
    (
        "First steps",
        [
            ("get-started/what-is-coreforge.md", "What is CoreForge", "info-circle"),
            ("get-started/install.md", "Install", "download"),
            ("get-started/quickstart.md", "Quickstart", "lightning"),
        ],
    ),
    ("How it works", [(c.path, c.title, c.icon) for c in HOW_IT_WORKS]),
    (
        "Help",
        [
            ("get-started/faq.md", "FAQ", "question-circle"),
            ("get-started/troubleshooting.md", "Troubleshooting", "wrench"),
        ],
    ),
]
GUIDES: list[Page] = [
    *[(c.path, c.title, c.icon) for c in GUIDE_CUTS[:1]],
    ("guides/add-a-repository.md", "Add a repository", "plus-square"),
    *[(c.path, c.title, c.icon) for c in GUIDE_CUTS[1:2]],
    ("guides/release.md", "Release a forge", "rocket"),
    *[(c.path, c.title, c.icon) for c in GUIDE_CUTS[2:]],
]
EXAMPLES: list[Page] = [
    ("examples/index.md", "Overview", "info-circle"),
    ("examples/callers.qmd", "Callers", "people"),
]
REFERENCE: list[Page] = [
    ("reference/commands.qmd", "Commands", "terminal"),
    ("reference/workflow-inputs.qmd", "Workflow inputs", "gear"),
    ("reference/registry.qmd", "Registry", "table"),
    ("reference/python-api.md", "Python API", "code-slash"),
    (ps.DEPENDENCIES, "Dependencies and versions", "diagram-3"),
    ("glossary.md", "Glossary", "alphabet"),
]
GENERATED_PAGES = frozenset(
    {
        *(c.path for c in CUTS),
        "baseline/index.qmd",
        "examples/callers.qmd",
        "reference/commands.qmd",
        "reference/workflow-inputs.qmd",
        "reference/registry.qmd",
        ps.DEPENDENCIES,
        *(
            f"project/{name}.qmd"
            for name in ("status", "roadmap", "releases", "changelog", "decisions", "security", "licences")
        ),
    }
)

SITE = sb.Docs(
    root=REPO,
    repository=REPOSITORY,
    root_pages=ROOT_PAGES,
    generated=GENERATED,
    generated_pages=GENERATED_PAGES,
)


# --------------------------------------------------------------------------- the two references


def headings(source: str) -> list[tuple[int, str, str]]:
    """The ``##`` and ``###`` headings of ``source`` with their text up to the next one:
    ``(level, heading, body)``; the text before the first is ``(1, "", intro)``."""
    text = (REPO / source).read_text(encoding="utf-8")
    found: list[tuple[int, str, list[str]]] = [(1, "", [])]
    fence = ""
    for line in text.splitlines(keepends=True)[1:]:
        match = re.match(r"\s*(`{3,}|~{3,})", line)
        if match:
            fence = "" if fence and line.strip() == fence else (fence or match.group(1))
        heading = None if fence else re.match(r"(#{2,3}) (.+)", line)
        if heading:
            found.append((len(heading.group(1)), heading.group(2).strip(), []))
            continue
        found[-1][2].append(line)
    return [(level, title, "".join(body)) for level, title, body in found]


def section(source: str, heading: str) -> str:
    for _, title, body in headings(source):
        if title == heading:
            return body
    raise KeyError(f"{source}: no heading {heading!r}")


def places() -> dict[tuple[str, str], tuple[str, str]]:
    """``(file, heading id) -> (site page, anchor)`` for every heading the site shows."""
    found: dict[tuple[str, str], tuple[str, str]] = {}
    for cut in CUTS:
        for index, (source, heading) in enumerate(cut.parts):
            # The first part is the page's opening text; the others keep their heading.
            found[(source, slug(heading))] = (cut.path, "" if index == 0 else slug(heading))
    for (source, heading), path in WHOLE.items():
        found[(source, slug(heading))] = (path, slug(heading) if path.endswith(".qmd") else "")
    return found


PLACES = places()
WHOLE_FILE = {SDLC: "baseline/index.qmd", CONTRACT: "baseline/index.qmd"}


def target(path: str, anchor: str) -> tuple[str | None, str] | None:
    """A link to a heading of the two references goes to the page that holds it."""
    if path in WHOLE_FILE:
        return PLACES.get((path, anchor), (WHOLE_FILE[path], ""))
    return None


def rewrite(text: str, source: str, here: str) -> str:
    return SITE.rewrite(text, source, here, target)


# --------------------------------------------------------------------------- page parts


def docs_page(title: str, body: str, source: str, *, raw: str, extra: dict[str, Any] | None = None) -> str:
    """A docs page: the header, the metadata line, the body, the tools."""
    from designforge.quartosite import last_changed, page_meta, page_tools

    meta = page_meta(RAW + source, raw, last_changed(REPO, source))
    tools = page_tools(REPOSITORY, source, title)
    return (
        header(title, page_description(body), **(extra or {}))
        + sb.html_block(meta)
        + "\n"
        + body.strip()
        + "\n\n"
        + sb.html_block(tools)
    )


def cut_page(cut: Cut) -> str:
    chunks = []
    for index, (source, heading) in enumerate(cut.parts):
        body = rewrite(section(source, heading), source, cut.path)
        if index == 0:
            chunks.append(demote(body) if len(cut.parts) == 1 else body)
        else:
            level = "###" if (source, heading) in _SUBSECTIONS else "##"
            chunks.append(f"{level} {heading} {{#{slug(heading)}}}\n{body}")
    source = cut.parts[0][0]
    body = (cut.lead + "\n\n" if cut.lead else "") + "\n".join(chunks)
    raw = "".join(section(s, h) for s, h in cut.parts)
    return docs_page(cut.title, body, source, raw=raw)


_SUBSECTIONS = {
    (s, h)
    for s in (SDLC, CONTRACT)
    for level, h, _ in headings(s)
    if level == 3 and not any(len(c.parts) == 1 and (s, h) in c.parts for c in CUTS)
}


def baseline_index() -> str:
    from designforge.quartosite import cover_hue, shelf, shelf_card

    sdlc_intro = rewrite(headings(SDLC)[0][2], SDLC, "baseline/index.qmd")
    contract_intro = rewrite(headings(CONTRACT)[0][2], CONTRACT, "baseline/index.qmd")
    rollout = rewrite(section(SDLC, "Rollout"), SDLC, "baseline/index.qmd")

    def cards(cuts: Sequence[Cut], kicker: str, offset: int) -> str:
        return shelf(
            shelf_card(
                href=c.path.removeprefix("baseline/").replace(".qmd", ".html"),
                kicker=kicker,
                title=c.title,
                heading=c.title,
                chips=["SDLC baseline" if c.parts[0][0] == SDLC else "coreforge package"],
                text_line=SUMMARIES.get(c.path) or sb.first_sentence(section(*c.parts[0])),
                links=[("Open", c.path.removeprefix("baseline/").replace(".qmd", ".html"))],
                colour=cover_hue(offset + i),
            )
            for i, c in enumerate(cuts)
        )

    return (
        header("Baseline", "The SDLC baseline every repository runs and the coreforge package of shared helpers.")
        + "## The SDLC baseline {#sdlc}\n\n"
        + sdlc_intro.strip()
        + "\n"
        + sb.html_block(cards(SDLC_PAGES, "SDLC", 0))
        + "\n## The coreforge package {#package}\n\n"
        + contract_intro.strip()
        + "\n"
        + sb.html_block(cards(PACKAGE_PAGES, "Package", len(SDLC_PAGES)))
        + "\n## Rollout {#rollout}\n\n"
        + rollout.strip()
        + "\n"
    )


# --------------------------------------------------------------------------- generated reference


def commands_page() -> str:
    from coreforge import cli

    intro = (
        "`coreforge` (or `python -m coreforge`) runs the shared checks of every repository: releases, "
        "pins, the stack, documentation, sites and tests. This page is written from the command's own "
        "argument parser when the site is built, so it matches the release. Most commands print one "
        "`coreforge.result/v1` document with `--json`; the exit codes are on "
        "[Results and exit codes](../baseline/package/results.qmd)."
    )
    return sb.commands_page(cli.build_parser(), "coreforge", intro)


def workflow_inputs(workflow: Path) -> list[tuple[str, str, str, str]]:
    """The ``workflow_call`` inputs of a reusable workflow: ``(name, type, default, description)``."""
    import yaml

    data = yaml.safe_load(workflow.read_text(encoding="utf-8"))
    on = data.get("on") or data.get(True) or {}
    inputs = ((on.get("workflow_call") or {}).get("inputs")) or {}
    rows = []
    for name, spec in inputs.items():
        default = spec.get("default", "")
        shown = json.dumps(default) if isinstance(default, bool) else str(default)
        rows.append((name, str(spec.get("type", "")), shown, " ".join(str(spec.get("description", "")).split())))
    return rows


def workflow_inputs_page() -> str:
    parts = [
        header("Workflow inputs", "The inputs of every reusable workflow, read from the workflows themselves."),
        "A caller sets these under `with:` (see [Adopt the baseline](../guides/adopt.qmd)). The table is "
        "read from the workflow files of this release when the site is built.\n",
    ]
    for workflow in sorted((REPO / ".github" / "workflows").glob("reusable-*.yml")):
        rows = workflow_inputs(workflow)
        parts.append(f"\n## `{workflow.name}` {{#{workflow.stem}}}\n")
        if not rows:
            parts.append("No inputs.\n")
            continue
        parts.append("| Input | Type | Default | What it does |\n| --- | --- | --- | --- |")
        for name, kind, default, text in rows:
            value = f"`{default}`" if default not in ("", "None") else ""
            parts.append(f"| `{name}` | {kind} | {value.replace('|', '\\|')} | {text.replace('|', '\\|')} |")
    return "\n".join(parts) + "\n"


def registry() -> dict[str, Any]:
    data: dict[str, Any] = json.loads((REPO / "sdlc" / "repos.json").read_text(encoding="utf-8"))
    return data


def _kind(value: Any) -> str:
    return {bool: "true/false", int: "number", str: "text", list: "list", dict: "table"}.get(type(value), "value")


def registry_page() -> str:
    data = registry()
    repos = data["repos"]
    parts = [
        header("Registry", "The fields of the repository registry, read from sdlc/repos.json."),
        f"[`sdlc/repos.json`]({SITE.github_url('sdlc/repos.json')}) (schema `{data['schema']}`) lists "
        f"{len(repos)} repositories and the shared stack. The package ships a copy "
        "(`coreforge.repos.packaged_registry`); [Registry and stack](../get-started/registry-and-stack.qmd) "
        "explains how the checks use it.\n",
        "## Top-level fields {#top}\n",
        "| Field | Kind | Holds |\n| --- | --- | --- |",
    ]
    for key, value in data.items():
        size = f"{len(value)} entries" if isinstance(value, (list, dict)) else f"`{value}`"
        parts.append(f"| `{key}` | {_kind(value)} | {size} |")
    fields: dict[str, list[str]] = {}
    for repo in repos:
        for key in repo:
            fields.setdefault(key, []).append(repo["name"])
    parts += [
        "\n## Repository fields {#repository}\n",
        "| Field | Kind | Set by | Example |\n| --- | --- | --- | --- |",
    ]
    for key, names in fields.items():
        example = next(r[key] for r in repos if key in r)
        shown = json.dumps(example, ensure_ascii=False)
        shown = shown if len(shown) <= 60 else shown[:57] + "…"
        who = "every repository" if len(names) == len(repos) else f"{len(names)} repositories"
        parts.append(f"| `{key}` | {_kind(example)} | {who} | `{shown.replace('|', '\\|')}` |")
    stack = data.get("stack", {})
    if isinstance(stack, dict):
        parts += ["\n## Stack {#stack}\n", "| Entry | Value |\n| --- | --- |"]
        for key, value in stack.items():
            shown = json.dumps(value, ensure_ascii=False)
            parts.append(f"| `{key}` | `{shown[:80].replace('|', '\\|')}` |")
    return "\n".join(parts) + "\n"


def callers_page() -> str:
    data = registry()
    repos = data["repos"]
    kinds: dict[str, list[dict[str, Any]]] = {}
    for repo in repos:
        kinds.setdefault(repo["kind"], []).append(repo)
    parts = [
        header("Callers", "Every repository that runs the CoreForge baseline, from the registry."),
        f"The {len(repos)} repositories of the registry, by kind. Each runs the tiers named here, pinned "
        "to a released CoreForge commit; the list is read from `sdlc/repos.json` when the site is built.\n",
    ]
    for kind, items in kinds.items():
        about = data.get("kinds", {}).get(kind, {})
        parts.append(f"\n## {kind.capitalize()} {{#{kind}}}\n\n{about.get('description', '')}.\n")
        parts.append("| Repository | Status | Tiers | Uses | Site |\n| --- | --- | --- | --- | --- |")
        for repo in items:
            tiers = repo.get("tiers") or about.get("tiers") or []
            tiers_text = ", ".join(tiers) if isinstance(tiers, list) else ", ".join(f"{k}" for k in tiers)
            uses = ", ".join(repo.get("uses") or [])
            site = f"[site]({repo['site']})" if repo.get("site") else ""
            name = f"[{repo.get('title', repo['name'])}](https://github.com/{OWNER_REPO.split('/')[0]}/{repo['name']})"
            parts.append(f"| {name} | {repo.get('status', '')} | {tiers_text} | {uses} | {site} |")
    return "\n".join(parts) + "\n"


# --------------------------------------------------------------------------- home


def home_page() -> str:
    from designforge.quartosite import Cover, Door, cover_hue, doors, feature_cards, front_matter, site_hero

    from coreforge import cli

    commands = sum(
        len(a.choices) for a in cli.build_parser()._subparsers._actions if hasattr(a, "choices") and a.choices
    )  # type: ignore[union-attr]
    workflows = len(list((REPO / ".github" / "workflows").glob("reusable-*.yml")))
    repos = len(registry()["repos"])
    top = site_hero(
        pill=f"{repos} repositories · {workflows} reusable workflows",
        title="The common base",
        accent="of the forges.",
        lede="One way of working for every repository: the SDLC baseline, the registry of "
        "repositories and versions, and the shared coreforge package.",
        actions=[("Get started", "getting-started.html"), ("Adopt the baseline", "guides/adopt.html")],
        facts=[(str(repos), "repositories"), (str(workflows), "reusable workflows"), (str(commands), "commands")],
        covers=[
            Cover("Baseline", "Tiers and checks", "hygiene", cover_hue(0)),
            Cover("Registry", "Registry and stack", "repos.json", cover_hue(1)),
            Cover("Package", "Results and exit codes", "coreforge", cover_hue(2)),
        ],
    )
    routes = doors(
        [
            Door(
                "get-started/quickstart.html",
                "Maintainers",
                "Put a repository on the baseline",
                "Call the reusable workflows pinned to a release.",
                "Quickstart",
                "check",
            ),
            Door(
                "baseline/index.html",
                "Forges",
                "Use the shared package",
                "Results, pins, sites and checks every forge shares.",
                "The baseline",
                "layout",
            ),
            Door(
                "examples/callers.html",
                "Readers",
                "See who runs it",
                "Every repository with its tiers and its site.",
                "The callers",
                "people",
            ),
        ]
    )
    band = feature_cards(
        "One base",
        "What CoreForge gives every repository",
        [
            ("shield", "Checks that block", "Hygiene, code, content and pages tiers, the same in every repository."),
            ("pin", "Pinned, never copied", "Callers pin a released commit; stack-sync opens the update PRs."),
            ("editions", "One registry", "Repositories, sites, layers and versions in one file the checks read."),
            ("door", "Standard library only", "The coreforge package needs nothing else. MIT licence."),
        ],
    )
    return "\n".join(
        [
            front_matter("CoreForge", DESCRIPTION, body_classes="portal-home site-portal"),
            sb.html_block(top + routes),
            sb.html_block(band),
        ]
    )


# --------------------------------------------------------------------------- sections and config


def _have(path: str) -> bool:
    return path.endswith(".qmd") or (DOCS / path).is_file() or path in ROOT_PAGES.values()


def _links(pages: Sequence[Page]) -> tuple[qs.Link, ...]:
    return tuple(qs.Link(path, text, icon) for path, text, icon in pages if _have(path))


def sections() -> list[qs.Section]:
    get_started = qs.Section(
        "Get started", "rocket-takeoff", tuple(qs.Group(title, _links(pages)) for title, pages in GET_STARTED)
    )
    baseline = qs.Section(
        "Baseline",
        "shield-check",
        (
            qs.Group("", (qs.Link("baseline/index.qmd", "Overview", "grid-3x3-gap"),)),
            qs.Group("SDLC", tuple(qs.Link(c.path, c.title, c.icon) for c in SDLC_PAGES)),
            qs.Group("Package", tuple(qs.Link(c.path, c.title, c.icon) for c in PACKAGE_PAGES)),
        ),
    )
    guides = qs.Section("Guides", "book", (qs.Group("", _links(GUIDES)),))
    examples = qs.Section("Examples", "collection", (qs.Group("", _links(EXAMPLES)),))
    reference = qs.Section("Reference", "journal-code", (qs.Group("", _links(REFERENCE)),))
    project = qs.project_section(lambda p: p if _have(p) else None)
    return [get_started, baseline, guides, examples, reference, project]


def footer() -> str:
    from designforge.sitechrome import family_footer

    from coreforge import __version__

    fonts = (
        '<a href="https://github.com/rsms/inter/blob/master/LICENSE.txt">Inter OFL</a>, '
        '<a href="https://github.com/JetBrains/JetBrainsMono/blob/master/OFL.txt">JetBrains Mono OFL</a>'
    )
    links = [
        f"CoreForge {escape(__version__)}",
        "Content: CC BY-SA 4.0",
        "Code: MIT",
        f"Fonts: {fonts}",
        f'<a href="{REPOSITORY}">Source</a>',
        f'<a href="{REPOSITORY}/issues">Report an issue</a>',
    ]
    return (
        '<strong class="footer-lead">CoreForge: the common base of the forges.</strong><br>'
        + " · ".join(links)
        + family_footer(SITE_URL)
    )


def site_config(facts: dict[str, Any]) -> str:
    from designforge.quartosite import theme_format, theme_resources
    from designforge.sitechrome import family_menu, source_item

    html = theme_format(THEME, layer_name=LAYER)
    html.update(ps.giscus(PROJECT, facts))
    site = qs.Site(
        title="CoreForge",
        url=SITE_URL,
        description=DESCRIPTION,
        repository=REPOSITORY,
        favicon=f"{THEME}/favicon.svg",
        social_image=f"{THEME}/og-image.png",
        footer=footer(),
        post_render=("chrome.py",),
    )
    config = qs.quarto_config(
        site,
        sections(),
        html=html,
        after=[family_menu(), source_item(REPOSITORY)],
        resources=[*theme_resources(THEME), "robots.txt", "llms.txt", *redirects()],
    )
    return qs.to_yaml(config)


# --------------------------------------------------------------------------- old addresses


def _moved(source: str) -> dict[str, str]:
    """Every heading of ``source`` (its id on the old page) to its new address."""
    moved = {}
    for (file, anchor), (path, new_anchor) in PLACES.items():
        if file == source:
            moved[anchor] = path.replace(".qmd", ".html").replace(".md", ".html") + (
                f"#{new_anchor}" if new_anchor else ""
            )
    return moved


def redirects() -> dict[str, str]:
    """A page at each address of the site before the template (``site.toml``, until 0.25.0)."""
    table: dict[str, tuple[str, dict[str, str]]] = {
        "sdlc.html": ("baseline/index.html", _moved(SDLC)),
        "contract.html": ("baseline/index.html#package", _moved(CONTRACT)),
        "decisions.html": ("project/decisions.html", {}),
        "status.html": ("project/status.html", {}),
        "changelog.html": ("project/changelog.html", {}),
        "contributing.html": ("contributing.html", {}),
        "security.html": ("project/security.html", {}),
    }
    table.pop("contributing.html")  # the same address on the new site
    return sb.redirect_pages(SITE_URL, table)


# --------------------------------------------------------------------------- the build

LAYER_CSS = "/* CoreForge's layer on the template: nothing of its own yet. */\n"
CHROME = sb.chrome_script("docsite.build")
NOT_FOUND = sb.not_found_page("CoreForge")


def _has_hero(html: str) -> bool:
    return "portal-home" not in html


def apply_chrome(site: Path) -> int:
    from designforge.quartosite import apply_chrome as chrome

    return int(chrome(Path(site), hero=_has_hero))


def llms() -> str:
    base = SITE_URL.rstrip("/")

    def link(path: str, text: str) -> LlmsLink:
        return LlmsLink(text, f"{base}/{path.rsplit('.', 1)[0]}.html")

    start = [link(p, t) for _, pages in GET_STARTED for p, t, _ in pages if _have(p)]
    baseline = [link(c.path, c.title) for c in (*SDLC_PAGES, *PACKAGE_PAGES)]
    return llms_txt(
        "CoreForge",
        DESCRIPTION,
        [
            ("Start", start),
            ("Baseline", baseline),
            ("Guides", [link(p, t) for p, t, _ in GUIDES if _have(p)]),
            ("Reference", [link(p, t) for p, t, _ in REFERENCE if _have(p)]),
            ("Optional", [LlmsLink("Source", REPOSITORY)]),
        ],
    )


def build_site(out: Path = OUT, log: Callable[[str], None] = print) -> dict[str, int]:
    from designforge.design import favicon_svg
    from designforge.quartosite import write_theme

    out = Path(out)
    write_theme(out / THEME, layer=LAYER_CSS, layer_name=LAYER, images=[REPO / "assets" / "og-image.png"])
    (out / THEME / "favicon.svg").write_text(favicon_svg(), encoding="utf-8")
    pages: dict[str, str] = {}
    for path, target_path in SITE.pages():
        raw = (REPO / path).read_text(encoding="utf-8")
        title, _, _ = sb.split_sections(raw)
        body = re.sub(r"\A#\s+.+?\n+", "", raw)
        if path == "README.md":
            title = "Overview"
        if target_path == "get-started/install.md":
            body = body.rstrip() + "\n\n## The package {#installing}\n" + section(CONTRACT, "Installing")
        pages[target_path] = docs_page(title or "CoreForge", rewrite(body, path, target_path), path, raw=raw)
    for cut in CUTS:
        pages[cut.path] = cut_page(cut)
    pages["baseline/index.qmd"] = baseline_index()
    pages["examples/callers.qmd"] = callers_page()
    pages["reference/commands.qmd"] = commands_page()
    pages["reference/workflow-inputs.qmd"] = workflow_inputs_page()
    pages["reference/registry.qmd"] = registry_page()
    pages["index.qmd"] = home_page()
    pages["404.qmd"] = NOT_FOUND
    project = {p.relative_to(out).as_posix(): text for p, text in ps.project_pages(PROJECT, out).items()}
    # The decisions are the register's text, so its links are the register's.
    project["project/decisions.qmd"] = rewrite(
        project["project/decisions.qmd"], "docs/decisions.md", "project/decisions.qmd"
    )
    pages.update(project)
    pages.update(redirects())
    pages["_quarto.yml"] = site_config(ps.load_facts(out))
    pages["chrome.py"] = CHROME
    pages["robots.txt"] = robots_txt(SITE_URL)
    pages["llms.txt"] = llms()
    count = sb.write_files(out, pages)
    log(f"Wrote {count} files in {out}")
    return {"pages": count}


def check_site(out: Path = OUT) -> list[str]:
    """Every relative link of the generated pages resolves, and every heading of the two
    references is on a page."""
    problems = sb.check_links(Path(out))
    for source in (SDLC, CONTRACT):
        for _level, heading, _ in headings(source)[1:]:
            if (source, slug(heading)) not in PLACES:
                problems.append(f"{source}: the heading {heading!r} is on no page")
    return problems


def fetch_project(out: Path = OUT) -> dict[str, Any]:
    return dict(ps.fetch_project(PROJECT, out))
