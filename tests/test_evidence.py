from __future__ import annotations

import importlib.util
import shutil
import urllib.request
from pathlib import Path

import pytest

from coreforge import evidence
from coreforge.cli import main

MINIMAL_PDF = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 72 72]>>endobj\n"
    b"trailer<</Root 1 0 R>>\n%%EOF\n"
)
HAS_BROWSER = importlib.util.find_spec("playwright") is not None


def test_screenshot_name() -> None:
    assert evidence.screenshot_name("index.html", "phone", "dark") == "index.phone.dark.png"
    assert evidence.screenshot_name("chapters/intro.html", "desktop", "light") == "chapters--intro.desktop.light.png"


def test_serve(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<p>ok</p>", encoding="utf-8")
    with evidence.serve(tmp_path) as base:
        assert urllib.request.urlopen(base + "index.html").read() == b"<p>ok</p>"


@pytest.mark.skipif(shutil.which("pdftoppm") is None, reason="pdftoppm not installed")
def test_pdf_to_png(tmp_path: Path) -> None:
    pdf = tmp_path / "doc.pdf"
    pdf.write_bytes(MINIMAL_PDF)
    pages = evidence.pdf_to_png(pdf, tmp_path / "out", dpi=36)
    assert [page.name for page in pages] == ["doc-1.png"]
    assert pages[0].read_bytes().startswith(b"\x89PNG")


def test_compare_needs_shared_names(tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    with pytest.raises(evidence.EvidenceError):
        evidence.compare(tmp_path / "a", tmp_path / "b", tmp_path / "c")


@pytest.mark.skipif(not HAS_BROWSER, reason="Playwright not installed")
def test_capture_compare_and_sheet(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir()
    one = {"desktop": (320, 200)}
    for label, text in (("before", "Hi"), ("after", "Hello world")):
        (site / "index.html").write_text(f"<h1>{text}</h1>", encoding="utf-8")
        with evidence.serve(site) as base:
            evidence.capture(base, ["index.html"], tmp_path / label, viewports=one, schemes=("light",))
    report = evidence.compare(tmp_path / "before", tmp_path / "after", tmp_path / "diff")
    assert 0 < report["index.desktop.light.png"]["ratio"] < 1
    assert (tmp_path / "diff" / "compare.json").is_file()
    sheet = evidence.contact_sheet([("a", tmp_path / "before" / "index.desktop.light.png")], tmp_path / "sheet.png")
    assert sheet.read_bytes().startswith(b"\x89PNG")
    assert (
        main(["evidence", "compare", str(tmp_path / "before"), str(tmp_path / "after"), "--out", str(tmp_path / "d2")])
        == 0
    )


def test_cli_reports_missing_tools(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: None)
    assert main(["evidence", "pdf", str(tmp_path / "x.pdf"), "--out", str(tmp_path / "o")]) == 1
