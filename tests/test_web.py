import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from xml.etree import ElementTree

import pytest

from coreforge.cli import main
from coreforge.contrast import Pair, check_contrast, contrast_ratio, parse_hex
from coreforge.site import (
    SITEMAP_NAMESPACE,
    Link,
    add_head_metadata,
    breadcrumb_ld,
    hidden_site_paths,
    json_ld_script,
    llms_txt,
    page_url,
    robots_txt,
    stamp_sitemap,
    website_ld,
)
from coreforge.sitecheck import (
    SiteCheckError,
    check_built_site,
    check_site,
    insecure_assets,
    local_assets,
    normalize_base,
)

NS = f"{{{SITEMAP_NAMESPACE}}}"


def test_llms_txt_shape():
    text = llms_txt(
        "Handbook [Hub]",
        "Open handbooks,\n published as releases.",
        [
            ("Handbooks", [Link("Book [1]", "https://x/b1.md", "Version 1.0.\nMarkdown.")]),
            ("Empty", []),
            ("Optional", [Link("Guide", "https://x/guide")]),
        ],
        details="Each entry is one file.",
    )
    assert text.splitlines()[:5] == [
        "# Handbook (Hub)",
        "",
        "> Open handbooks, published as releases.",
        "",
        "Each entry is one file.",
    ]
    assert "- [Book (1)](https://x/b1.md): Version 1.0. Markdown." in text
    assert "## Empty" not in text
    assert "- [Guide](https://x/guide)\n" in text


def test_llms_txt_keeps_an_empty_section_with_a_sentence():
    text = llms_txt("Hub", "Books.", [("Handbooks", [])], empty="No handbook is listed yet.")
    assert "## Handbooks\n\nNo handbook is listed yet.\n" in text


def test_robots_and_page_urls():
    assert robots_txt("https://e.org/site") == "User-agent: *\nAllow: /\nSitemap: https://e.org/site/sitemap.xml\n"
    assert page_url("https://e.org/s", "index.html") == "https://e.org/s/"
    assert page_url("https://e.org/s/", "docs/index.html") == "https://e.org/s/docs/"
    assert page_url("https://e.org/s/", "a.html") == "https://e.org/s/a.html"


def _site(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / ".hidden").mkdir()
    (tmp_path / "index.html").write_text("<html><head></head></html>")
    (tmp_path / "a.html").write_text("<html><head></head></html>")
    (tmp_path / "docs" / "index.html").write_text("<html></html>")
    (tmp_path / "old.html").write_text('<meta http-equiv="refresh" content="0; url=a.html">')
    (tmp_path / ".hidden" / "x.html").write_text("<html></html>")
    return tmp_path


def test_stamp_sitemap_lists_pages_and_dates(tmp_path):
    site = _site(tmp_path)
    (site / "sitemap.xml").write_text(
        f'<?xml version="1.0"?><urlset xmlns="{SITEMAP_NAMESPACE}">'
        "<url><loc>https://e.org/s/index.html</loc><lastmod>1999-01-01</lastmod></url></urlset>"
    )
    dates = {"index.html": "2026-12-01", "a.html": "2026-12-02"}
    listed = stamp_sitemap(site, site_url="https://e.org/s", lastmod=dates.get)
    assert listed == ["https://e.org/s/", "https://e.org/s/a.html", "https://e.org/s/docs/"]
    root = ElementTree.parse(site / "sitemap.xml").getroot()
    got = {u.findtext(f"{NS}loc"): u.findtext(f"{NS}lastmod") for u in root.findall(f"{NS}url")}
    assert got == {
        "https://e.org/s/": "2026-12-01",
        "https://e.org/s/a.html": "2026-12-02",
        "https://e.org/s/docs/": None,
    }
    # Running it again changes nothing.
    before = (site / "sitemap.xml").read_bytes()
    stamp_sitemap(site, site_url="https://e.org/s", lastmod=dates.get)
    assert (site / "sitemap.xml").read_bytes() == before


def test_stamp_sitemap_writes_a_new_one(tmp_path):
    site = _site(tmp_path)
    assert stamp_sitemap(site, site_url="https://e.org/") == [
        "https://e.org/a.html",
        "https://e.org/docs/",
        "https://e.org/",
    ]


def test_a_page_that_quotes_the_refresh_attribute_is_not_a_redirect(tmp_path):
    from coreforge.site import is_redirect

    quoted = '<html><head><title>C</title></head><body><code>http-equiv="refresh"</code></body></html>'
    assert not is_redirect(quoted)
    assert is_redirect("<html><head><META HTTP-EQUIV='Refresh' content='0; url=a.html'></head></html>")
    (tmp_path / "contract.html").write_text(quoted)
    assert stamp_sitemap(tmp_path, site_url="https://e.org/") == ["https://e.org/contract.html"]


def test_head_metadata_is_added_once():
    page = '<html><head><link rel="canonical" href="https://e.org/a.html"><meta property="og:title" content="A"></head></html>'
    ld = [
        website_ld("Hub", "https://e.org/", "Books"),
        breadcrumb_ld([("Hub", "https://e.org/"), ("A", "https://e.org/a.html")]),
    ]
    once = add_head_metadata(page, json_ld=ld)
    assert '<meta property="og:url" content="https://e.org/a.html">' in once
    assert '<meta property="og:type" content="website">' in once
    assert once.count("application/ld+json") == 2
    assert add_head_metadata(once, json_ld=ld) == once
    redirect = '<html><head><meta http-equiv="refresh" content="0"></head></html>'
    assert add_head_metadata(redirect, canonical="https://e.org/") == redirect


def test_head_metadata_with_explicit_canonical():
    out = add_head_metadata("<html><head></head></html>", canonical='https://e.org/?a="1"', og_type="book")
    assert '<link rel="canonical" href="https://e.org/?a=&quot;1&quot;">' in out
    assert 'content="book"' in out


def test_json_ld_script_cannot_close_early():
    script = json_ld_script({"name": "</script><b>"})
    assert script.count("</script>") == 1
    payload = script.removeprefix('<script type="application/ld+json">').removesuffix("</script>")
    assert json.loads(payload)["name"] == "</script><b>"


def test_hidden_site_paths():
    assert hidden_site_paths(["a.html", ".nojekyll", "x/.cache/y.js", "./b.html", "../c"]) == [
        ".nojekyll",
        "x/.cache/y.js",
    ]


def test_contrast():
    assert parse_hex("#fff") == (255, 255, 255)
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert contrast_ratio("#777777", "#ffffff") == pytest.approx(contrast_ratio("#ffffff", "#777777"))
    result = check_contrast(
        [Pair("text", "#222222", "#ffffff"), Pair("muted", "#999999", "#ffffff"), Pair("icon", "#949494", "#fff", 3.0)],
        file="tokens.json",
    )
    assert [p.ids for p in result.problems] == [("muted",)]
    assert result.problems[0].code == "contrast-low"
    assert set(result.data["ratios"]) == {"text", "muted", "icon"}
    with pytest.raises(ValueError):
        parse_hex("red")


def test_local_assets_same_origin_only():
    html = (
        '<link rel="stylesheet" href="css/a.css"><link rel="canonical" href="/x.html">'
        '<link rel="preload stylesheet" href="/b.css"><script src="https://cdn.example/x.js"></script>'
        '<script src="js/a.js#v"></script><img src="i.png">'
    )
    assert local_assets("https://e.org/s/p.html", html) == [
        "https://e.org/s/css/a.css",
        "https://e.org/b.css",
        "https://e.org/s/js/a.js",
        "https://e.org/s/i.png",
    ]


def test_check_site_with_a_fake_fetch():
    pages = {
        "https://e.org/": (200, b'<link rel="stylesheet" href="a.css"><script src="gone.js"></script>'),
        "https://e.org/a.css": (200, b""),
    }
    calls = []

    def get(url, timeout):
        calls.append(url)
        return pages.get(url, (404, b""))

    result = check_site("https://e.org", ["", "missing.html"], attempts=2, wait=0, get=get, sleep=lambda s: None)
    assert not result.ok
    assert sorted(p.code for p in result.problems) == ["site-asset-missing", "site-page-missing"]
    assert result.data == {"pages": 2, "assets": 2, "attempts": 2}


def test_check_site_refuses_plain_http():
    with pytest.raises(SiteCheckError):
        check_site("http://e.org/")
    with pytest.raises(SiteCheckError):
        check_site("https://e.org/", attempts=0)


def test_cli_site_check_against_a_local_server(tmp_path, capsys):
    (tmp_path / "index.html").write_text('<link rel="stylesheet" href="s.css"><img src="missing.png">')
    (tmp_path / "s.css").write_text("body{}")
    handler = partial(SimpleHTTPRequestHandler, directory=str(tmp_path))
    handler.log_message = lambda *args: None  # type: ignore[method-assign]
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/"
        code = main(["site-check", url, "--attempts", "1", "--json"])
    finally:
        server.shutdown()
    data = json.loads(capsys.readouterr().out)
    assert code == 1
    assert [p["code"] for p in data["problems"]] == ["site-asset-missing"]
    assert main(["site-check", "http://example.org/"]) == 2


def test_set_head_tags_replaces_managed_tags() -> None:
    from coreforge.site import HeadTag, serialize_json_ld, set_head_tags

    page = (
        '<html><head>\n  <meta name="description" content="old">\n  <meta property="og:title" content="T">\n'
        '  <meta property="og:image:width" content="1">\n'
        '<script type="application/ld+json">{}</script>\n</head><body><p>keep</p></body></html>'
    )
    result = set_head_tags(
        page,
        [HeadTag("name", "description", 'new "q"')],
        remove=[("property", "og:image:width")],
        json_ld=[{"@type": "Book", "name": "<A&B>"}],
    )
    assert result.endswith("</head><body><p>keep</p></body></html>")
    assert 'content="old"' not in result and "og:image:width" not in result
    assert '<meta property="og:title" content="T">' in result
    assert '  <meta name="description" content="new &quot;q&quot;">' in result
    assert serialize_json_ld({"@type": "Book", "name": "<A&B>"}) in result
    assert set_head_tags(page, [], json_ld=None).count("application/ld+json") == 1


def test_stamp_sitemap_exclude(tmp_path: Path) -> None:
    from coreforge.site import stamp_sitemap

    for name in ("index.html", "404.html", "site_libs/x.html", "a b.html"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("<p>x</p>", encoding="utf-8")
    seen: list[str] = []
    listed = stamp_sitemap(
        tmp_path,
        site_url="https://example.org/s",
        exclude=["404.html", "site_libs/"],
        lastmod=lambda rel: seen.append(rel) or "2026-12-12",
    )
    assert listed == ["https://example.org/s/a%20b.html", "https://example.org/s/"]
    assert "a b.html" in seen


def test_mixed_content_is_reported():
    html = (
        '<link rel="stylesheet" href="http://cdn.example/a.css">'
        '<script src="/ok.js"></script><img src="http://e.org/i.png"><a href="http://e.org/x">x</a>'
    )
    assert insecure_assets("https://e.org/p.html", html) == ["http://cdn.example/a.css", "http://e.org/i.png"]
    assert insecure_assets("http://localhost/p.html", html) == []

    def get(url, timeout):
        return (200, html.encode()) if url == "https://e.org/" else (200, b"")

    result = check_site("https://e.org", [""], attempts=1, get=get)
    assert [p.code for p in result.problems] == ["site-mixed-content", "site-mixed-content"]


def _built_site(root: Path) -> Path:
    site = root / "_site"
    (site / "css").mkdir(parents=True)
    (site / "empty").mkdir()
    (site / "index.html").write_text(
        '<link rel="stylesheet" href="/repo/css/s.css"><script src="js/missing.js"></script>'
        '<link rel="stylesheet" href="/designforge/theme.css"><img src="https://cdn.example/x.png">'
    )
    (site / "css" / "s.css").write_text("body{}")
    (site / "guide.html").write_text('<img src="../repo/css/s.css">')
    return site


def test_check_built_site_serves_the_folder_under_its_base(tmp_path: Path) -> None:
    site = _built_site(tmp_path)
    result = check_built_site(site, ["", "guide.html", "nope.html", "empty/"], base_path="repo", product="x")
    codes = sorted((p.code, p.file) for p in result.problems)
    assert codes == [
        ("site-asset-missing", "/"),
        ("site-page-missing", "empty/"),
        ("site-page-missing", "nope.html"),
    ]
    assert "js/missing.js" in result.problems[0].message
    # /repo/css/s.css is requested once; /designforge/ belongs to another site of the host.
    assert result.data["assets"] == 2 and result.data["outside"] == 1
    assert result.data["base"] == "/repo/"


def test_check_built_site_passes_a_complete_site(tmp_path: Path) -> None:
    site = _built_site(tmp_path)
    (site / "js").mkdir()
    (site / "js" / "missing.js").write_text("")
    assert check_built_site(site, ["", "guide.html"], base_path="/repo/").ok


def test_check_built_site_refuses_a_folder_without_a_home_page(tmp_path: Path) -> None:
    with pytest.raises(SiteCheckError):
        check_built_site(tmp_path)
    with pytest.raises(SiteCheckError):
        normalize_base("/a/../b/")
    assert normalize_base("") == "/" and normalize_base("/a//b") == "/a/b/"


def test_cli_site_check_dir(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    site = _built_site(tmp_path)
    code = main(["site-check", "--dir", str(site), "--base", "/repo/", "--page", "guide.html", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert code == 1
    assert [p["code"] for p in data["problems"]] == ["site-asset-missing"]
    assert main(["site-check"]) == 2
    assert main(["site-check", "https://e.org/", "--dir", str(site)]) == 2
