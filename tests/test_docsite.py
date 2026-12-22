import json
import shutil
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
    assert names == {
        "index.html",
        "contract.html",
        "site.css",
        "llms.txt",
        "robots.txt",
        "sitemap.xml",
        "search.json",
        "404.html",
    }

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
    # CoreForge's own site moved to the common Quarto template (CF-DEC-018); its former site.toml
    # still exercises the generator on the repository's real documents.
    repo = tmp_path / "repo"
    for part in ("sdlc", "docs", "assets"):
        shutil.copytree(ROOT / part, repo / part)
    for name in ("README.md", "LICENSE", "STATUS.md", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md"):
        shutil.copy(ROOT / name, repo / name)
    shutil.copy(ROOT / "tests" / "fixtures" / "coreforge-site.toml", repo / "site.toml")
    out = tmp_path / "site"
    assert docsite.main([str(repo / "site.toml"), "--out", str(out), "--no-git-dates"]) == 0
    assert (out / "index.html").is_file()
    pages = docsite.load_site(repo / "site.toml").pages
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


def test_a_theme_family_adds_the_menu_and_the_footer_line_and_replaces_the_platform_link(tmp_path):
    repo = _repo(tmp_path / "repo")
    config = repo / "site.toml"
    config.write_text(
        config.read_text(encoding="utf-8").replace('title = "Overview"', 'title = "Overview"\nnav = false')
        + '[[links]]\ntitle = "Forge Platform"\nurl = "https://e.org/platform/"\nicon = "signpost-split"\n',
        encoding="utf-8",
    )
    theme = tmp_path / "theme"
    theme.mkdir()
    (theme / "site.css").write_text("body{}", encoding="utf-8")
    (theme / "theme.json").write_text(
        json.dumps(
            {
                "family": {
                    "menu": "Forges",
                    "icon": "signpost-split",
                    "sites": [
                        {"title": "Forge Platform", "url": "https://e.org/platform/"},
                        {"title": "Tool", "url": "https://e.org/tool/"},
                    ],
                }
            }
        ),
        encoding="utf-8",
    )
    site = docsite.load_site(config)
    assert site.pages[0].nav is False
    family = docsite.read_family(theme)
    assert family is not None and [m.title for m in family.sites] == ["Forge Platform", "Tool"]
    html = docsite._page_html(site, site.pages[1], "<p>x</p>", "d", family=family)
    nav = html[html.index('<nav class="site-nav"') : html.index("</nav>")]
    assert "Overview" not in nav
    assert 'class="site-link"' not in nav
    assert '<li class="site-menu site-family"><details><summary><span>Forges</span>' in nav
    assert '<li><a href="https://e.org/tool/"><span>Tool</span></a></li>' in nav
    assert nav.index("site-family") < nav.index("site-source")
    footer = html[html.index('<footer class="site-footer">') :]
    assert '<span class="site-footer-family"><a href="https://e.org/platform/">Forge Platform</a>' in footer
    assert '<span aria-current="page">Tool</span></span>' in footer


def test_a_theme_without_family_reads_none(tmp_path):
    (tmp_path / "theme.json").write_text('{"credit": "x"}', encoding="utf-8")
    assert docsite.read_family(tmp_path) is None


def test_a_link_without_url_is_refused(tmp_path):
    repo = _repo(tmp_path / "repo")
    config = repo / "site.toml"
    config.write_text(config.read_text(encoding="utf-8") + '[[links]]\ntitle = "Nowhere"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="links"):
        docsite.load_site(config)


def _png(path: Path, width: int = 1200, height: int = 630) -> Path:
    header = b"\x89PNG\r\n\x1a\n" + (13).to_bytes(4, "big") + b"IHDR"
    path.write_bytes(header + width.to_bytes(4, "big") + height.to_bytes(4, "big") + b"\x08\x02\x00\x00\x00")
    return path


def test_every_page_names_the_site_and_a_twitter_card(tmp_path):
    repo = _repo(tmp_path / "repo")
    out = tmp_path / "out"
    docsite.build_site(docsite.load_site(repo / "site.toml"), out)
    for name in ("index.html", "contract.html"):
        page = (out / name).read_text(encoding="utf-8")
        assert '<meta property="og:site_name" content="Tool">' in page
        assert '<meta name="twitter:card" content="summary">' in page
        assert 'property="og:image"' not in page


def test_a_site_image_becomes_the_link_preview(tmp_path):
    repo = _repo(tmp_path / "repo")
    (repo / "assets").mkdir()
    _png(repo / "assets" / "og-image.png")
    config = repo / "site.toml"
    config.write_text(
        'image = "assets/og-image.png"\nimage_alt = "Tool: one thing"\n' + config.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    out = tmp_path / "out"
    written = docsite.build_site(docsite.load_site(config), out)
    assert out / "og-image.png" in written
    assert (out / "og-image.png").read_bytes() == (repo / "assets" / "og-image.png").read_bytes()
    page = (out / "contract.html").read_text(encoding="utf-8")
    assert '<meta property="og:image" content="https://e.org/tool/og-image.png">' in page
    assert '<meta property="og:image:width" content="1200">' in page
    assert '<meta property="og:image:height" content="630">' in page
    assert '<meta property="og:image:alt" content="Tool: one thing">' in page
    assert '<meta name="twitter:card" content="summary_large_image">' in page
    assert '<meta name="twitter:image" content="https://e.org/tool/og-image.png">' in page
    sitemap = (out / "sitemap.xml").read_text(encoding="utf-8")
    assert "og-image" not in sitemap


def test_the_image_must_be_an_existing_png(tmp_path):
    repo = _repo(tmp_path)
    config = repo / "site.toml"
    body = config.read_text(encoding="utf-8")
    config.write_text('image = "card.jpg"\n' + body, encoding="utf-8")
    with pytest.raises(ValueError, match="PNG"):
        docsite.load_site(config)
    config.write_text('image = "card.png"\n' + body, encoding="utf-8")
    with pytest.raises(ValueError, match="not found"):
        docsite.load_site(config)
    (repo / "card.png").write_text("not a png", encoding="utf-8")
    with pytest.raises(ValueError, match="not a PNG"):
        docsite.build_site(docsite.load_site(config), tmp_path / "out")


def test_lastmod_from_dates_a_generated_page(tmp_path):
    repo = _repo(tmp_path / "repo")
    config = repo / "site.toml"
    config.write_text(
        config.read_text(encoding="utf-8").replace(
            'source = "docs/contract.md"\n', 'source = "build/contract.md"\nlastmod_from = "docs/contract.md"\n'
        ),
        encoding="utf-8",
    )
    (repo / "build").mkdir()
    (repo / "build" / "contract.md").write_text("# Contract\n", encoding="utf-8")
    (repo / ".gitignore").write_text("build/\n", encoding="utf-8")

    def git(*args: str, date: str = "2026-01-02T00:00:00") -> None:
        env = {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date, "HOME": str(tmp_path), "PATH": "/usr/bin:/bin"}
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=env)

    git("init", "-q")
    git("-c", "user.name=t", "-c", "user.email=t@e.org", "add", ".")
    git("-c", "user.name=t", "-c", "user.email=t@e.org", "commit", "-q", "-m", "one")
    site = docsite.load_site(config)
    assert site.pages[1].lastmod_from == ("docs/contract.md",)
    out = tmp_path / "out"
    docsite.build_site(site, out, lastmod=docsite._git_lastmod(site))
    root = ElementTree.parse(out / "sitemap.xml").getroot()
    dates = {
        url.findtext(f"{{{SITEMAP_NAMESPACE}}}loc"): url.findtext(f"{{{SITEMAP_NAMESPACE}}}lastmod") for url in root
    }
    assert dates == {"https://e.org/tool/": "2026-01-02", "https://e.org/tool/build-contract.html": "2026-01-02"}


def test_lastmod_from_must_list_paths(tmp_path):
    repo = _repo(tmp_path)
    config = repo / "site.toml"
    config.write_text(
        config.read_text(encoding="utf-8").replace('title = "Contract"\n', 'title = "Contract"\nlastmod_from = [1]\n'),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="lastmod_from"):
        docsite.load_site(config)


def _themed(tmp_path: Path) -> Path:
    theme = tmp_path / "theme"
    theme.mkdir()
    (theme / "site.css").write_text("body{}", encoding="utf-8")
    (theme / "site.js").write_text("", encoding="utf-8")
    (theme / "theme.json").write_text(
        json.dumps({"credit": "Look", "scripts": ["site.js"], "icons": {"search": "<svg q/>", "list": "<svg m/>"}}),
        encoding="utf-8",
    )
    return theme


def test_a_leading_title_and_paragraph_become_the_hero_with_crumbs(tmp_path):
    repo = _repo(tmp_path / "repo")
    (repo / "docs" / "contract.md").write_text("# Contract\n\nWhat the tool promises.\n\n## Rules\n\nText.\n")
    text = (
        (repo / "site.toml")
        .read_text(encoding="utf-8")
        .replace('title = "Contract"\n', 'title = "Contract"\nmenu = "Reference"\n')
    )
    (repo / "site.toml").write_text(text, encoding="utf-8")
    out = tmp_path / "out"
    docsite.build_site(docsite.load_site(repo / "site.toml"), out)
    home = (out / "index.html").read_text(encoding="utf-8")
    assert (
        '<section class="site-hero site-hero-home"><div class="site-hero-in"><h1 id="tool">Tool</h1><p>The tool' in home
    )
    page = (out / "contract.html").read_text(encoding="utf-8")
    assert (
        '<nav class="site-crumbs" aria-label="Breadcrumb"><a href="index.html">Home</a><span>Reference</span>'
        '<span aria-current="page">Contract</span></nav><h1 id="contract">Contract</h1><p>What the tool promises.</p>'
    ) in page
    assert page.count("site-hero") == 2  # the band and its inner box, once


def test_a_generated_page_note_before_the_title_keeps_the_hero(tmp_path):
    repo = _repo(tmp_path / "repo")
    (repo / "docs" / "contract.md").write_text(
        "<!-- Generated by a tool; do not edit. -->\n\n# Contract\n\nWhat the tool promises.\n"
    )
    out = tmp_path / "out"
    docsite.build_site(docsite.load_site(repo / "site.toml"), out)
    page = (out / "contract.html").read_text(encoding="utf-8")
    assert '<section class="site-hero"><div class="site-hero-in"><nav class="site-crumbs"' in page
    assert '<h1 id="contract">Contract</h1><p>What the tool promises.</p></div></section>' in page


def test_a_page_keeps_its_own_hero_and_long_pages_get_contents(tmp_path):
    body = docsite.hero('<section class="site-hero"><h1>Mine</h1></section><p>x</p>', None, None)  # type: ignore[arg-type]
    assert body.startswith('<section class="site-hero"><h1>Mine</h1>')
    sections = "".join(f'<h2 id="s{n}">S{n}</h2><p>t</p>' for n in range(5))
    with_hero = '<section class="site-hero"><div>x</div></section>\n' + sections
    out = docsite.contents(with_hero)
    assert out.index("site-toc") > out.index("</section>")
    assert '<a href="#s4">S4</a>' in out
    assert "site-toc" not in docsite.contents(sections.replace('id="s4"', 'id="s4x"').replace("<h2", "<h3"))


def test_search_index_is_in_quarto_format(tmp_path):
    repo = _repo(tmp_path / "repo")
    out = tmp_path / "out"
    docsite.build_site(docsite.load_site(repo / "site.toml"), out)
    records = json.loads((out / "search.json").read_text(encoding="utf-8"))
    assert {"objectID", "href", "title", "section", "text"} == set(records[0])
    assert records[0]["href"] == "index.html" and "one thing" in records[0]["text"]
    assert {
        "objectID": "contract.html#rules",
        "href": "contract.html#rules",
        "title": "Contract",
        "section": "Rules",
        "text": "Back to the overview .",
    } in records


def test_theme_scripts_bring_the_header_tools_and_a_not_found_page(tmp_path):
    repo = _repo(tmp_path / "repo")
    out = tmp_path / "out"
    docsite.build_site(docsite.load_site(repo / "site.toml"), out, theme_dir=_themed(tmp_path))
    page = (out / "contract.html").read_text(encoding="utf-8")
    assert '<script src="site.js" defer></script>' in page
    assert "classList.add('js')" in page and page.index("classList.add('js')") < page.index('href="site.css"')
    assert '<meta name="quarto:offset" content="./">' in page
    assert 'data-handbook-search title="Search (Ctrl+K or /)" aria-label="Search"><svg q/></button>' in page
    assert 'aria-controls="site-nav"' in page and 'id="site-nav"' in page
    lost = (out / "404.html").read_text(encoding="utf-8")
    assert '<base href="https://e.org/tool/">' in lost and 'name="robots" content="noindex"' in lost
    assert "data-handbook-search>Search the site</button>" in lost and "canonical" not in lost
    assert "404.html" not in (out / "sitemap.xml").read_text(encoding="utf-8")


def test_a_theme_must_ship_the_scripts_it_lists(tmp_path):
    theme = _themed(tmp_path)
    (theme / "site.js").unlink()
    with pytest.raises(ValueError, match="missing scripts: site.js"):
        docsite.copy_theme(theme, tmp_path / "out")
