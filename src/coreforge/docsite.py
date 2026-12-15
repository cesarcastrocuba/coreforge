"""Build a forge's documentation site from its Markdown files (``CF-DEC-005``).

CoreForge, DesignForge, DiagramForge and later MediaForge publish their documentation the same
way: a ``site.toml`` lists the Markdown files that become pages; this module renders them into one
page template, rewrites the links, and adds ``llms.txt``, ``robots.txt``, the sitemap and the head
metadata with :mod:`coreforge.site`. The look comes from a *site theme*: a folder with
``site.css`` and any files it loads (fonts, ``favicon.svg``), copied as they are into the site.
DesignForge exports one per theme (``python -m designforge.sitetheme export DIR``); without one, a
plain built-in stylesheet is used. Needs the ``site`` extra (Python-Markdown); the rest of
``coreforge`` stays stdlib-only::

    pip install "coreforge[site] @ git+https://github.com/cesarcastrocuba/coreforge@<commit>"
    coreforge-docsite site.toml --theme-dir _theme --out _site

``site.toml``::

    title = "CoreForge"
    description = "One line about the product."
    url = "https://cesarcastrocuba.github.io/coreforge/"
    repository = "https://github.com/cesarcastrocuba/coreforge"
    lead = "CoreForge — the common base."  # optional: the footer's first line
    footer = "Code: MIT"                    # optional: the footer's licence line
    image = "assets/og-image.png"          # optional: the 1200x630 PNG link previews show
    image_alt = "CoreForge: the common base" # optional: its text alternative (default: the title)
    [[pages]]
    source = "README.md"                   # the first page becomes index.html
    title = "Overview"
    icon = "house"                         # optional: a navbar icon the site theme provides
    [[pages]]
    source = "docs/contract.md"
    title = "Contract"
    menu = "Reference"                     # optional: pages with the same menu share a dropdown
    lastmod_from = ["docs/contract.md", "scripts/build.py"]  # optional: what dates the page
    [[links]]                              # optional: links to other sites, after the pages
    title = "Forge Platform"
    url = "https://cesarcastrocuba.github.io/forge-platform/"
    icon = "signpost-split"                # optional, like a page's icon

Every page gets a title, a description, a canonical link, Open Graph (``og:title``,
``og:description``, ``og:url``, ``og:type``, ``og:site_name``) and Twitter Card tags, and JSON-LD
(``WebSite`` on the home page, ``BreadcrumbList`` elsewhere). With ``image``, the PNG is copied into
the site and named by ``og:image`` (with its size and ``og:image:alt``) and ``twitter:image``; the
card is then ``summary_large_image``. DesignForge draws the forges' cards
(``python -m designforge.social``). A page's sitemap ``lastmod`` is the date of the last commit
that changed its source; a page generated before the build (its source is not tracked) names the
tracked files it comes from in ``lastmod_from``.

Links between listed Markdown files point to their pages; any other relative link points to the
file on GitHub. GitHub alerts (``> [!NOTE]``) become ``div.callout.callout-note``. Raw HTML in the
Markdown is kept, so a forge can generate showcase pages before the build.

The page template uses these classes, which a site theme styles: ``site-header``, ``site-wrap``,
``site-bar``, ``site-brand``, ``site-nav`` (a list; ``aria-current="page"`` on the current link),
``site-menu`` (a ``<details>`` dropdown), ``site-chevron``, ``site-source``, ``site-main``,
``site-footer``, ``site-footer-lead``, ``site-footer-links``, ``site-skip``, ``callout``,
``callout-<kind>``, ``callout-title``. A theme's ``theme.json`` may carry ``icons`` (name to inline
SVG): pages name one with ``icon``, the repository link uses ``github`` and menus ``chevron-down``.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tomllib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from html import escape
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from .site import (
    Link,
    add_head_metadata,
    breadcrumb_ld,
    hidden_site_paths,
    llms_txt,
    page_url,
    robots_txt,
    stamp_sitemap,
    website_ld,
)

try:
    import markdown
except ImportError as exc:  # pragma: no cover - only without the [site] extra
    raise ImportError("coreforge.docsite needs the site extra: pip install 'coreforge[site]'") from exc


@dataclass(frozen=True)
class Page:
    source: str
    title: str
    output: str
    description: str = ""
    icon: str = ""
    menu: str = ""
    lastmod_from: tuple[str, ...] = ()


@dataclass(frozen=True)
class NavLink:
    """A navbar link to another site (``[[links]]``), drawn after the pages and before Source."""

    title: str
    url: str
    icon: str = ""


@dataclass
class Site:
    title: str
    description: str
    url: str
    repository: str
    pages: list[Page]
    root: Path
    branch: str = "main"
    footer: str = ""
    lead: str = ""
    links: list[NavLink] = field(default_factory=list)
    image: str = ""
    image_alt: str = ""


def _output_name(source: str, first: bool) -> str:
    if first:
        return "index.html"
    path = PurePosixPath(source)
    stem = path.stem.lower() if path.name.upper() == path.name else path.stem
    parent = [p for p in path.parent.parts if p not in {".", "docs"}]
    return "-".join([*parent, stem]).replace("_", "-").lower() + ".html"


def load_site(config: Path) -> Site:
    """Read ``site.toml``; paths in it are relative to the file's folder."""

    data = tomllib.loads(config.read_text(encoding="utf-8"))
    for key in ("title", "description", "url", "repository"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f"{config}: '{key}' must be a non-empty string")
    raw_pages = data.get("pages") or []
    if not raw_pages:
        raise ValueError(f"{config}: list at least one [[pages]] entry")
    pages = []
    for index, entry in enumerate(raw_pages):
        source = str(entry["source"])
        dated_by = entry.get("lastmod_from") or []
        if isinstance(dated_by, str):
            dated_by = [dated_by]
        if not isinstance(dated_by, list) or not all(isinstance(item, str) and item.strip() for item in dated_by):
            raise ValueError(f"{config}: 'lastmod_from' of {source} must be a list of paths")
        pages.append(
            Page(
                source=source,
                title=str(entry.get("title") or PurePosixPath(source).stem),
                output=str(entry.get("output") or _output_name(source, index == 0)),
                description=str(entry.get("description") or ""),
                icon=str(entry.get("icon") or ""),
                menu=str(entry.get("menu") or ""),
                lastmod_from=tuple(dated_by),
            )
        )
    links = []
    for entry in data.get("links") or []:
        title, url = entry.get("title"), entry.get("url")
        if not isinstance(title, str) or not title.strip() or not isinstance(url, str) or not url.strip():
            raise ValueError(f"{config}: each [[links]] entry needs a 'title' and a 'url'")
        links.append(NavLink(title=title, url=url, icon=str(entry.get("icon") or "")))
    image = str(data.get("image") or "")
    if image:
        if PurePosixPath(image).suffix.lower() != ".png":
            raise ValueError(f"{config}: 'image' must be a PNG file")
        if not (config.parent / image).is_file():
            raise ValueError(f"{config}: image {image} not found")
    outputs = [p.output for p in pages]
    if len(set(outputs)) != len(outputs):
        raise ValueError(f"{config}: two pages write the same file")
    return Site(
        title=data["title"],
        description=data["description"],
        url=data["url"].rstrip("/") + "/",
        repository=data["repository"].rstrip("/"),
        pages=pages,
        root=config.parent,
        branch=str(data.get("branch") or "main"),
        footer=str(data.get("footer") or ""),
        lead=str(data.get("lead") or ""),
        links=links,
        image=image,
        image_alt=str(data.get("image_alt") or ""),
    )


# --- Markdown ---------------------------------------------------------------------------------

_ALERT = re.compile(r"^> \[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*\n((?:>.*(?:\n|$))*)", re.MULTILINE)
_ALERT_KIND = {"NOTE": "note", "TIP": "tip", "IMPORTANT": "important", "WARNING": "warning", "CAUTION": "warning"}
_HREF = re.compile(r'(href|src)="([^"]+)"')


def _alerts(text: str) -> str:
    def replace(match: re.Match[str]) -> str:
        kind = _ALERT_KIND[match.group(1)]
        body = "\n".join(line[1:].lstrip() if line.startswith(">") else line for line in match.group(2).splitlines())
        inner = markdown.markdown(body, extensions=["tables", "fenced_code"])
        return (
            f'<div class="callout callout-{kind}" markdown="0"><p class="callout-title">'
            f"{match.group(1).capitalize()}</p>{inner}</div>\n"
        )

    return _ALERT.sub(replace, text)


def _rewrite_links(html: str, page: Page, site: Site) -> str:
    targets = {PurePosixPath(p.source).as_posix(): p.output for p in site.pages}
    base = PurePosixPath(page.source).parent

    def replace(match: re.Match[str]) -> str:
        attribute, href = match.groups()
        parts = urlsplit(href)
        if parts.scheme or parts.netloc or href.startswith(("#", "mailto:", "/")):
            return match.group(0)
        path, _, anchor = href.partition("#")
        resolved = PurePosixPath(*[p for p in (base / path).parts])
        normal: list[str] = []
        for part in resolved.parts:
            if part == "..":
                if normal:
                    normal.pop()
            elif part != ".":
                normal.append(part)
        key = "/".join(normal)
        suffix = f"#{anchor}" if anchor else ""
        if key in targets:
            return f'{attribute}="{targets[key]}{suffix}"'
        kind = "tree" if path.endswith("/") or not key else "blob"
        slash = "/" if path.endswith("/") and key else ""
        return f'{attribute}="{site.repository}/{kind}/{site.branch}/{key}{slash}{suffix}"'

    return _HREF.sub(replace, html)


def render_markdown(text: str, page: Page, site: Site) -> str:
    """The HTML body of one page: alerts, Markdown and rewritten links."""

    converter = markdown.Markdown(
        extensions=["tables", "fenced_code", "toc", "sane_lists", "attr_list", "md_in_html"],
        extension_configs={"toc": {"permalink": False}},
    )
    html = converter.convert(_alerts(text))
    return _rewrite_links(html, page, site)


# --- pages ------------------------------------------------------------------------------------


def _first_paragraph(html: str) -> str:
    match = re.search(r"<p>(.*?)</p>", html, re.S)
    text = re.sub(r"<[^>]+>", "", match.group(1)) if match else ""
    text = " ".join(text.split())
    return text[:200].rsplit(" ", 1)[0] + "…" if len(text) > 200 else text


def _nav(site: Site, page: Page, icons: dict[str, str]) -> str:
    """The navbar list: pages in order, pages that share a ``menu`` in one dropdown, links, then Source."""

    def link(target: Page) -> str:
        current = ' aria-current="page"' if target.output == page.output else ""
        return (
            f'<a href="{escape(target.output, quote=True)}"{current}>{icons.get(target.icon, "")}'
            f"<span>{escape(target.title)}</span></a>"
        )

    entries: list[Page | str] = []
    menus: dict[str, list[Page]] = {}
    for target in site.pages:
        if not target.menu:
            entries.append(target)
        elif target.menu not in menus:
            menus[target.menu] = [target]
            entries.append(target.menu)
        else:
            menus[target.menu].append(target)
    chevron = icons.get("chevron-down", "").replace("<svg ", '<svg class="site-chevron" ', 1)
    out = []
    for entry in entries:
        if isinstance(entry, Page):
            out.append(f"<li>{link(entry)}</li>")
            continue
        pages = menus[entry]
        icon = icons.get(pages[0].icon, "")
        items = "".join(f"<li>{link(p)}</li>" for p in pages)
        out.append(
            f'<li class="site-menu"><details><summary>{icon}<span>{escape(entry)}</span>{chevron}</summary>'
            f"<ul>{items}</ul></details></li>"
        )
    for other in site.links:
        out.append(
            f'<li><a class="site-link" href="{escape(other.url, quote=True)}">{icons.get(other.icon, "")}'
            f"<span>{escape(other.title)}</span></a></li>"
        )
    out.append(
        f'<li><a class="site-source" href="{escape(site.repository, quote=True)}">{icons.get("github", "")}'
        "<span>Source</span></a></li>"
    )
    return "".join(out)


def _page_html(
    site: Site,
    page: Page,
    body: str,
    description: str,
    credit: str = "",
    favicon: bool = False,
    icons: dict[str, str] | None = None,
    image: SocialImage | None = None,
) -> str:
    icon = '<link rel="icon" href="favicon.svg" type="image/svg+xml">\n' if favicon else ""
    nav = _nav(site, page, icons or {})
    title = site.title if page.output == "index.html" else f"{page.title} · {site.title}"
    canonical = page_url(site.url, page.output)
    lead = f'<p class="site-footer-lead">{escape(site.lead)}</p>\n' if site.lead else ""
    links = [escape(site.footer)] if site.footer else []
    links += [f'<a href="{escape(site.repository, quote=True)}">Source</a>', '<a href="llms.txt">llms.txt</a>']
    if credit:
        links.append(escape(credit))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description, quote=True)}">
<link rel="canonical" href="{escape(canonical, quote=True)}">
<meta property="og:title" content="{escape(title, quote=True)}">
<meta property="og:description" content="{escape(description, quote=True)}">
<meta property="og:site_name" content="{escape(site.title, quote=True)}">
{_social_tags(image)}{icon}<link rel="stylesheet" href="site.css">
</head>
<body>
<a class="site-skip" href="#content">Skip to content</a>
<header class="site-header"><div class="site-wrap site-bar">
<a class="site-brand" href="index.html">{escape(site.title)}</a>
<nav class="site-nav" aria-label="Site"><ul>{nav}</ul></nav>
</div></header>
<main id="content" class="site-wrap site-main">
{body}
</main>
<footer class="site-footer"><div class="site-wrap">
{lead}<p class="site-footer-links">{" · ".join(links)}</p>
</div></footer>
</body>
</html>
"""


@dataclass(frozen=True)
class SocialImage:
    """The link-preview image of a site: its absolute URL, size in pixels and text alternative."""

    url: str
    width: int
    height: int
    alt: str


_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def png_size(path: Path) -> tuple[int, int]:
    """Width and height of a PNG, read from its header."""

    with path.open("rb") as handle:
        header = handle.read(24)
    if len(header) < 24 or header[:8] != _PNG_SIGNATURE or header[12:16] != b"IHDR":
        raise ValueError(f"{path} is not a PNG file")
    return int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big")


def _social_tags(image: SocialImage | None) -> str:
    if image is None:
        return '<meta name="twitter:card" content="summary">\n'
    url, alt = escape(image.url, quote=True), escape(image.alt, quote=True)
    return (
        f'<meta property="og:image" content="{url}">\n'
        f'<meta property="og:image:width" content="{image.width}">\n'
        f'<meta property="og:image:height" content="{image.height}">\n'
        f'<meta property="og:image:alt" content="{alt}">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:image" content="{url}">\n'
        f'<meta name="twitter:image:alt" content="{alt}">\n'
    )


def copy_image(site: Site, out: Path) -> tuple[Path, SocialImage] | None:
    """Copy the site's ``image`` into the site root; return the copy and its metadata."""

    if not site.image:
        return None
    source = site.root / site.image
    width, height = png_size(source)
    target = out / PurePosixPath(site.image).name
    shutil.copyfile(source, target)
    return target, SocialImage(page_url(site.url, target.name), width, height, site.image_alt or site.title)


DEFAULT_CSS = """body{margin:0;font:16px/1.55 system-ui,sans-serif;color:#1d2a2c;background:#fff}
.site-wrap{max-width:60rem;margin:0 auto;padding:0 1rem}.site-header{border-bottom:1px solid #ddd}
.site-bar{display:flex;gap:1rem;align-items:center;flex-wrap:wrap;min-height:3.5rem}
.site-brand{font-weight:700}.site-nav{margin-left:auto}.site-nav>ul{display:flex;gap:.75rem;flex-wrap:wrap;list-style:none;margin:0;padding:0}
.site-menu ul{list-style:none;padding-left:1rem}
.site-nav a[aria-current=page]{font-weight:700}.site-skip{position:absolute;left:-999px}
.site-skip:focus{left:1rem}table{border-collapse:collapse}td,th{border:1px solid #ddd;padding:.3rem .5rem}
.callout{border-left:4px solid #0065b3;padding:.25rem 1rem;margin:1rem 0;background:#f4f8fc}
.callout-title{font-weight:700}.site-footer{border-top:1px solid #ddd;margin-top:3rem;font-size:.9rem}
"""
"""The stylesheet used when no site theme is given: readable, not branded."""


def copy_theme(theme_dir: Path, out: Path) -> tuple[list[Path], str, dict[str, str]]:
    """Copy a site theme's files into the site; return them, the credit line and the icons."""

    if not (theme_dir / "site.css").is_file():
        raise ValueError(f"site theme {theme_dir} has no site.css")
    written = []
    credit = ""
    icons: dict[str, str] = {}
    for path in sorted(theme_dir.rglob("*")):
        relative = path.relative_to(theme_dir).as_posix()
        if not path.is_file() or hidden_site_paths([relative]):
            continue
        if relative == "theme.json":
            data = json.loads(path.read_text(encoding="utf-8"))
            credit = str(data.get("credit") or "")
            icons = {str(k): str(v) for k, v in (data.get("icons") or {}).items()}
            continue
        target = out / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        written.append(target)
    return written, credit, icons


def build_site(
    site: Site,
    out: Path,
    *,
    theme_dir: Path | None = None,
    lastmod: Callable[[str], str | None] | None = None,
) -> list[Path]:
    """Write the whole site into ``out`` and return the files written, sorted."""

    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    credit = ""
    icons: dict[str, str] = {}
    if theme_dir is not None:
        copied, credit, icons = copy_theme(theme_dir, out)
        written += copied
    else:
        (out / "site.css").write_text(DEFAULT_CSS, encoding="utf-8")
        written.append(out / "site.css")
    image = None
    if copied_image := copy_image(site, out):
        written.append(copied_image[0])
        image = copied_image[1]

    links = []
    for page in site.pages:
        text = (site.root / page.source).read_text(encoding="utf-8")
        body = render_markdown(text, page, site)
        description = page.description or _first_paragraph(body) or site.description
        html = _page_html(site, page, body, description, credit, (out / "favicon.svg").is_file(), icons, image)
        url = page_url(site.url, page.output)
        if page.output == "index.html":
            ld = [website_ld(site.title, site.url, site.description)]
        else:
            ld = [breadcrumb_ld([(site.title, site.url), (page.title, url)])]
        target = out / page.output
        target.write_text(add_head_metadata(html, json_ld=ld), encoding="utf-8")
        written.append(target)
        links.append(Link(page.title, url, description))

    (out / "llms.txt").write_text(
        llms_txt(
            site.title, site.description, [("Documentation", links), ("Optional", [Link("Source", site.repository)])]
        ),
        encoding="utf-8",
    )
    (out / "robots.txt").write_text(robots_txt(site.url), encoding="utf-8")
    stamp_sitemap(out, site_url=site.url, lastmod=lastmod)
    written += [out / "llms.txt", out / "robots.txt", out / "sitemap.xml"]
    return sorted(set(written))


def _git_lastmod(site: Site) -> Callable[[str], str | None]:
    import subprocess

    sources = {p.output: list(p.lastmod_from or (p.source,)) for p in site.pages}

    def lastmod(relative: str) -> str | None:
        paths = sources.get(relative)
        if paths is None:
            return None
        result = subprocess.run(
            ["git", "-C", str(site.root), "log", "-1", "--format=%cs", "--", *paths],
            capture_output=True,
            text=True,
            check=False,
        )
        return result.stdout.strip() or None

    return lastmod


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="coreforge-docsite", description=__doc__.splitlines()[0])
    parser.add_argument("config", type=Path, help="the site.toml")
    parser.add_argument("--out", type=Path, default=Path("_site"))
    parser.add_argument("--theme-dir", type=Path, help="a site theme folder (site.css and its files)")
    parser.add_argument("--no-git-dates", action="store_true", help="leave sitemap lastmod out")
    args = parser.parse_args(argv)
    try:
        site = load_site(args.config)
        lastmod = None if args.no_git_dates else _git_lastmod(site)
        written = build_site(site, args.out, theme_dir=args.theme_dir, lastmod=lastmod)
    except (OSError, ValueError, KeyError) as exc:
        print(f"docsite: {exc}", file=sys.stderr)
        return 2
    print(f"docsite: {len(site.pages)} page(s), {len(written)} file(s) in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
