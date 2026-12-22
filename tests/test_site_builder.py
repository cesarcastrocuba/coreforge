"""CoreForge's own site builder (``docsite/``): every page builds and every link resolves."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    pytest.importorskip("designforge.quartosite")
    pytest.importorskip("yaml")
    sys.path.insert(0, str(ROOT))
    try:
        from docsite import build
    finally:
        sys.path.remove(str(ROOT))
    out = tmp_path_factory.mktemp("docsite")
    build.build_site(out)
    assert build.check_site(out) == []
    return out


def test_every_section_of_the_two_references_is_on_a_page(site: Path) -> None:
    assert (site / "baseline" / "testing.qmd").is_file()
    assert (site / "baseline" / "package" / "sites.qmd").is_file()


def test_the_old_addresses_redirect(site: Path) -> None:
    for page in ("sdlc.html", "contract.html", "decisions.html"):
        assert "http-equiv" in (site / page).read_text(encoding="utf-8")


def test_the_generated_pages_follow_their_sources(site: Path) -> None:
    callers = (site / "examples" / "callers.qmd").read_text(encoding="utf-8")
    assert "DiagramForge" in callers
    commands = (site / "reference" / "commands.qmd").read_text(encoding="utf-8")
    assert "stack-check" in commands
