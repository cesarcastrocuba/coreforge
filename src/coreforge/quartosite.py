"""The ``_quarto.yml`` of a site on the common template of the forge sites (``CF-DEC-017``).

DocForge's site was the pilot of the template (Forge Platform site alignment plan). Two rules of
the Owner's review shape it, and this module keeps them by construction:

- the top bar's menus and the sidebar list the **same pages in the same order**: one
  :class:`Section` gives both (:func:`menu`, :func:`sidebar`); a menu's groups are headings in the
  menu and sub-sections in the sidebar;
- **Project** is the same four groups on every site (:data:`PROJECT_GROUPS`): Status, Changes,
  Contribute and Policies.

The look (``format.html``: theme, stylesheets, scripts) comes from DesignForge
(``designforge.quartosite.theme_format``); this module carries no look and only needs the standard
library. :func:`quarto_config` returns the configuration as a dictionary; :func:`to_yaml` writes it
as JSON, which YAML reads, so no YAML library is needed.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

Item = dict[str, Any]


@dataclass(frozen=True)
class Link:
    """One page of a section: its site path, its text, its icon (Bootstrap Icons name).

    ``children`` turn the link into a sidebar sub-section (a pack with its types, Samples with
    every sample); the top bar keeps the plain link.
    """

    href: str
    text: str
    icon: str = ""
    children: tuple[Any, ...] = ()


@dataclass(frozen=True)
class Group:
    """Links under a heading; the first group of a section may have no heading."""

    title: str
    links: tuple[Link, ...]


@dataclass(frozen=True)
class Section:
    """One menu of the top bar and its section of the sidebar."""

    text: str
    icon: str
    groups: tuple[Group, ...]
    sidebar_only: tuple[Any, ...] = field(default=())
    """Sidebar entries after the menu's pages (raw Quarto sidebar items)."""
    sidebar_contents: tuple[Any, ...] | None = None
    """The sidebar's entries when they are not the menu's pages (raw Quarto sidebar items): a
    section whose menu names only its entry points (Guides) while the sidebar lists every page."""

    @property
    def links(self) -> list[Link]:
        return [link for group in self.groups for link in group.links]


def _menu_item(link: Link) -> Item:
    item: Item = {"text": link.text, "href": link.href}
    if link.icon:
        item["icon"] = link.icon
    return item


def menu(section: Section) -> Item:
    """The top bar's menu: the section's pages, a heading for each named group, a rule between
    groups."""
    items: list[Item] = []
    for group in section.groups:
        if not group.links:
            continue
        if items:
            items.append({"text": "---"})
        if group.title:
            items.append({"text": group.title})
        items += [_menu_item(link) for link in group.links]
    return {"text": section.text, "icon": section.icon, "menu": items}


def _sidebar_item(link: Link) -> Any:
    if link.children:
        entry: Item = {"section": link.text, "contents": list(link.children)}
        if link.href:
            entry["href"] = link.href
        return entry
    return {"href": link.href, "text": link.text}


def sidebar(section: Section) -> Item:
    """The section of the sidebar: the menu's pages in its order, a named group as a sub-section,
    then ``sidebar_only`` entries."""
    if section.sidebar_contents is not None:
        return {"section": section.text, "contents": list(section.sidebar_contents)}
    contents: list[Any] = []
    for group in section.groups:
        entries = [_sidebar_item(link) for link in group.links]
        if not entries:
            continue
        contents += [{"section": group.title, "contents": entries}] if group.title else entries
    return {"section": section.text, "contents": contents + list(section.sidebar_only)}


PROJECT_PAGES: Mapping[str, tuple[str, str, str]] = {
    "status": ("project/status.qmd", "Status", "activity"),
    "roadmap": ("project/roadmap.qmd", "Roadmap", "signpost-2"),
    "releases": ("project/releases.qmd", "Releases", "tag"),
    "changelog": ("project/changelog.qmd", "Changelog", "clock-history"),
    "decisions": ("project/decisions.qmd", "Decisions", "check2-square"),
    "contributing": ("contributing.md", "Contributing", "people"),
    "onboarding": ("onboarding.md", "Onboarding", "person-plus"),
    "architecture": ("architecture.md", "Architecture", "diagram-2"),
    "codebase-guide": ("codebase-guide.md", "Codebase guide", "code-square"),
    "security": ("project/security.qmd", "Security", "shield-check"),
    "licences": ("project/licences.qmd", "Licences", "file-earmark-ruled"),
}
"""Every Project page: its default site path, text and icon. ``project/*.qmd`` are generated from
data (``coreforge.projectsite``); the others are the repository's own docs pages."""

PROJECT_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Status", ("status", "roadmap")),
    ("Changes", ("releases", "changelog", "decisions")),
    ("Contribute", ("contributing", "onboarding", "architecture", "codebase-guide")),
    ("Policies", ("security", "licences")),
)
"""The Project section of every forge site (owner review, 2026-12-20): how it is and where it
goes, what changed and why, how to take part, the rules."""


def project_section(path: Callable[[str], str | None] = lambda p: p, icon: str = "journal-text") -> Section:
    """The Project section. ``path`` gives the site path of a page from its default path, or None
    when the site does not have it (a docs page not written yet); a generated page always counts."""
    groups = []
    for title, keys in PROJECT_GROUPS:
        links = []
        for key in keys:
            default, text, mark = PROJECT_PAGES[key]
            href = default if default.startswith("project/") else path(default)
            if href:
                links.append(Link(href, text, mark))
        groups.append(Group(title, tuple(links)))
    return Section("Project", icon, tuple(groups))


@dataclass(frozen=True)
class Site:
    """What a site's ``_quarto.yml`` says beyond its sections."""

    title: str
    url: str = ""
    description: str = ""
    repository: str = ""
    favicon: str = ""
    social_image: str = ""
    social_size: tuple[int, int] = (1200, 630)
    footer: str = ""
    post_render: tuple[str, ...] = ()


def quarto_config(
    site: Site,
    sections: Sequence[Section],
    *,
    html: Mapping[str, Any],
    after: Sequence[Item] = (),
    render: Sequence[str] = ("*.qmd", "*.md", "**/*.qmd", "**/*.md"),
    resources: Sequence[str] = (),
    sidebar_before: Sequence[Any] = (),
    sidebar_style: Mapping[str, Any] | None = None,
    website: Mapping[str, Any] | None = None,
) -> Item:
    """The whole configuration: the top bar (the sections' menus, then ``after``: the Forges
    menu, the Source link), the sidebar (``sidebar_before``, then the sections in the same order),
    the footer, search, social cards and ``format.html`` (``html``, from DesignForge, plus the
    template's page options)."""
    sidebar_contents = list(sidebar_before) + [sidebar(section) for section in sections]
    web: Item = {
        "title": site.title,
        "page-navigation": True,
        "search": {"location": "navbar", "type": "overlay"},
        "navbar": {"right": [menu(section) for section in sections] + list(after), "pinned": True},
        "sidebar": {
            "style": "floating",
            "search": False,
            "collapse-level": 1,
            **(sidebar_style or {}),
            "contents": sidebar_contents,
        },
    }
    if site.footer:
        web["page-footer"] = {"center": site.footer}
    if site.favicon:
        web["favicon"] = site.favicon
    if site.url:
        web["site-url"] = site.url
    if site.description:
        web["description"] = site.description
    if site.social_image:
        alt = f"{site.title}: {site.description}" if site.description else site.title
        width, height = site.social_size
        web["open-graph"] = {
            "image": site.social_image,
            "image-alt": alt,
            "image-width": width,
            "image-height": height,
            "site-name": site.title,
        }
        web["twitter-card"] = {"card-style": "summary_large_image", "image": site.social_image, "image-alt": alt}
    web.update(website or {})
    page: Item = dict(html)
    page.update(
        {
            "toc": True,
            "canonical-url": bool(site.url),
            "code-overflow": "scroll",
            "fig-cap-location": "bottom",
            "tbl-cap-location": "bottom",
            "mermaid": {"theme": "neutral"},
        }
    )
    project: Item = {"type": "website", "output-dir": "_site", "render": list(render), "resources": list(resources)}
    if site.post_render:
        project["post-render"] = list(site.post_render)
    config: Item = {"project": project, "website": web, "format": {"html": page}}
    if site.description:
        # Project metadata: every page without its own description gets the site's.
        config["description"] = site.description
    return config


def to_yaml(config: Mapping[str, Any]) -> str:
    """The configuration as ``_quarto.yml`` text. JSON is YAML, so no YAML library is needed."""
    return json.dumps(config, indent=2, ensure_ascii=False) + "\n"
