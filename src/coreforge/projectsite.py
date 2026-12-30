"""The Project pages of a forge site, and Reference > Dependencies and versions (``CF-DEC-017``).

Every fact on these pages is read from data at build time, never written by hand (the Owner's
rule of 2026-12-20; DocForge ``DOC-DEC-001`` was the pilot):

- from the checkout: the version, ``CHANGELOG.md``, ``docs/decisions.md``, ``SECURITY.md``, the
  "What's next" paragraph of ``STATUS.md`` (the one part written by hand), the licence section of
  ``README.md``, and the installed dependencies with their licences and, for the forges, the
  commit each one is pinned at;
- from the network, gathered by :func:`fetch_project` into ``<site>/project.json``: the releases,
  open pull requests and workflow runs on ``main`` (GitHub API), the platform's computed roadmap
  (``roadmap.json``, Forge Platform ``PLAT-DEC-011``), CoreForge's registry, and the decisions of
  the other registers that name the product.

Without ``project.json`` (offline, or a source that did not answer) a page says what was not
checked in this build and links the source instead; it never shows a stale copy. Only the standard
library is used.
"""

from __future__ import annotations

import json
import os
import posixpath
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from html import escape
from importlib import metadata
from pathlib import Path
from typing import Any

Facts = dict[str, Any]

OWNER = "cesarcastrocuba"
FORGES: Mapping[str, str] = {"coreforge": "CoreForge", "designforge": "DesignForge", "diagramforge": "DiagramForge"}
REGISTERS: Mapping[str, str] = {
    "forge-platform": "Forge Platform",
    "coreforge": "CoreForge",
    "designforge": "DesignForge",
    "diagramforge": "DiagramForge",
    "docforge": "DocForge",
    "mediaforge": "MediaForge",
    "handbookforge": "HandbookForge",
    "handbooks-hub": "Handbook Hub",
}
"""The registers whose rows may name a product, with the name each repository is shown by."""
FACTS = "project.json"
SCHEMA = "coreforge.project/1"
GISCUS_API = "https://giscus.app/api/discussions/categories"
GISCUS_CATEGORY = "Announcements"
DEPENDENCIES = "reference/dependencies.qmd"


@dataclass(frozen=True)
class Project:
    """The product a site presents: its repository, name, package and checkout."""

    repo: str
    """The repository's name under :data:`OWNER` (``docforge``)."""
    title: str
    """The product's name in prose (``DocForge``)."""
    root: Path
    """The repository's checkout."""
    package: str = ""
    """The installed distribution whose dependencies the pages list; empty for none."""
    owner: str = OWNER
    forges: Mapping[str, str] = field(default_factory=lambda: dict(FORGES))
    registers: Mapping[str, str] = field(default_factory=lambda: dict(REGISTERS))
    platform: str = f"https://{OWNER}.github.io/forge-platform/"
    stack_page: str = "../concepts/stack.md"
    """Where Dependencies and versions sends a reader for the tools around the product."""

    @property
    def repository(self) -> str:
        return f"https://github.com/{self.owner}/{self.repo}"

    @property
    def api(self) -> str:
        return f"https://api.github.com/repos/{self.owner}/{self.repo}"

    def raw(self, repo: str, path: str) -> str:
        return f"https://raw.githubusercontent.com/{self.owner}/{repo}/main/{path}"

    @property
    def names(self) -> re.Pattern[str]:
        """How a text names the product: its name or its command."""
        return re.compile(rf"\b{re.escape(self.title)}\b|`{re.escape(self.repo)}")


# --------------------------------------------------------------------------- gathering


def http_get(url: str, token: str | None = None) -> Any:
    """GET a URL; JSON for the GitHub API and ``.json`` files, text otherwise."""
    import urllib.request

    headers = {"User-Agent": "coreforge-site", "Accept": "application/vnd.github+json"}
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)  # noqa: S310 - fixed https URLs
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        body = response.read().decode("utf-8")
        kind = response.headers.get("Content-Type", "")
    return json.loads(body) if "json" in kind or url.endswith(".json") or url.startswith("https://api.") else body


def _stamp(now: datetime | None = None) -> str:
    return (now or datetime.now(UTC)).strftime("%Y-%m-%d %H:%M UTC")


def fetch_project(
    project: Project,
    out: Path,
    fetch: Callable[..., Any] = http_get,
    token: str | None = None,
    now: datetime | None = None,
    log: Callable[[str], None] = print,
) -> Facts:
    """Gather the network facts into ``<out>/project.json``. A source that fails is left out and
    named under ``missing``, so its page says so instead of failing the build."""
    token = token if token is not None else os.environ.get("GITHUB_TOKEN")
    facts: Facts = {"schema": SCHEMA, "gathered": _stamp(now), "missing": []}

    def get(key: str, url: str) -> Any:
        try:
            return fetch(url, token)
        except Exception as error:  # noqa: BLE001 - any failure leaves the fact out
            facts["missing"].append(f"{key}: {type(error).__name__}")
            log(f"not gathered: {key} ({url}): {error}")
            return None

    repo = get("repository", project.api)
    if repo is not None:
        # Reactions and comments (giscus) need the repository's Discussions.
        facts["discussions"] = bool(repo.get("has_discussions"))
        if facts["discussions"]:
            # The ids giscus needs; Quarto would ask for them at render time and fail the build when
            # the giscus app is not installed yet, so they are looked up here and left out on failure.
            found = get("giscus", f"{GISCUS_API}?repo={project.owner}/{project.repo}")
            categories = (found or {}).get("categories", [])
            category = next((c for c in categories if c.get("name") == GISCUS_CATEGORY), None)
            if found and found.get("repositoryId") and category:
                facts["giscus"] = {"repo-id": found["repositoryId"], "category-id": category["id"]}
    releases = get("releases", f"{project.api}/releases?per_page=100")
    if releases is not None:
        facts["releases"] = [
            {
                "tag": r["tag_name"],
                "name": r.get("name") or r["tag_name"],
                "date": (r.get("published_at") or "")[:10],
                "url": r["html_url"],
                "notes": r.get("body") or "",
                "prerelease": bool(r.get("prerelease")),
            }
            for r in releases
            if not r.get("draft")
        ]
        if facts["releases"]:
            latest = facts["releases"][0]["tag"]
            compare = get("compare", f"{project.api}/compare/{latest}...main")
            if compare is not None:
                facts["since_release"] = {"tag": latest, "commits": int(compare.get("ahead_by", 0))}
    pulls = get("pulls", f"{project.api}/pulls?state=open&per_page=100")
    if pulls is not None:
        facts["pulls"] = [
            {"number": p["number"], "title": p["title"], "url": p["html_url"], "draft": bool(p.get("draft"))}
            for p in pulls
        ]
    runs = get("runs", f"{project.api}/actions/runs?branch=main&per_page=100")
    if runs is not None:
        latest_runs: dict[str, dict[str, Any]] = {}
        for run in runs.get("workflow_runs", []):
            # Only the repository's own workflows (not GitHub's dynamic ones), as run on main.
            if (
                run.get("event") == "pull_request"
                or run.get("status") != "completed"
                or not str(run.get("path", "")).startswith(".github/workflows/")
            ):
                continue
            latest_runs.setdefault(
                run["name"],
                {
                    "workflow": run["name"],
                    "conclusion": run.get("conclusion") or "",
                    "date": (run.get("updated_at") or "")[:10],
                    "url": run["html_url"],
                },
            )
        facts["runs"] = sorted(latest_runs.values(), key=lambda r: str(r["workflow"]).lower())
    roadmap = get("roadmap", project.platform + "roadmap.json")
    if roadmap is not None:
        facts["roadmap"] = roadmap
    registry = get("registry", project.raw("coreforge", "sdlc/repos.json"))
    if registry is not None:
        facts["registry"] = _registry_facts(project, registry)
    decisions: dict[str, list[dict[str, str]]] = {}
    for name in project.registers:
        if name == project.repo:
            continue
        text = get(f"decisions {name}", project.raw(name, "docs/decisions.md"))
        if text is not None:
            decisions[name] = mentions(project, text)
    facts["decisions"] = decisions
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / FACTS).write_text(json.dumps(facts, indent=2) + "\n", encoding="utf-8")
    log(f"Wrote {out / FACTS} ({len(facts['missing'])} sources missing)")
    return facts


def _registry_facts(project: Project, registry: Mapping[str, Any]) -> Facts:
    return {
        "forges": (registry.get("stack") or {}).get("forges") or {},
        "used_by": [
            {"name": r["name"], "title": r.get("title") or r["name"], "site": r.get("site") or ""}
            for r in registry.get("repos", [])
            if project.repo in (r.get("uses") or [])
        ],
    }


def load_facts(out: Path) -> Facts:
    """The facts :func:`fetch_project` gathered, or none."""
    path = Path(out) / FACTS
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) and data.get("schema") == SCHEMA else {}


def table_rows(text: str) -> list[list[str]]:
    """The cells of each Markdown table row, header separator rows left out."""
    rows = []
    for line in text.splitlines():
        if not line.startswith("|") or re.match(r"^\|\s*:?-{3,}", line):
            continue
        rows.append([c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))])
    return rows


def first_sentence(text: str, limit: int = 260) -> str:
    sentence = re.split(r"(?<=[.;])\s", text, maxsplit=1)[0]
    if len(sentence) > limit:
        sentence = sentence[: limit - 1].rsplit(" ", 1)[0] + "…"
    return sentence


def mentions(project: Project, register: str) -> list[dict[str, str]]:
    """The decisions of a register whose text names the product: id, status and first sentence."""
    found = []
    for cells in table_rows(register):
        if len(cells) < 3 or not re.fullmatch(r"[A-Z]+-DEC-\d+", cells[0]):
            continue
        if not project.names.search(" ".join(cells[2:])):
            continue
        body = re.sub(r"^(Owner (decision|request|approval)[^:]*|Rule of [^:]+): ", "", cells[2])
        found.append({"id": cells[0], "status": cells[1], "summary": first_sentence(body)})
    return found


# --------------------------------------------------------------------------- local facts


def version(project: Project) -> str:
    """The version in ``pyproject.toml``."""
    path = project.root / "pyproject.toml"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    return match.group(1) if match else "unknown"


def _requirement_name(requirement: str) -> str | None:
    if re.search(r"extra\s*==", requirement):
        return None
    match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", requirement)
    return match.group(1) if match else None


def normal(name: str) -> str:
    """A distribution name in its normal form (PEP 503)."""
    return re.sub(r"[-_.]+", "-", name).lower()


def licence_of(dist: metadata.Distribution) -> str:
    """A distribution's licence: its SPDX expression, classifiers, short text or licence file."""
    meta = dist.metadata
    expression = meta.get("License-Expression")
    if expression:
        return str(expression)
    classifiers = [c.split(" :: ")[-1] for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    classifiers = [c for c in classifiers if c != "OSI Approved"]
    if classifiers:
        return ", ".join(sorted(set(classifiers)))
    text = str(meta.get("License") or "").strip()
    if text and len(text) <= 60 and "\n" not in text:
        return text
    for name in meta.get_all("License-File") or []:
        body = dist.read_text(f"licenses/{name}") or dist.read_text(name) or ""
        first = next((line.strip() for line in body.splitlines() if line.strip()), "")
        if re.fullmatch(r"(The )?[A-Z][\w .-]*Licen[sc]e( 2\.0| Version 2\.0)?", first):
            return first.removeprefix("The ")
    return "not stated in its metadata"


def pinned_commit(dist: metadata.Distribution) -> str | None:
    """The commit a dependency installed from Git is pinned at (PEP 610 ``direct_url.json``)."""
    raw = dist.read_text("direct_url.json")
    if not raw:
        return None
    commit = (json.loads(raw).get("vcs_info") or {}).get("commit_id")
    return str(commit) if commit else None


def dependencies(root: str) -> list[dict[str, Any]]:
    """The installed runtime dependencies of a distribution, direct ones first, each with its
    version, licence and, for one installed from Git, the commit it is pinned at. Optional extras
    are left out."""
    if not root:
        return []
    try:
        top = metadata.distribution(root)
    except metadata.PackageNotFoundError:
        return []
    direct = [n for n in (_requirement_name(r) for r in top.requires or []) if n]
    seen: dict[str, dict[str, Any]] = {}
    queue = [(n, True, root) for n in direct]
    while queue:
        name, is_direct, parent = queue.pop(0)
        key = normal(name)
        if key in seen:
            continue
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue
        seen[key] = {
            "name": dist.metadata["Name"],
            "version": dist.version,
            "licence": licence_of(dist),
            "direct": is_direct,
            "commit": pinned_commit(dist),
            "via": parent,
        }
        for requirement in dist.requires or []:
            child = _requirement_name(requirement)
            if child:
                queue.append((child, False, dist.metadata["Name"]))
    return sorted(seen.values(), key=lambda d: (not d["direct"], str(d["name"]).lower()))


def _registry_fallback(project: Project) -> Facts:
    """The registry packaged with this CoreForge, when the live one was not gathered."""
    from importlib.resources import files

    try:
        data = json.loads(files("coreforge").joinpath("registry.json").read_text(encoding="utf-8"))
    except FileNotFoundError, ValueError:
        return {}
    return {**_registry_facts(project, data), "packaged": True}


def whats_next(project: Project) -> str:
    """The hand-written paragraph of ``STATUS.md``."""
    path = project.root / "STATUS.md"
    if not path.is_file():
        return ""
    match = re.search(r"^## What's next\s*\n(.*?)(?=^## |\Z)", path.read_text(encoding="utf-8"), re.S | re.M)
    return match.group(1).strip() if match else ""


# --------------------------------------------------------------------------- pages


def header(title: str, description: str) -> str:
    """A page's YAML header (JSON values are YAML)."""
    return f"---\ntitle: {json.dumps(title, ensure_ascii=False)}\ndescription: {json.dumps(description, ensure_ascii=False)}\n---\n\n"


def cell(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def described(lead: str) -> str:
    """A Project page opens with a Description heading over its lead sentence, as the platform's
    pages do (forge-platform site review, 2026-12-29)."""
    return f"## Description {{#description}}\n\n{lead}\n"


def inline(text: str) -> str:
    """A Markdown cell as HTML: code spans, bold and links; everything else escaped. A newline would
    end Pandoc's raw block, so there is none."""
    out = escape(" ".join(str(text).split()), quote=False)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"&lt;(https://[^&\s]+)&gt;", r'<a href="\1">\1</a>', out)
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', out)


def html_block(block: str) -> str:
    """Raw HTML for a Quarto page."""
    return "\n```{=html}\n" + block + "\n```\n"


def release_summary(body: str, limit: int = 160) -> str:
    """The first paragraph or bullet of release notes, without headings, as one plain line (the
    platform's *What changed*, forge-platform ``build_pages.release_summary``)."""
    item: list[str] = []
    for line in body.splitlines():
        text = line.strip()
        if item and (not text or text.startswith(("#", "- ", "* ", "|"))):
            break
        if not text or text.startswith(("#", "<!--", "|", "---")):
            continue
        item.append(re.sub(r"^[-*] ", "", text))
    text = " ".join(item)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text).replace("**", "")
    # GitHub's generated notes: "fix: what changed by @someone in https://…/pull/3".
    text = re.sub(r"\s+by @\S+ in https?://\S+", "", text)
    text = re.sub(r"^[a-z]+(?:\([^)]*\))?!?:\s+", "", text)
    text = text[:1].upper() + text[1:]
    if len(text) > limit:
        cut = text[: limit - 1].rsplit(" ", 1)[0].rstrip(",;:( ")
        if cut.count("`") % 2:
            cut = cut[: cut.rfind("`")].rstrip(",;:( ")
        text = cut + "…"
    return text


def _preamble_end(text: str) -> int:
    """Where a decision's preamble ("Owner approval <date> (card "…: …"), …: ") ends: the first
    colon outside parentheses and quotes, or 0 when the text has no such preamble."""
    if not re.match(r"(Owner|Rule of)\b", text):
        return 0
    depth, quoted = 0, False
    for index, char in enumerate(text[:900]):
        if char in '"“”':
            quoted = not quoted if char == '"' else char == "“"
        elif quoted:
            continue
        elif char == "(":
            depth += 1
        elif char == ")":
            depth = max(0, depth - 1)
        elif char == ":" and depth == 0 and text[index + 1 : index + 2] == " ":
            return index + 2
    return 0


def _decision_first(text: str) -> str:
    """A decision's first sentence without its "Owner decision <date> (...)" preamble."""
    text = text.strip()
    body = text[_preamble_end(text) :]
    body = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", body).replace("**", "")
    first = body.partition(". ")[0].rstrip(".")
    return first_sentence(first[:1].upper() + first[1:] + ".", 220)


def decision_rows(register: str, groups: Mapping[str, str] | None = None, label: str = "Status") -> str:
    """A register's table as rows that open (id, date, status, first sentence; the whole decision
    and its rationale inside), newest first, with status chips that filter them. ``groups`` maps a
    decision id to its own group instead (the platform's topics, ``Other`` when a row has none);
    ``label`` names that column."""
    rows: list[str] = []
    counts: dict[str, int] = {}
    for cells in table_rows(register):
        if len(cells) < 3 or not re.fullmatch(r"[A-Z]+-DEC-\d+", cells[0]):
            continue
        ident, status, text = cells[0], cells[1], cells[2]
        rationale = cells[3] if len(cells) > 3 else ""
        kind = (
            str(groups.get(ident, "Other"))
            if groups is not None
            else re.split(r"[ (]", status, maxsplit=1)[0] or "Other"
        )
        counts[kind] = counts.get(kind, 0) + 1
        day = re.search(r"\d{4}-\d{2}-\d{2}", text)
        why = f"<p><strong>Why:</strong> {inline(rationale)}</p>" if rationale else ""
        rows.append(
            f'<details class="site-dec-row" id="{ident.lower()}" data-filter-value="{escape(kind)}"><summary>'
            f'<span class="site-dec-id">{escape(ident)}</span><span class="site-dec-day">{day.group(0) if day else "—"}</span>'
            f'<span class="site-dec-status">{escape(kind)}</span><span class="site-dec-text">{inline(_decision_first(text))}</span>'
            f'</summary><div class="site-dec-body"><p><strong>{inline(status)}.</strong> {inline(text)}</p>{why}</div></details>'
        )
    if not rows:
        return ""
    rows.reverse()
    chips = (
        f'<button type="button" class="site-chip" data-site-filter="" aria-pressed="true">All · {len(rows)}</button>'
    )
    chips += "".join(
        f'<button type="button" class="site-chip" data-site-filter="{escape(name)}" aria-pressed="false">'
        f"{escape(name)} · {count}</button>"
        for name, count in sorted(counts.items())
    )
    head = (
        '<div class="site-dec-head" aria-hidden="true"><span>Id</span><span>Date</span>'
        f"<span>{escape(label)}</span><span>Decision</span></div>"
    )
    return html_block(
        f'<div data-site-filter-scope><div class="site-filter">{chips}</div>'
        f'<div class="site-dec-table">{head}{"".join(rows)}</div></div>'
    )


def gathered(facts: Facts, key: str, source: str) -> str:
    """The line under a page's facts: when they were gathered, or that they were not."""
    if key in facts:
        return f"\n*Gathered from {source} on {facts['gathered']}, at the site's last build.*\n"
    return (
        f"\n::: {{.callout-note}}\nNot checked in this build: {source} did not answer when the site was "
        "built. The next build (every six hours) tries again.\n:::\n"
    )


def demote(markdown: str, top: int = 3) -> str:
    """Shift the headings of ``markdown`` so its highest one becomes ``top``: no level skipped
    under the page's own headings."""
    levels = [len(m) for m in re.findall(r"^(#{1,6}) ", markdown, flags=re.M)]
    if not levels:
        return markdown
    shift = top - min(levels)
    return re.sub(r"^(#{1,6}) ", lambda m: "#" * max(1, min(6, len(m.group(1)) + shift)) + " ", markdown, flags=re.M)


def absolute_links(project: Project, markdown: str, repo: str, folder: str = "docs") -> str:
    """Relative links of text read from a repository (a register in ``docs/``, release notes at
    the root) point into that repository on GitHub, so the site has no broken link."""

    def fix(match: re.Match[str]) -> str:
        label, href = match.group(1), match.group(2)
        if re.match(r"^[a-z][a-z0-9+.-]*:", href) or href.startswith("#"):
            return match.group(0)
        path = posixpath.normpath(posixpath.join(folder, href))
        return f"[{label}](https://github.com/{project.owner}/{repo}/blob/main/{path})"

    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", fix, markdown)


def site_links(markdown: str, site: str) -> str:
    """Relative links of text published by another site (a row of the platform's roadmap names
    ``testing.md``) point to that site's page, so this site has no broken link."""

    def fix(match: re.Match[str]) -> str:
        label, href = match.group(1), match.group(2)
        if re.match(r"^[a-z][a-z0-9+.-]*:", href) or href.startswith("#"):
            return match.group(0)
        path, _, anchor = href.partition("#")
        path = re.sub(r"\.(md|qmd)$", ".html", posixpath.normpath(path))
        return f"[{label}]({site}{path}{'#' + anchor if anchor else ''})"

    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", fix, markdown)


def _belongs(project: Project, row: Mapping[str, Any]) -> bool:
    pattern = rf"\b{re.escape(project.title)}\b|\bevery forge\b|\bevery repository\b"
    return bool(re.search(pattern, str(row.get("repositories", ""))))


def roadmap_page(project: Project, facts: Facts) -> str:
    name, platform = project.title, project.platform
    page = header(
        "Roadmap",
        f"The work planned for {name}: its rows of the platform's roadmap, with the state "
        "computed from releases and pull requests, and what comes next.",
    )
    page += described(
        f"{name}'s work is planned on the [platform's roadmap]({platform}roadmap.html), which "
        "spans every repository. Each row's state is computed from releases, pull requests and pins "
        f"at every build (forge-platform `PLAT-DEC-011`); the rows that touch {name} are below."
    )
    rows = [r for r in (facts.get("roadmap") or {}).get("rows", []) if _belongs(project, r)]
    if rows:
        page += roadmap_board(rows, platform)
    elif "roadmap" in facts:
        page += f"\nNo row of the platform's roadmap names {name} today.\n"
    page += gathered(facts, "roadmap", "the platform's roadmap.json")
    nxt = whats_next(project)
    if nxt:
        page += "\n## What's next\n\n" + nxt + "\n"
    return page


def roadmap_board(
    rows: list[Mapping[str, Any]],
    platform: str,
    shown: int = 8,
    *,
    headings: bool = True,
    state_label: str = "State",
) -> str:
    """The platform's roadmap look: the work in progress, blocked or planned as cards, each with its
    state inside (and a progress bar when a row says how many of its conditions are ``met`` of its
    ``total``), then what is done as a table, newest first. With ``headings`` the two parts are
    sections *Open work* and *Done*; without, raw blocks for a page that has its own heading (the
    platform's Roadmap), the done table under a *Done* eyebrow."""
    columns = ""
    for column in ("In progress", "Blocked", "Planned"):
        mine = [r for r in rows if r.get("column") == column]
        if not mine:
            continue
        cards = "".join(
            f'<article class="site-card site-task"><h3>{inline(site_links(str(r["work"]), platform))}</h3>'
            f'<p class="site-note">{inline(r.get("repositories", ""))}</p>'
            f"{_progress(r)}"
            f"<details><summary>{escape(state_label)}</summary><p>{inline(r.get('state', ''))}</p></details></article>"
            for r in mine
        )
        key = column.lower().replace(" ", "-")
        columns += (
            f'<section class="site-col site-col-{key}"><header><b>{escape(column)}</b><span>{len(mine)}</span></header>'
            f"{cards}</section>"
        )
    board = f'<div class="site-board">{columns}</div>' if columns else ""
    page = (f"\n## Open work {{#open}}\n{html_block(board)}" if headings else html_block(board)) if board else ""
    done = sorted((r for r in rows if r.get("column") == "Done"), key=lambda r: str(r.get("day") or ""), reverse=True)
    if done:

        def table(entries: list[Mapping[str, Any]]) -> str:
            body = "".join(
                f"<tr><td>{escape(str(r.get('day') or '—'))}</td><td><details><summary>"
                f"{inline(site_links(str(r['work']), platform))}</summary><p>{inline(r.get('state', ''))}</p></details></td>"
                f"<td>{inline(r.get('repositories', ''))}</td></tr>"
                for r in entries
            )
            return (
                '<table class="site-done"><thead><tr><th>Done</th><th>Work</th><th>Repositories</th></tr></thead>'
                f"<tbody>{body}</tbody></table>"
            )

        block = table(done[:shown])
        if len(done) > shown:
            block += (
                f'<details class="site-more"><summary>Show the other {len(done) - shown} done rows</summary>'
                f"{table(done[shown:])}</details>"
            )
        if headings:
            page += f"\n## Done {{#done}}\n{html_block(block)}"
        else:
            page += html_block(
                f'<div class="site-board-wrap"><p class="site-eyebrow">Done · {len(done)}</p>{block}</div>'
            )
    return page


def _progress(row: Mapping[str, Any]) -> str:
    """A card's progress bar, when its row counts its conditions (``met`` of ``total``)."""
    met, total = row.get("met"), row.get("total")
    if not isinstance(met, int) or not isinstance(total, int) or total <= 0:
        return ""
    share = round(100 * met / total)
    return (
        f'<div class="site-bar" role="img" aria-label="{met} of {total} conditions met"><span style="width:{share}%"></span></div>'
        f'<p class="site-bar-text">{met} of {total} done</p>'
    )


def releases_page(project: Project, facts: Facts) -> str:
    page = header(
        "Releases", f"Every {project.title} release: version, date and notes, read from GitHub at each build."
    )
    page += described(
        f"Every {project.title} release: version, date and what changed, read from GitHub at each build. "
        f"Each release is a Git tag with its notes; callers pin {project.title} by the tag's commit."
    )
    releases = facts.get("releases") or []
    if releases:
        page += "\n## Releases {#releases}\n\n| Version | Date | What changed |\n|---|---|---|\n"
        for release in releases:
            summary = release_summary(release["notes"]) if release["notes"] else ""
            day = release["date"].replace("-", "\u2011")  # non-breaking hyphens: the date stays on one line
            page += f"| [{cell(release['tag'])}]({release['url']}) | {day} | {cell(summary)} |\n"
        page += (
            f"\nThe whole notes of each release are on the [Changelog](changelog.qmd) and "
            f"[on GitHub]({project.repository}/releases).\n"
        )
    page += gathered(facts, "releases", "GitHub's releases")
    return page


def _conclusion(text: str) -> str:
    names = {
        "success": "passing",
        "failure": "failing",
        "cancelled": "cancelled",
        "skipped": "skipped",
        "timed_out": "timed out",
    }
    return names.get(text, text or "unknown")


def _light(conclusion: str) -> str:
    return {"success": "ok", "failure": "fail", "timed_out": "fail"}.get(conclusion, "other")


def status_page(project: Project, facts: Facts, deps: list[dict[str, Any]] | None = None) -> str:
    page = header(
        "Status",
        f"Where {project.title} stands now: version, latest release, the checks on main, open pull "
        "requests and the forges it pins, gathered at each build.",
    )
    releases = facts.get("releases") or []
    since = facts.get("since_release")
    page += described(
        f"Where {project.title} stands now: version, latest release, the health of its workflows on "
        "`main`, open pull requests and the forges it pins, gathered at each build."
    )
    page += "\n## At a glance\n\n| Fact | Value |\n|---|---|\n"
    page += f"| Version in `main` | {version(project)} |\n"
    if releases:
        latest = releases[0]
        page += f"| Latest release | [{latest['tag']}]({latest['url']}), {latest['date']} |\n"
    if since:
        page += f"| Commits on `main` since {since['tag']} | {since['commits']} |\n"
    if "pulls" in facts:
        page += f"| Open pull requests | {len(facts['pulls'])} |\n"
    page += gathered(facts, "releases", "GitHub")
    page += "\n## Health {#health}\n\n"
    if facts.get("runs"):
        page += "The latest finished run of each workflow on `main`.\n"
        lights = "".join(
            f'<li><span class="site-dot site-dot-{_light(r["conclusion"])}" aria-hidden="true"></span>'
            f'<a href="{escape(str(r["url"]))}">{escape(str(r["workflow"]))}</a> {_conclusion(r["conclusion"])}'
            f"<span>{escape(str(r['date']))}</span></li>"
            for r in facts["runs"]
        )
        page += html_block(f'<ul class="site-health">{lights}</ul>')
    page += gathered(facts, "runs", "GitHub Actions")
    page += "\n## Open pull requests\n\n"
    if facts.get("pulls"):
        page += "".join(
            f"- [#{p['number']}]({p['url']}) {escape(p['title'])}{' (draft)' if p['draft'] else ''}\n"
            for p in facts["pulls"]
        )
    elif "pulls" in facts:
        page += "None.\n"
    page += gathered(facts, "pulls", "GitHub")
    page += "\n## Forges it pins\n\n" + forges_table(project, facts, deps)
    nxt = whats_next(project)
    if nxt:
        page += "\n## What's next\n\n" + nxt + "\n"
    return page


def _release(text: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", text)[:3]) or (0,)


def forges_table(project: Project, facts: Facts, deps: list[dict[str, Any]] | None = None) -> str:
    """Each forge the product pins: the commit installed, the release it is, the registry's latest."""
    deps = dependencies(project.package) if deps is None else deps
    registry = facts.get("registry") or _registry_fallback(project)
    forges = registry.get("forges") or {}
    rows = ""
    for dep in deps:
        key = normal(dep["name"])
        if key not in project.forges:
            continue
        commit = dep.get("commit") or ""
        latest = {} if registry.get("packaged") else (forges.get(key) or {})
        state = f"v{dep['version']}"
        if commit and commit == latest.get("sha"):
            state += ", the latest release"
        elif _release(latest.get("version", "")) > _release(dep["version"]):
            state += f"; newer release: {latest['version']}"
        link = (
            f"[`{commit[:7]}`](https://github.com/{project.owner}/{key}/commit/{commit})" if commit else "not from Git"
        )
        rows += f"| [{project.forges[key]}](https://github.com/{project.owner}/{key}) | {link} | {state} |\n"
    if not rows:
        return "No forge is installed in this build.\n"
    source = (
        "the latest releases were not checked in this build"
        if registry.get("packaged")
        else "latest releases from the CoreForge registry"
    )
    return (
        "| Forge | Pinned commit | Release |\n|---|---|---|\n"
        + rows
        + f"\n*Pins read from the installed packages; {source}. "
        "CoreForge's `stack-sync` opens the pull request that moves a pin (`CF-DEC-016`).*\n"
    )


def changelog_page(project: Project, facts: Facts) -> str:
    page = header(
        "Changelog", f"What changed in {project.title}: the changes not released yet, then the notes of each release."
    )
    page += (
        described(
            f"What changed in {project.title}: the changes not released yet, then the notes of each release, "
            "newest first. The short list of releases is on [Releases](releases.qmd)."
        )
        + "\n"
    )
    path = project.root / "CHANGELOG.md"
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        unreleased = re.search(r"^## \[?Unreleased\]?\s*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
        if unreleased and unreleased.group(1).strip():
            page += "## Not released yet\n\n" + demote(unreleased.group(1).strip(), 3) + "\n"
    for release in facts.get("releases") or []:
        page += f"\n## {release['name']}\n\n*{release['date']}*, [{release['tag']}]({release['url']})\n\n"
        notes = absolute_links(project, release["notes"].strip(), project.repo, ".") or "No notes."
        page += demote(notes, 3) + "\n"
    page += gathered(facts, "releases", "GitHub's release notes")
    return page


def decisions_page(project: Project, facts: Facts) -> str:
    name = project.title
    page = header(
        "Decisions",
        f"The decisions that shape {name}: its own register, then the decisions of the "
        f"other forges and the platform that name {name}.",
    )
    page += described(
        f"The decisions that shape {name}: its own register, newest first (open a row for the whole "
        f"decision and why), then the decisions of the other forges and the platform that name {name}."
    )
    path = project.root / "docs" / "decisions.md"
    if path.is_file():
        text = re.sub(r"\A#\s+.+?\n+", "", path.read_text(encoding="utf-8")).strip()
        # The rows are raw HTML, which the site's link rewriting never reads: links go to GitHub first.
        text = absolute_links(project, text, project.repo)
        own = decision_rows(text)
        if own:
            # The register's own prose stays (a lead, how to record a decision); its table becomes the rows.
            lines = text.splitlines()
            table = [i for i, line in enumerate(lines) if line.startswith("|")]
            before = "\n".join(lines[: table[0]]).strip()
            after = "\n".join(lines[table[-1] + 1 :]).strip()
            page += f"\n## {name}'s register\n\n" + (before + "\n" if before else "") + own
            page += ("\n" + demote(after, 3) + "\n") if after else ""
        else:
            page += f"\n## {name}'s register\n\n" + demote(text, 3) + "\n"
    page += f"\n## Decisions elsewhere that name {name}\n\n"
    page += (
        "A decision that spans repositories lives in the register of the repository that owns it "
        f"(forge-platform `PLAT-DEC-001`). These rows name {name}; each id links its register.\n"
    )
    found = facts.get("decisions") or {}
    for repo, title in project.registers.items():
        if repo == project.repo:
            continue
        register = f"https://github.com/{project.owner}/{repo}/blob/main/docs/decisions.md"
        rows = found.get(repo)
        if rows is None:
            page += f"\n### {title}\n\nNot checked in this build: [its register]({register}).\n"
            continue
        if not rows:
            continue
        page += f"\n### {title}\n\n| Decision | Status | What it says |\n|---|---|---|\n"
        page += "".join(
            f"| [{r['id']}]({register}) | {cell(r['status'])} | {cell(absolute_links(project, r['summary'], repo))} |\n"
            for r in rows
        )
    if "decisions" in facts:
        page += f"\n*Gathered from each register on {facts['gathered']}.*\n"
    return page


def security_page(project: Project) -> str:
    path = project.root / "SECURITY.md"
    text = re.sub(r"\A#\s+.+?\n+", "", path.read_text(encoding="utf-8")) if path.is_file() else ""
    lead = f"How to report a vulnerability in {project.title} and which versions get fixes."
    page = header("Security", lead) + described(lead) + "\n"
    tab = f"[this repository's **Security** tab]({project.repository}/security)"
    return page + demote(text.strip(), 2).replace("this repository's **Security** tab", tab) + "\n"


def licences_page(project: Project, deps: list[dict[str, Any]] | None = None) -> str:
    deps = dependencies(project.package) if deps is None else deps
    name = project.title
    lead = f"{name}'s licence, the licences of what it bundles and of every package it installs."
    page = header("Licences", lead) + described(lead) + "\n"
    readme = project.root / "README.md"
    text = readme.read_text(encoding="utf-8") if readme.is_file() else ""
    match = re.search(r"^## Licen[cs]e\s*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    licence = match.group(1).strip() if match else f"See [`LICENSE`]({project.repository}/blob/main/LICENSE)."
    page += f"## {name}\n\n" + licence.replace("`LICENSE`", f"[`LICENSE`]({project.repository}/blob/main/LICENSE)", 1)
    page += "\n"
    if deps:
        page += (
            "\n## Packages it installs\n\nRead from each installed package's metadata when the site was built "
            "(the runtime dependencies and theirs; optional extras left out).\n\n"
            "| Package | Version | Licence | Needed by |\n|---|---|---|---|\n"
        )
        page += "".join(
            f"| {cell(d['name'])} | {cell(d['version'])} | {cell(d['licence'])} | "
            f"{name if d['direct'] else cell(d['via'])} |\n"
            for d in deps
        )
    return page


def dependencies_page(project: Project, facts: Facts, deps: list[dict[str, Any]] | None = None) -> str:
    deps = dependencies(project.package) if deps is None else deps
    name = project.title
    page = header(
        "Dependencies and versions",
        f"What {name} is built on and who builds on it: the forges it pins, "
        "the packages it installs and the repositories that use it, read at each build.",
    )
    page += described(
        "Everything on this page is read when the site is built: the pins from the installed packages, "
        "the latest releases and the users from CoreForge's registry. The tools and services around "
        f"{name} are described in [Tech stack]({project.stack_page})."
    )
    page += "\n## Forges\n\n" + forges_table(project, facts, deps)
    direct = [d for d in deps if d["direct"] and normal(d["name"]) not in project.forges]
    if direct:
        page += f"\n## Python packages\n\nThe packages {name} asks for directly, at the version installed in this build.\n\n"
        page += "| Package | Version | Licence |\n|---|---|---|\n"
        page += "".join(f"| {cell(d['name'])} | {cell(d['version'])} | {cell(d['licence'])} |\n" for d in direct)
        indirect = len([d for d in deps if not d["direct"]])
        page += f"\nThey bring {indirect} more packages; [Licences](../project/licences.qmd) lists every one.\n"
    registry = facts.get("registry") or _registry_fallback(project)
    users = registry.get("used_by") or []
    if users:
        page += f"\n## Used by\n\nThe repositories whose entry in CoreForge's registry uses {name}.\n\n"
        page += "".join(
            f"- [{escape(u['title'])}]({u['site'] or 'https://github.com/' + project.owner + '/' + u['name']})\n"
            for u in users
        )
    return page


def project_pages(project: Project, out: Path, facts: Facts | None = None) -> dict[Path, str]:
    """Every generated Project page and the Dependencies page, by their path under ``out``."""
    out = Path(out)
    facts = load_facts(out) if facts is None else facts
    deps = dependencies(project.package)
    return {
        out / "project" / "roadmap.qmd": roadmap_page(project, facts),
        out / "project" / "releases.qmd": releases_page(project, facts),
        out / "project" / "status.qmd": status_page(project, facts, deps),
        out / "project" / "changelog.qmd": changelog_page(project, facts),
        out / "project" / "decisions.qmd": decisions_page(project, facts),
        out / "project" / "security.qmd": security_page(project),
        out / "project" / "licences.qmd": licences_page(project, deps),
        out / DEPENDENCIES: dependencies_page(project, facts, deps),
    }


def giscus(project: Project, facts: Facts) -> dict[str, Any]:
    """Quarto's ``comments`` option: giscus reactions and comments on every page, mapped by path,
    once the repository has Discussions and the giscus app answers; nothing before."""
    if not facts.get("discussions") or not facts.get("giscus"):
        return {}
    options = {
        "repo": f"{project.owner}/{project.repo}",
        "category": GISCUS_CATEGORY,
        **facts["giscus"],
        "mapping": "pathname",
        "reactions-enabled": True,
        "input-position": "top",
        "loading": "lazy",
        "theme": {"light": "light", "dark": "dark"},
    }
    return {"comments": {"giscus": options}}
