"""The parts every docs site on the common template builds the same way (``CF-DEC-018``).

DiagramForge's site builder was the first to write a whole site on the template (DiagramForge
``DG-DEC-008``). What it did that is not about diagrams moved here, so CoreForge, DesignForge and
MediaForge build their sites with the same code:

- reading a Markdown page: :func:`split_sections`, :func:`slug`, :func:`page_description`,
  :func:`first_sentence`, :func:`demote`, and :func:`header` for a Quarto front matter;
- :class:`Docs`, which maps a repository file to its page on the site (:meth:`Docs.published`) and
  rewrites the links of a page for the site (:meth:`Docs.rewrite`): a page of the site becomes its
  relative address, any other file its GitHub address;
- :func:`commands_page`, the Commands page written from a program's own argument parser;
- :func:`redirect_pages`, a page at each old address that sends the reader on and keeps the section;
- :func:`check_links`, which finds every relative link of the generated pages that goes nowhere;
- :func:`chrome_script` (Quarto's post-render step) and :func:`not_found_page`.

The forge keeps its map of pages, its own pages and its look. This module needs only the standard
library.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Any

LINK = re.compile(r"(?<!!)\[([^\]\n]*)\]\(([^)\s]+)\)")
CODE_SPAN = re.compile(r"(`+)(?:(?!\1).)+?\1")
HREF = re.compile(r'href="([^"]+)"|src="([^"]+)"')
SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:")


# --------------------------------------------------------------------------- Markdown pages


def slug(heading: str) -> str:
    """The id Pandoc gives a heading: lower case, punctuation dropped, spaces as hyphens."""
    text = re.sub(r"[^\w\s-]", "", heading.strip().lower())
    return re.sub(r"\s+", "-", text).lstrip("0123456789-")


def _fence(line: str) -> str | None:
    match = re.match(r"\s*(`{3,}|~{3,})", line)
    return match.group(1) if match else None


def split_sections(markdown: str) -> tuple[str, str, list[tuple[str, str]]]:
    """A page as its title, the text before the first ``##`` and its ``##`` sections
    ``(heading, body)``; a ``##`` inside a code fence is not a heading."""
    lines = markdown.splitlines(keepends=True)
    title = lines[0][2:].strip() if lines and lines[0].startswith("# ") else ""
    intro: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    fence = ""
    for line in lines[1:] if title else lines:
        mark = _fence(line)
        if mark:
            if not fence:
                fence = mark
            elif (
                line.strip()[0] == fence[0]
                and line.strip() == fence[0] * len(line.strip())
                and len(line.strip()) >= len(fence)
            ):
                fence = ""
        if not fence and line.startswith("## "):
            sections.append((line[3:].strip(), []))
            continue
        (sections[-1][1] if sections else intro).append(line)
    return title, "".join(intro), [(heading, "".join(body)) for heading, body in sections]


def page_description(body: str, limit: int = 160) -> str:
    """The first prose paragraph as plain text, cut at a word near ``limit`` characters."""
    for block in re.split(r"\n\s*\n", body):
        block = block.strip()
        if not block or block.startswith(("#", "|", "```", "~~~", "- ", "* ", ">", "<", "!", ":::", "1.")):
            continue
        text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", block)
        text = re.sub(r"[`*_]", "", " ".join(text.split()))
        if len(text) <= limit:
            return text
        return text[: limit - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return ""


def first_sentence(markdown: str) -> str:
    """The first sentence of the first paragraph, as plain text."""
    description = page_description(markdown, 400)
    match = re.match(r"(.+?[.!?])(\s|$)", description)
    return match.group(1) if match else description


def demote(markdown: str, levels: int = 1) -> str:
    """Headings of level 3 and deeper move up ``levels`` levels (never above ``##``); headings
    inside code fences stay."""
    out, fence = [], ""
    for line in markdown.splitlines(keepends=True):
        mark = _fence(line)
        if mark:
            fence = "" if fence and line.strip() == fence else (fence or mark)
            out.append(line)
            continue
        match = re.match(r"(#{3,6}) ", line)
        if not fence and match:
            hashes = max(2, len(match.group(1)) - levels)
            line = "#" * hashes + line[len(match.group(1)) :]
        out.append(line)
    return "".join(out)


def header(title: str, description: str = "", **extra: Any) -> str:
    """A Quarto front matter. JSON values are YAML too, so no YAML library is needed."""
    data: dict[str, Any] = {"title": title}
    if description:
        data["description"] = description
    data.update(extra)
    lines = [f"{key}: {json.dumps(value, ensure_ascii=False)}" for key, value in data.items()]
    return "---\n" + "\n".join(lines) + "\n---\n\n"


def html_block(block: str) -> str:
    """Raw HTML for a Quarto page."""
    return "\n```{=html}\n" + block + "\n```\n"


def faq_cards(markdown: str) -> str:
    """A FAQ page's questions as folding cards (DesignForge ``site-qa``), as on the platform's FAQ:
    each ``### question`` under a ``## group``, or each ``## question`` of a page without groups,
    with its answer inside. Code spans in a question stay code; the answers stay Markdown."""
    level = "###" if re.search(r"^### ", markdown, re.M) else "##"
    question = re.compile(rf"^{level} ([^\n]+)\n+(.*?)(?=^#{{2,3}} |\Z)", re.S | re.M)

    def card(match: re.Match[str]) -> str:
        title = re.sub(r"`([^`]+)`", r"<code>\1</code>", escape(match.group(1).strip(), quote=False))
        anchor = slug(match.group(1))
        return (
            f'<details class="site-card site-qa" id="{anchor}">\n<summary>{title}</summary>\n\n'
            f"{match.group(2).strip()}\n\n</details>\n\n"
        )

    return question.sub(card, markdown)


# --------------------------------------------------------------------------- pages and links


Target = Callable[[str, str], "tuple[str | None, str] | None"]


@dataclass(frozen=True)
class Docs:
    """Which repository files are pages of the site, and where.

    ``root`` is the repository. A file under ``docs/`` is the page at the same path below
    ``docs/``, except under ``internal``. ``root_pages`` and ``generated`` name other files
    (``README.md``, ``STATUS.md``...) and their site path; ``generated_pages`` are site paths the
    build writes, which a link may name before they exist. ``special`` decides first for a path
    below ``docs/`` (a pack page cut into type pages, say): a site path, or None to go on.
    """

    root: Path
    repository: str
    root_pages: Mapping[str, str] = field(default_factory=dict)
    generated: Mapping[str, str] = field(default_factory=dict)
    generated_pages: frozenset[str] = frozenset()
    internal: tuple[str, ...] = ()
    special: Callable[[str], str | None] | None = None
    branch: str = "main"

    @property
    def docs(self) -> Path:
        return Path(self.root) / "docs"

    def published(self, path: str) -> str | None:
        """The site path of the repository file ``path``; None when it is not a page of the site."""
        if path in self.root_pages:
            return self.root_pages[path]
        if path in self.generated:
            return self.generated[path]
        if not path.startswith("docs/") or (self.internal and path.startswith(self.internal)):
            return None
        relative = path[len("docs/") :]
        if relative in self.generated_pages:
            return relative
        if self.special is not None:
            found = self.special(relative)
            if found is not None:
                return found
        if not relative.endswith(".md"):
            return None
        return relative if (self.docs / relative).is_file() else None

    def github_url(self, path: str) -> str:
        kind = "tree" if path.endswith("/") or "." not in posixpath.basename(path) else "blob"
        return f"{self.repository}/{kind}/{self.branch}/{path.strip('/')}"

    def rewrite(self, text: str, source: str, here: str, target: Target | None = None) -> str:
        """Rewrite the relative links of ``source`` (a repository path) for the page at ``here``
        (a site path). ``target(path, anchor)`` may send a link elsewhere (a section that became a
        page of its own); it returns ``(site path or None, anchor)``, or None to use
        :meth:`published`. Code blocks, and links written inside code spans, are left alone."""

        def fix(match: re.Match[str]) -> str:
            label, href = match.group(1), match.group(2)
            if SCHEME.match(href) or href.startswith(("#", "{")):
                return match.group(0)
            path, _, anchor = href.partition("#")
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))
            if resolved.startswith(".."):
                return match.group(0)
            found = target(resolved, anchor) if target else None
            site, anchor = found if found is not None else (self.published(resolved), anchor)
            suffix = "#" + anchor if anchor else ""
            if site is not None:
                return f"[{label}]({posixpath.relpath(site, posixpath.dirname(here) or '.')}{suffix})"
            return f"[{label}]({self.github_url(resolved)}{suffix})"

        def line_links(line: str) -> str:
            # A link whose text is code ([`x`](x.md)) is a link; a link written inside code is not.
            spans = [code.span() for code in CODE_SPAN.finditer(line)]
            return LINK.sub(lambda m: m.group(0) if any(a < m.start() < b for a, b in spans) else fix(m), line)

        out, fence = [], ""
        for line in text.splitlines(keepends=True):
            mark = _fence(line)
            if mark:
                if not fence:
                    fence = mark
                elif line.strip() == fence:
                    fence = ""
                out.append(line)
                continue
            out.append(line if fence else line_links(line))
        return "".join(out)

    def pages(self) -> Iterable[tuple[str, str]]:
        """``(repository path, site path)`` of every Markdown file that is a page of the site."""
        sources = [*sorted(self.docs.rglob("*.md")), *(Path(self.root) / p for p in self.root_pages)]
        for source in sources:
            if not source.is_file():
                continue
            path = source.relative_to(self.root).as_posix()
            site = self.published(path)
            if site is not None and path not in self.generated:
                yield path, site


# --------------------------------------------------------------------------- generated pages


def _options(parser: argparse.ArgumentParser) -> str:
    rows = []
    for action in parser._actions:  # noqa: SLF001 - argparse has no public list
        if isinstance(action, (argparse._HelpAction, argparse._SubParsersAction)):  # noqa: SLF001
            continue
        if action.help == argparse.SUPPRESS:
            continue
        name = ", ".join(action.option_strings) or action.dest
        choices = f" One of {', '.join(f'`{c}`' for c in action.choices)}." if action.choices else ""
        default = (
            f" Default `{action.default}`."
            if action.default not in (None, False, argparse.SUPPRESS, []) and action.option_strings
            else ""
        )
        text = (action.help or "").replace("|", "\\|").replace("%(default)s", str(action.default))
        rows.append(f"| `{name}` | {text}{choices}{default} |")
    return ("| Argument | What it does |\n| --- | --- |\n" + "\n".join(rows) + "\n") if rows else ""


def _sentence(text: str | None) -> str:
    text = (text or "").strip()
    if not text:
        return ""
    text = text[0].upper() + text[1:]
    return text if text.endswith((".", "!", "?")) else text + "."


def commands_page(
    parser: argparse.ArgumentParser, program: str, intro: str, instead: Mapping[str, str] | None = None
) -> str:
    """Every command of ``program`` with its usage and options, from its own argument parser.

    ``intro`` is the Markdown under the title. ``instead`` gives, for a command name, the Markdown
    that stands for its options (a command whose options live in a guide)."""
    instead = instead or {}
    parts = [
        header("Commands", f"Every {program} command with its usage and options, read from the command itself."),
        intro.strip() + "\n",
    ]

    def walk(node: argparse.ArgumentParser, prefix: str) -> None:
        for action in node._actions:  # noqa: SLF001
            if not isinstance(action, argparse._SubParsersAction):  # noqa: SLF001
                continue
            helps = {choice.dest: choice.help for choice in action._choices_actions}  # noqa: SLF001
            for name, sub in action.choices.items():
                full = f"{prefix} {name}"
                level = "###" if prefix.count(" ") else "##"
                if name in instead:
                    parts.append(f"\n{level} `{full}`\n\n{_sentence(helps.get(name))} {instead[name]}\n")
                    continue
                if any(isinstance(a, argparse._SubParsersAction) for a in sub._actions):  # noqa: SLF001
                    parts.append(f"\n{level} `{full}`\n\n{_sentence(helps.get(name))}\n")
                    walk(sub, full)
                    continue
                usage = " ".join(sub.format_usage().split()).replace("usage: ", "")
                parts.append(
                    f"\n{level} `{full}`\n\n{_sentence(helps.get(name))}\n\n```text\n{usage}\n```\n\n" + _options(sub)
                )

    usage = " ".join(parser.format_usage().split()).replace("usage: ", "")
    if not any(isinstance(a, argparse._SubParsersAction) for a in parser._actions):  # noqa: SLF001
        parts.append(f"\n## `{program}`\n\n```text\n{usage}\n```\n\n" + _options(parser))
    walk(parser, program)
    return "\n".join(parts)


def redirect_pages(site_url: str, table: Mapping[str, tuple[str, Mapping[str, str]]]) -> dict[str, str]:
    """A page at each old address of ``table`` (``old -> (new, {old section id: new address})``),
    every address relative to ``site_url``. The page sends the reader to the new page, or to the
    new place of the section named after ``#``; without scripts, a meta refresh does."""
    base = site_url if site_url.endswith("/") else site_url + "/"
    pages = {}
    for old, (new, anchors) in table.items():
        target = base + new
        mapping = json.dumps({k: base + v for k, v in anchors.items()})
        pages[old] = (
            '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            f'<title>Moved: {escape(new)}</title>\n<link rel="canonical" href="{escape(target)}">\n'
            '<meta name="robots" content="noindex">\n'
            f"<script>(function(){{var m={mapping};var h=location.hash.slice(1);"
            f'location.replace(m[h]||("{target}"+location.hash));}})();</script>\n'
            f'<noscript><meta http-equiv="refresh" content="0; url={escape(target)}"></noscript>\n'
            "</head>\n<body>\n"
            f'<p>This page moved: <a href="{escape(target)}">{escape(target)}</a>.</p>\n</body>\n</html>\n'
        )
    return pages


def check_links(out: Path) -> list[str]:
    """Every relative link of the pages under ``out`` (Markdown and Quarto sources, not ``_`` or
    ``.`` folders) that names no page or file of the site, as ``page: link``."""
    out = Path(out)
    problems = []
    for page in sorted([*out.rglob("*.md"), *out.rglob("*.qmd")]):
        if any(part.startswith(("_", ".")) for part in page.relative_to(out).parts):
            continue
        text = page.read_text(encoding="utf-8")
        text = re.sub(r"```(?!\{=html\}).*?```", "", text, flags=re.S)
        text = re.sub(r"`[^`\n]*`", "", text)
        targets = [m.group(2) for m in LINK.finditer(text)] + [a or b for a, b in HREF.findall(text)]
        for href in targets:
            if SCHEME.match(href) or href.startswith(("#", "{")):
                continue
            path = href.split("#")[0]
            if not path:
                continue
            target = (page.parent / path).resolve()
            candidates = [target]
            if target.suffix == ".html":
                candidates += [target.with_suffix(".qmd"), target.with_suffix(".md")]
            if path.endswith("/"):
                candidates += [target / "index.qmd", target / "index.md"]
            if not any(c.exists() for c in candidates):
                problems.append(f"{page.relative_to(out)}: {href}")
    return problems


def chrome_script(module: str, function: str = "apply_chrome") -> str:
    """Quarto's post-render step, written beside ``_quarto.yml``: it puts the repository root on
    the path and calls ``module.function(site folder)``."""
    return (
        "# Quarto's post-render step: the template's chrome on every page (DesignForge DF-DEC-014).\n"
        "import os\nimport sys\nfrom pathlib import Path\n\n"
        "sys.path.insert(0, str(Path(__file__).resolve().parents[1]))\n"
        f"from {module} import {function}  # noqa: E402\n\n"
        f'{function}(Path(os.environ.get("QUARTO_PROJECT_OUTPUT_DIR", "_site")))\n'
    )


def not_found_page(title: str) -> str:
    """The 404 page: search the site or go home."""
    return (
        '---\ntitle: "Page not found"\n'
        f"description: {json.dumps(f'This page is not on the {title} site.')}\n"
        "search: false\nsitemap: false\n---\n\n"
        "The address may be old or mistyped. Search the site, or go back to the home page.\n\n"
        "::: {.site-actions}\n"
        '<button class="site-btn" type="button" data-handbook-search>Search the site</button>\n'
        "[Home](index.qmd){.site-btn .site-btn-ghost}\n:::\n"
    )


def write_files(out: Path, files: Mapping[str, str]) -> int:
    """Write ``files`` (site path -> text) under ``out``; the number written."""
    out = Path(out)
    for path, text in files.items():
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return len(files)
