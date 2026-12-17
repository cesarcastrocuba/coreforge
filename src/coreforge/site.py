"""Files and head metadata every static site of the forges writes the same way.

The hub portal, the book reading sites, the DocForge site and the case sites each wrote their
own ``llms.txt``, ``robots.txt``, sitemap dates, Open Graph and JSON-LD tags. The look of a site
(styles, scripts, fonts, layouts) belongs to DesignForge; these helpers carry no look and only
need the standard library (``CF-DEC-005``).

- :func:`llms_txt`: an `llms.txt <https://llmstxt.org/>`_ index;
- :func:`robots_txt`: allow every crawler and name the sitemap;
- :func:`stamp_sitemap`: list every page in ``sitemap.xml`` and give each URL a ``lastmod``;
- :func:`add_head_metadata`, :func:`json_ld_script`, :func:`website_ld`,
  :func:`breadcrumb_ld`: what Quarto leaves out of ``<head>``;
- :func:`set_head_tags`, :func:`serialize_json_ld`: replace the description, Open Graph and
  Twitter tags a page already has with a forge's own, keeping the rest of the page byte-identical;
- :func:`hidden_site_paths`: paths a static host does not publish.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from html import escape
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import quote, unquote
from xml.etree import ElementTree

SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"
REDIRECT_MARKER = 'http-equiv="refresh"'
_REDIRECT_META = re.compile(r"<meta\b[^>]*\bhttp-equiv\s*=\s*[\"']?refresh\b", re.IGNORECASE)


@dataclass(frozen=True)
class Link:
    """One line of an ``llms.txt`` section: ``- [text](url): note``."""

    text: str
    url: str
    note: str = ""


def _one_line(text: str) -> str:
    """Text safe inside a Markdown link label or note: one line, no square brackets."""

    return " ".join(text.replace("[", "(").replace("]", ")").split())


def llms_txt(
    title: str,
    summary: str,
    sections: Sequence[tuple[str, Sequence[Link]]],
    *,
    details: str = "",
    empty: str = "",
) -> str:
    """An ``llms.txt``: an H1 title, a one-line blockquote summary, then H2 sections of links.

    A section without links is left out, unless ``empty`` is given: then it is kept with that
    sentence (for example "No handbook is listed yet."). ``details`` is optional free Markdown
    between the summary and the first section. A section named ``Optional`` means, by the
    llmstxt.org convention, links a reader may skip.
    """

    parts = [f"# {_one_line(title)}", "", f"> {_one_line(summary)}", ""]
    if details.strip():
        parts += [details.strip(), ""]
    for heading, links in sections:
        if not links and not empty:
            continue
        parts += [f"## {_one_line(heading)}", ""]
        if not links:
            parts.append(empty)
        for link in links:
            note = f": {_one_line(link.note)}" if link.note.strip() else ""
            parts.append(f"- [{_one_line(link.text)}]({link.url}){note}")
        parts.append("")
    return "\n".join(parts)


def site_root(site_url: str) -> str:
    """The site URL with exactly one trailing slash."""

    return site_url.rstrip("/") + "/"


def robots_txt(site_url: str, *, sitemap: str = "sitemap.xml") -> str:
    """Allow every crawler and name the sitemap."""

    return f"User-agent: *\nAllow: /\nSitemap: {site_root(site_url)}{sitemap}\n"


def is_redirect(markup: str) -> bool:
    """A page that only forwards the reader (Quarto ``aliases``) gets no metadata or sitemap entry.

    Only a ``<meta http-equiv="refresh">`` element in the ``<head>`` counts: a page that quotes
    the attribute in its text (CoreForge's own contract page does) is an ordinary page.
    """

    head = markup.split("</head>", 1)[0]
    return bool(_REDIRECT_META.search(head))


def _pages(site: Path) -> list[Path]:
    pages = []
    for page in sorted(site.rglob("*.html")):
        relative = page.relative_to(site).as_posix()
        if hidden_site_paths([relative]):
            continue
        if is_redirect(page.read_text(encoding="utf-8", errors="replace")):
            continue
        pages.append(page)
    return pages


def page_url(site_url: str, relative: str) -> str:
    """The canonical URL of a page: a folder's ``index.html`` is the folder itself."""

    root = site_root(site_url)
    if relative == "index.html":
        return root
    if relative.endswith("/index.html"):
        return root + relative[: -len("index.html")]
    return root + relative


def stamp_sitemap(
    site: Path,
    *,
    site_url: str,
    lastmod: Callable[[str], str | None] | None = None,
    add_missing: bool = True,
    exclude: Iterable[str] = (),
) -> list[str]:
    """Rewrite ``site/sitemap.xml``: canonical folder URLs, every page listed, ``lastmod`` dates.

    ``lastmod`` receives a page path relative to the site (``index.html``,
    ``chapters/intro.html``) and returns a W3C date (``2026-12-11``) or ``None``; the forge
    decides where dates come from (usually the commit that last changed the page's source,
    never the build clock). When the sitemap does not exist, a new one is written. Hidden paths
    and redirect pages are never added, nor any path in ``exclude`` (an exact page such as
    ``404.html``, or a folder ending in ``/`` such as ``site_libs/``). Returns the listed URLs, in
    file order.
    """

    path = site / "sitemap.xml"
    root_url = site_root(site_url)
    namespace = f"{{{SITEMAP_NAMESPACE}}}"
    if path.exists():
        tree = ElementTree.parse(path)
        root = tree.getroot()
    else:
        root = ElementTree.Element(f"{namespace}urlset")
        tree = ElementTree.ElementTree(root)

    for element in root.iter(f"{namespace}loc"):
        if element.text and element.text.startswith(root_url):
            element.text = page_url(site_url, element.text[len(root_url) :] or "index.html")
    listed = [element.text or "" for element in root.iter(f"{namespace}loc")]

    skipped = tuple(exclude)
    if add_missing:
        for page in _pages(site):
            relative = page.relative_to(site).as_posix()
            if any(relative == item or (item.endswith("/") and relative.startswith(item)) for item in skipped):
                continue
            url = page_url(site_url, quote(relative, safe="/"))
            if url not in listed:
                node = ElementTree.SubElement(root, f"{namespace}url")
                ElementTree.SubElement(node, f"{namespace}loc").text = url
                listed.append(url)

    if lastmod is not None:
        for entry in root.findall(f"{namespace}url"):
            loc = entry.findtext(f"{namespace}loc") or ""
            relative = unquote(loc[len(root_url) :]) if loc.startswith(root_url) else ""
            if not relative or relative.endswith("/"):
                relative += "index.html"
            date = lastmod(relative)
            for old in entry.findall(f"{namespace}lastmod"):
                entry.remove(old)
            if date:
                ElementTree.SubElement(entry, f"{namespace}lastmod").text = date

    ElementTree.register_namespace("", SITEMAP_NAMESPACE)
    ElementTree.indent(tree)
    tree.write(path, encoding="utf-8", xml_declaration=True)
    return listed


def json_ld_script(payload: Mapping[str, Any]) -> str:
    """A ``<script type="application/ld+json">`` that cannot close itself early."""

    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    text = text.replace("</", "<\\/")
    return f'<script type="application/ld+json">{text}</script>'


def website_ld(name: str, url: str, description: str = "") -> dict[str, Any]:
    """schema.org ``WebSite`` for a home page."""

    payload: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": name,
        "url": url,
    }
    if description:
        payload["description"] = description
    return payload


def breadcrumb_ld(trail: Sequence[tuple[str, str]]) -> dict[str, Any]:
    """schema.org ``BreadcrumbList`` from ``[(name, url), ...]``, home first."""

    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": position, "name": name, "item": url}
            for position, (name, url) in enumerate(trail, start=1)
        ],
    }


def serialize_json_ld(payload: Mapping[str, Any]) -> str:
    """JSON-LD text safe inside ``<script>``: ``&``, ``<``, ``>`` and line separators escaped."""

    raw = json.dumps(payload, ensure_ascii=False)
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


@dataclass(frozen=True)
class HeadTag:
    """``<meta {attr}="{key}" content="{content}">``, where ``attr`` is ``name`` or ``property``."""

    attr: str
    key: str
    content: str

    def render(self) -> str:
        return f'<meta {self.attr}="{self.key}" content="{escape(self.content, quote=True)}">'


class _StartTag(HTMLParser):
    def __init__(self, snippet: str) -> None:
        super().__init__(convert_charrefs=True)
        self.attrs: dict[str, str] = {}
        self._seen = False
        self.feed(snippet)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if not self._seen:
            self._seen = True
            self.attrs = {key.lower(): (value or "") for key, value in attrs}


def _tag_spans(head: str, name: str) -> list[tuple[int, int, dict[str, str]]]:
    """Quote-aware spans of every ``<name ...>`` start tag, with its attributes."""

    pattern = re.compile(rf"<{name}\b", re.IGNORECASE)
    spans: list[tuple[int, int, dict[str, str]]] = []
    position = 0
    while match := pattern.search(head, position):
        index, quote_char = match.end(), ""
        while index < len(head):
            char = head[index]
            index += 1
            if quote_char:
                quote_char = "" if char == quote_char else quote_char
            elif char in {'"', "'"}:
                quote_char = char
            elif char == ">":
                break
        spans.append((match.start(), index, _StartTag(head[match.start() : index]).attrs))
        position = index
    return spans


_LD_JSON = re.compile(
    r"\s*<script\b[^>]*type=[\"']application/ld\+json[\"'][^>]*>.*?</script>", re.IGNORECASE | re.DOTALL
)
_HEAD_END = re.compile(r"</head\s*>", re.IGNORECASE)


def set_head_tags(
    markup: str,
    tags: Sequence[HeadTag],
    *,
    remove: Iterable[tuple[str, str]] = (),
    json_ld: Sequence[Mapping[str, Any]] | None = None,
    indent: str = "  ",
) -> str:
    """Replace ``<meta>`` tags in ``<head>`` with ``tags``; ``</head>`` onward stays byte-identical.

    Every existing meta tag with the same ``(attr, key)`` as one of ``tags``, or listed in
    ``remove``, is deleted with its line; the new tags are appended at the end of ``<head>``, one
    per line. When ``json_ld`` is given, existing JSON-LD scripts are replaced by those payloads.
    """

    close = _HEAD_END.search(markup)
    if close is None:
        raise ValueError("the page has no closing </head> tag")
    head, tail = markup[: close.start()], markup[close.start() :]
    if json_ld is not None:
        head = _LD_JSON.sub("", head)
    managed = {(tag.attr, tag.key.lower()) for tag in tags} | {(attr, key.lower()) for attr, key in remove}
    doomed: list[tuple[int, int]] = []
    for start, end, attrs in _tag_spans(head, "meta"):
        names = {("name", attrs.get("name", "").lower()), ("property", attrs.get("property", "").lower())}
        if names & managed:
            line_start = start
            while line_start > 0 and head[line_start - 1] in " \t":
                line_start -= 1
            if line_start > 0 and head[line_start - 1] == "\n":
                line_start -= 1
            doomed.append((line_start, end))
    for start, end in reversed(doomed):
        head = head[:start] + head[end:]
    lines = [tag.render() for tag in tags]
    lines += [f'<script type="application/ld+json">{serialize_json_ld(block)}</script>' for block in json_ld or ()]
    return head.rstrip() + "\n" + "\n".join(indent + line for line in lines) + "\n" + tail


_CANONICAL = re.compile(r'<link rel="canonical" href="([^"]+)"')


def canonical_url(markup: str) -> str | None:
    match = _CANONICAL.search(markup)
    return match.group(1) if match else None


def add_head_metadata(
    markup: str,
    *,
    canonical: str | None = None,
    og_type: str = "website",
    json_ld: Iterable[Mapping[str, Any]] = (),
) -> str:
    """Add what a page's ``<head>`` lacks: canonical link, ``og:url``, ``og:type`` and JSON-LD.

    Nothing that is already there is replaced, so the step can run twice. ``canonical``
    defaults to the page's own ``<link rel="canonical">``. A redirect page is returned as it is.
    """

    if is_redirect(markup) or "</head>" not in markup:
        return markup
    url = canonical or canonical_url(markup)
    tags: list[str] = []
    if url and 'rel="canonical"' not in markup:
        tags.append(f'<link rel="canonical" href="{escape(url, quote=True)}">')
    if url and 'property="og:url"' not in markup:
        tags.append(f'<meta property="og:url" content="{escape(url, quote=True)}">')
    if 'property="og:type"' not in markup:
        tags.append(f'<meta property="og:type" content="{escape(og_type, quote=True)}">')
    if "application/ld+json" not in markup:
        tags.extend(json_ld_script(payload) for payload in json_ld)
    if not tags:
        return markup
    return markup.replace("</head>", "".join(tags) + "\n</head>", 1)


def hidden_site_paths(names: Iterable[str]) -> list[str]:
    """Paths a static host will not publish: any component that starts with a dot."""

    return sorted(
        name
        for name in names
        if any(part.startswith(".") and part not in {".", ".."} for part in PurePosixPath(name).parts)
    )
