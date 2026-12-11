import json
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

from coreforge import docsite
from coreforge.site import SITEMAP_NAMESPACE

ROOT = Path(__file__).resolve().parents[1]


def _repo(tmp_path: Path) -> Path:
    (tmp_path / "docs").mkdir(parents=True)
    (tmp_path / "README.md").write_text(
        "# Tool\n\nThe tool does one thing. See [the contract](docs/contract.md#rules), "
        "the [license](LICENSE) and [templates](sdlc/templates/).\n\n"
        "> [!WARNING]\n> Pin a **release**.\n\n| a | b |\n| - | - |\n| 1 | 2 |\n",
        encoding="utf-8",
    )
    (tmp_path / "docs" / "contract.md").write_text(
        "# Contract\n\n## Rules\n\nBack to the [overview](../README.md).\n", encoding="utf-8"
    )
    (tmp_path / "site.toml").write_text(
        'title = "Tool"\ndescription = "A tool."\nurl = "https://e.org/tool"\n'
        'repository = "https://github.com/o/tool"\nfooter = "Code: MIT"\n'
        '[[pages]]\nsource = "README.md"\ntitle = "Overview"\n'
        '[[pages]]\nsource = "docs/contract.md"\ntitle = "Contract"\n',
        encoding="utf-8",
    )
    return tmp_path


def test_load_site_names_outputs(tmp_path):
    site = docsite.load_site(_repo(tmp_path) / "site.toml")
    assert [p.output for p in site.pages] == ["index.html", "contract.html"]
    assert site.url == "https://e.org/tool/"


def test_load_site_rejects_missing_fields(tmp_path):
    (tmp_path / "site.toml").write_text('title = "T"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="description"):
        docsite.load_site(tmp_path / "site.toml")


def test_build_without_theme(tmp_path):
    repo = _repo(tmp_path / "repo")
    out = tmp_path / "out"
    site = docsite.load_site(repo / "site.toml")
    written = docsite.build_site(site, out, lastmod={"index.html": "2026-12-11"}.get)
    names = {p.relative_to(out).as_posix() for p in written}
    assert names == {"index.html", "contract.html", "site.css", "llms.txt", "robots.txt", "sitemap.xml"}

    index = (out / "index.html").read_text(encoding="utf-8")
    assert 'href="contract.html#rules"' in index
    assert 'href="https://github.com/o/tool/blob/main/LICENSE"' in index
    assert 'href="https://github.com/o/tool/tree/main/sdlc/templates/"' in index
    assert '<div class="callout callout-warning"' in index and "<strong>release</strong>" in index
    assert "<table>" in index
    assert '<a href="index.html" aria-current="page"><span>Overview</span></a>' in index
    assert '<a class="site-source" href="https://github.com/o/tool"><span>Source</span></a>' in index
    assert '<p class="site-footer-links">Code: MIT · <a href="https://github.com/o/tool">Source</a>' in index
    assert "site-footer-lead" not in index and "site-menu" not in index
    assert '<meta name="description" content="The tool does one thing.' in index
    assert '"@type":"WebSite"' in index and 'property="og:url"' in index
    assert 'rel="icon"' not in index

    contract = (out / "contract.html").read_text(encoding="utf-8")
    assert 'href="index.html"' in contract and "BreadcrumbList" in contract

    llms = (out / "llms.txt").read_text(encoding="utf-8")
    assert llms.startswith("# Tool\n\n> A tool.\n")
    assert "- [Contract](https://e.org/tool/contract.html)" in llms

    root = ElementTree.parse(out / "sitemap.xml").getroot()
    ns = f"{{{SITEMAP_NAMESPACE}}}"
    got = {u.findtext(f"{ns}loc"): u.findtext(f"{ns}lastmod") for u in root.findall(f"{ns}url")}
    assert got == {"https://e.org/tool/": "2026-12-11", "https://e.org/tool/contract.html": None}


def test_build_with_a_site_theme(tmp_path):
    repo = _repo(tmp_path / "repo")
    theme = tmp_path / "theme"
    (theme / "fonts").mkdir(parents=True)
    (theme / "site.css").write_text("body{color:red}", encoding="utf-8")
    (theme / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (theme / "fonts" / "a.woff2").write_bytes(b"wOF2")
    (theme / ".hidden").write_text("x", encoding="utf-8")
    icons = {"house": "<svg h/>", "github": "<svg g/>", "chevron-down": "<svg c/>"}
    (theme / "theme.json").write_text(json.dumps({"credit": "Theme: Handbook", "icons": icons}), encoding="utf-8")
    out = tmp_path / "out"
    docsite.build_site(docsite.load_site(repo / "site.toml"), out, theme_dir=theme)
    assert (out / "site.css").read_text(encoding="utf-8") == "body{color:red}"
    assert (out / "fonts" / "a.woff2").read_bytes() == b"wOF2"
    assert not (out / ".hidden").exists() and not (out / "theme.json").exists()
    index = (out / "index.html").read_text(encoding="utf-8")
    assert 'rel="icon" href="favicon.svg"' in index
    assert '<a href="llms.txt">llms.txt</a> · Theme: Handbook</p>' in index
    assert "<svg g/><span>Source</span>" in index
    with pytest.raises(ValueError, match="site.css"):
        docsite.build_site(docsite.load_site(repo / "site.toml"), out, theme_dir=tmp_path / "repo")


def test_icons_menus_and_footer_lead(tmp_path):
    repo = _repo(tmp_path / "repo")
    (repo / "docs" / "more.md").write_text("# More\n", encoding="utf-8")
    config = repo / "site.toml"
    config.write_text(
        config.read_text(encoding="utf-8")
        .replace('footer = "Code: MIT"', 'footer = "Code: MIT"\nlead = "Tool <one>"')
        .replace('title = "Overview"', 'title = "Overview"\nicon = "house"')
        .replace('title = "Contract"', 'title = "Contract"\nmenu = "Reference"\nicon = "book"')
        + '[[pages]]\nsource = "docs/more.md"\ntitle = "More"\nmenu = "Reference"\n',
        encoding="utf-8",
    )
    site = docsite.load_site(config)
    assert [(p.icon, p.menu) for p in site.pages] == [("house", ""), ("book", "Reference"), ("", "Reference")]
    icons = {"house": "<svg h/>", "book": "<svg b/>", "chevron-down": "<svg c/>"}
    html = docsite._page_html(site, site.pages[2], "<p>x</p>", "d", icons=icons)
    assert '<a href="index.html"><svg h/><span>Overview</span></a>' in html
    assert (
        '<li class="site-menu"><details><summary><svg b/><span>Reference</span><svg class="site-chevron" c/>'
        '</summary><ul><li><a href="contract.html"><svg b/><span>Contract</span></a></li>'
        '<li><a href="more.html" aria-current="page"><span>More</span></a></li></ul></details></li>'
    ) in html
    assert '<p class="site-footer-lead">Tool &lt;one&gt;</p>' in html


def test_cli_builds_this_repository_site(tmp_path):
    out = tmp_path / "site"
    assert docsite.main([str(ROOT / "site.toml"), "--out", str(out), "--no-git-dates"]) == 0
    assert (out / "index.html").is_file()
    pages = docsite.load_site(ROOT / "site.toml").pages
    for page in pages:
        html = (out / page.output).read_text(encoding="utf-8")
        for target in ("contract.md", "decisions.md", "README.md"):
            assert f'href="{target}' not in html, (page.output, target)
    result = subprocess.run(
        [sys.executable, "-m", "coreforge.docsite", "--help"], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0


def test_links_to_other_sites_come_after_the_pages(tmp_path):
    repo = _repo(tmp_path / "repo")
    config = repo / "site.toml"
    config.write_text(
        config.read_text(encoding="utf-8")
        + '[[links]]\ntitle = "Forge Platform"\nurl = "https://e.org/platform/"\nicon = "signpost-split"\n',
        encoding="utf-8",
    )
    site = docsite.load_site(config)
    assert site.links == [docsite.NavLink("Forge Platform", "https://e.org/platform/", "signpost-split")]
    html = docsite._page_html(site, site.pages[0], "<p>x</p>", "d", icons={"signpost-split": "<svg s/>"})
    link = '<li><a class="site-link" href="https://e.org/platform/"><svg s/><span>Forge Platform</span></a></li>'
    assert link in html
    assert html.index('href="contract.html"') < html.index(link) < html.index('class="site-source"')


def test_a_link_without_url_is_refused(tmp_path):
    repo = _repo(tmp_path / "repo")
    config = repo / "site.toml"
    config.write_text(config.read_text(encoding="utf-8") + '[[links]]\ntitle = "Nowhere"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="links"):
        docsite.load_site(config)
