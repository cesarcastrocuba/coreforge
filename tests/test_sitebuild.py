from __future__ import annotations

import argparse
from pathlib import Path

from coreforge import sitebuild as sb


def test_split_sections_keeps_headings_inside_code_fences():
    text = "# Title\n\nIntro.\n\n## One\n\nA\n\n```md\n## not a heading\n```\n\n## Two\n\nB\n"
    title, intro, sections = sb.split_sections(text)
    assert title == "Title"
    assert intro.strip() == "Intro."
    assert [h for h, _ in sections] == ["One", "Two"]
    assert "## not a heading" in sections[0][1]


def test_slug_matches_pandoc_ids():
    assert sb.slug("From Mermaid or D2") == "from-mermaid-or-d2"
    assert sb.slug("2. A testable requirement") == "a-testable-requirement"
    assert sb.slug("What's next?") == "whats-next"


def test_page_description_and_first_sentence_skip_headings_and_lists():
    body = "## Heading\n\n- a list\n\nThe first [linked](x.md) paragraph. Then more.\n"
    assert sb.page_description(body) == "The first linked paragraph. Then more."
    assert sb.first_sentence(body) == "The first linked paragraph."
    long = "word " * 80
    cut = sb.page_description(long, 40)
    assert cut.endswith("…") and len(cut) <= 40
    assert sb.page_description("```\ncode\n```\n") == ""


def test_demote_moves_deep_headings_up_but_not_in_code():
    text = "### Three\n\n```\n### code\n```\n\n#### Four\n"
    out = sb.demote(text)
    assert out.startswith("## Three")
    assert "### code" in out
    assert "### Four" in out
    assert sb.demote("### Three\n", levels=3).startswith("## Three")


def test_header_is_yaml_front_matter():
    assert sb.header('A "quoted" title', "Text", search=False) == (
        '---\ntitle: "A \\"quoted\\" title"\ndescription: "Text"\nsearch: false\n---\n\n'
    )
    assert sb.header("T") == '---\ntitle: "T"\n---\n\n'
    assert "```{=html}" in sb.html_block("<p>x</p>")


def make_docs(tmp_path: Path, **extra) -> sb.Docs:
    (tmp_path / "docs" / "guides").mkdir(parents=True)
    (tmp_path / "docs" / "specs").mkdir()
    (tmp_path / "docs" / "guides" / "a.md").write_text("# A\n", encoding="utf-8")
    (tmp_path / "docs" / "specs" / "s.md").write_text("# S\n", encoding="utf-8")
    (tmp_path / "docs" / "decisions.md").write_text("# D\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# R\n", encoding="utf-8")
    return sb.Docs(
        root=tmp_path,
        repository="https://github.com/o/r",
        root_pages={"README.md": "getting-started.md"},
        generated={"docs/decisions.md": "project/decisions.qmd"},
        generated_pages=frozenset({"reference/commands.qmd"}),
        internal=("docs/specs/",),
        **extra,
    )


def test_docs_published_maps_repository_files_to_site_pages(tmp_path):
    docs = make_docs(tmp_path, special=lambda rel: "packs/x/index.md" if rel == "packs/x.md" else None)
    assert docs.published("README.md") == "getting-started.md"
    assert docs.published("docs/decisions.md") == "project/decisions.qmd"
    assert docs.published("docs/guides/a.md") == "guides/a.md"
    assert docs.published("docs/reference/commands.qmd") == "reference/commands.qmd"
    assert docs.published("docs/packs/x.md") == "packs/x/index.md"
    assert docs.published("docs/specs/s.md") is None
    assert docs.published("docs/guides/missing.md") is None
    assert docs.published("docs/image.png") is None
    assert docs.published("src/x.py") is None
    assert dict(docs.pages()) == {"docs/guides/a.md": "guides/a.md", "README.md": "getting-started.md"}


def test_rewrite_sends_pages_to_the_site_and_files_to_github(tmp_path):
    docs = make_docs(tmp_path)
    text = (
        "See [A](guides/a.md#step), [specs](specs/s.md), [code](../src/x.py), [dir](../src/),\n"
        "[web](https://example.com), [here](#top), [`x`](guides/a.md) and `[no](guides/a.md)`.\n"
        "```\n[kept](guides/a.md)\n```\n"
    )
    out = docs.rewrite(text, "docs/index.md", "get-started/overview.md")
    assert "[A](../guides/a.md#step)" in out
    assert "[specs](https://github.com/o/r/blob/main/docs/specs/s.md)" in out
    assert "[code](https://github.com/o/r/blob/main/src/x.py)" in out
    assert "[dir](https://github.com/o/r/tree/main/src)" in out
    assert "[web](https://example.com)" in out and "[here](#top)" in out
    assert "[`x`](../guides/a.md)" in out
    assert "`[no](guides/a.md)`" in out
    assert "[kept](guides/a.md)" in out
    assert docs.rewrite("[up](../../x.md)", "README.md", "a.md") == "[up](../../x.md)"


def test_rewrite_target_hook_can_send_a_section_to_its_own_page(tmp_path):
    docs = make_docs(tmp_path)

    def target(path: str, anchor: str):
        return ("packs/x/one.md", "") if (path, anchor) == ("docs/guides/a.md", "one") else None

    out = docs.rewrite("[1](guides/a.md#one) [2](guides/a.md#two)", "docs/x.md", "index.md", target)
    assert out == "[1](packs/x/one.md) [2](guides/a.md#two)"


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="tool")
    subs = top.add_subparsers(dest="command")
    one = subs.add_parser("one", help="do one thing")
    one.add_argument("path", help="the file | or folder")
    one.add_argument("--mode", choices=["a", "b"], default="a", help="how")
    one.add_argument("--quiet", action="store_true", help="say less")
    one.add_argument("--hidden", help=argparse.SUPPRESS)
    group = subs.add_parser("group", help="a group of commands")
    inner = group.add_subparsers(dest="inner")
    inner.add_parser("deep", help="a nested one.")
    subs.add_parser("guided", help="see the guide")
    return top


def test_commands_page_walks_the_parser():
    page = sb.commands_page(parser(), "tool", "Intro text.", instead={"guided": "Its options are in the guide."})
    assert page.startswith('---\ntitle: "Commands"')
    assert "Intro text." in page
    assert "## `tool one`\n\nDo one thing." in page
    assert "| `path` | the file \\| or folder |" in page
    assert "One of `a`, `b`. Default `a`." in page
    assert "--hidden" not in page
    assert "## `tool group`\n\nA group of commands." in page
    assert "### `tool group deep`\n\nA nested one." in page
    assert "## `tool guided`\n\nSee the guide. Its options are in the guide." in page


def test_commands_page_of_a_program_without_subcommands():
    single = argparse.ArgumentParser(prog="single")
    single.add_argument("--out", default="x", help="where")
    page = sb.commands_page(single, "single", "Intro.")
    assert "## `single`" in page and "| `--out` | where Default `x`. |" in page


def test_redirect_pages_keep_the_section():
    pages = sb.redirect_pages("https://s.io/site", {"old.html": ("new/page.html", {"part": "other.html#part"})})
    html = pages["old.html"]
    assert 'href="https://s.io/site/new/page.html"' in html
    assert '"part": "https://s.io/site/other.html#part"' in html
    assert "location.hash" in html and 'http-equiv="refresh"' in html


def test_check_links_reports_only_missing_targets(tmp_path):
    (tmp_path / "guides").mkdir()
    (tmp_path / "_theme").mkdir()
    (tmp_path / "index.qmd").write_text(
        "[ok](guides/a.md) [html](guides/a.html) [dir](guides/) [bad](nope.md) [web](https://x.io) [#](#a)\n"
        '<a href="guides/a.html">x</a> <img src="missing.png">\n```\n[code](gone.md)\n```\n`[span](gone.md)`\n',
        encoding="utf-8",
    )
    (tmp_path / "guides" / "a.md").write_text("[up](../index.qmd) [frag](#x)\n", encoding="utf-8")
    (tmp_path / "guides" / "index.md").write_text("", encoding="utf-8")
    (tmp_path / "_theme" / "x.md").write_text("[bad](nowhere.md)", encoding="utf-8")
    assert sb.check_links(tmp_path) == ["index.qmd: nope.md", "index.qmd: missing.png"]


def test_chrome_script_not_found_and_write_files(tmp_path):
    script = sb.chrome_script("docsite.build")
    assert "from docsite.build import apply_chrome" in script
    assert "QUARTO_PROJECT_OUTPUT_DIR" in script
    compile(script, "chrome.py", "exec")
    page = sb.not_found_page("CoreForge")
    assert "This page is not on the CoreForge site." in page and "index.qmd" in page
    assert sb.write_files(tmp_path, {"a/b.md": "x", "c.txt": "y"}) == 2
    assert (tmp_path / "a" / "b.md").read_text(encoding="utf-8") == "x"


def test_faq_questions_fold_into_cards_under_their_groups():
    from coreforge.sitebuild import faq_cards

    text = "Lead.\n\n## Using it\n\n### Can I use `x`?\n\nYes, see [x](x.md).\n\n### Why?\n\nBecause.\n"
    out = faq_cards(text)
    assert "## Using it" in out and "###" not in out
    assert '<details class="site-card site-qa" id="can-i-use-x">\n<summary>Can I use <code>x</code>?</summary>' in out
    assert "Yes, see [x](x.md).\n\n</details>" in out
    flat = faq_cards("## One?\n\nA.\n\n## Two?\n\nB.\n")
    assert flat.count("<details") == 2 and "## " not in flat
