"""coreforge.projectsite: a forge site's Project pages, generated from data (CF-DEC-017)."""

from __future__ import annotations

import json

import pytest

from coreforge import projectsite as ps


@pytest.fixture
def project(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "forge"\nversion = "1.2.3"\n', encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n\n### Added\n\n- A thing.\n\n## [1.2.3]\n", encoding="utf-8"
    )
    (tmp_path / "STATUS.md").write_text("# Status\n\n## What's next\n\nShip the template.\n", encoding="utf-8")
    (tmp_path / "SECURITY.md").write_text(
        "# Security\n\n## Reporting\n\nUse this repository's **Security** tab.\n", encoding="utf-8"
    )
    (tmp_path / "README.md").write_text("# Forge\n\n## Licence\n\nMIT, see `LICENSE`.\n", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "decisions.md").write_text(
        "# Decisions\n\n| Id | Status | Decision |\n|---|---|---|\n| FG-DEC-001 | Approved | Use it. |\n",
        encoding="utf-8",
    )
    return ps.Project(repo="forge", title="Forge", root=tmp_path)


def fake(urls):
    def fetch(url, token=None):
        for key, value in urls.items():
            if key in url:
                if isinstance(value, Exception):
                    raise value
                return value
        raise OSError("offline")

    return fetch


def test_fetch_keeps_what_answered_and_names_what_did_not(project, tmp_path):
    register = (
        "| Id | Status | Decision |\n|---|---|---|\n| DF-DEC-001 | Approved | Owner decision: Forge uses it. More.|\n"
    )
    facts = ps.fetch_project(
        project,
        tmp_path / "out",
        fetch=fake(
            {
                "/repos/cesarcastrocuba/forge/releases": [
                    {
                        "tag_name": "v1.2.3",
                        "html_url": "u",
                        "body": "First. Second.",
                        "published_at": "2026-12-21T00:00:00Z",
                    }
                ],
                "/compare/": {"ahead_by": 2},
                "designforge/main/docs/decisions.md": register,
            }
        ),
        token="",
        log=lambda m: None,
    )
    assert facts["releases"][0]["tag"] == "v1.2.3" and facts["since_release"]["commits"] == 2
    assert facts["decisions"]["designforge"] == [
        {"id": "DF-DEC-001", "status": "Approved", "summary": "Forge uses it."}
    ]
    assert "forge" not in facts["decisions"]  # its own register is read from the checkout
    assert any(m.startswith("pulls:") for m in facts["missing"])
    assert ps.load_facts(tmp_path / "out") == json.loads((tmp_path / "out" / ps.FACTS).read_text(encoding="utf-8"))


def test_pages_come_from_the_checkout_and_say_what_was_not_checked(project, tmp_path):
    pages = ps.project_pages(project, tmp_path / "site", facts={})
    assert sorted(p.relative_to(tmp_path / "site").as_posix() for p in pages) == [
        "project/changelog.qmd",
        "project/decisions.qmd",
        "project/licences.qmd",
        "project/releases.qmd",
        "project/roadmap.qmd",
        "project/security.qmd",
        "project/status.qmd",
        "reference/dependencies.qmd",
    ]
    status = pages[tmp_path / "site" / "project/status.qmd"]
    assert "| Version in `main` | 1.2.3 |" in status and "Ship the template." in status
    assert "Not checked in this build" in status
    assert "### Added" in pages[tmp_path / "site" / "project/changelog.qmd"]
    decisions = pages[tmp_path / "site" / "project/decisions.qmd"]
    assert "FG-DEC-001" in decisions and "## Forge's register" in decisions
    assert "github.com/cesarcastrocuba/forge/security" in pages[tmp_path / "site" / "project/security.qmd"]
    assert (
        "[`LICENSE`](https://github.com/cesarcastrocuba/forge/blob/main/LICENSE)"
        in pages[tmp_path / "site" / "project/licences.qmd"]
    )


def test_roadmap_rows_name_the_product_and_link_the_platform(project):
    facts = {
        "gathered": "now",
        "roadmap": {
            "rows": [
                {
                    "column": "Planned",
                    "work": "See [testing](testing.md)",
                    "repositories": "Forge, CoreForge",
                    "state": "x",
                },
                {"column": "Done", "work": "Other", "repositories": "HandbookForge", "state": "y"},
            ]
        },
    }
    page = ps.roadmap_page(project, facts)
    assert "## Planned" in page and "## Done" not in page
    assert "(https://cesarcastrocuba.github.io/forge-platform/testing.html)" in page


def test_giscus_waits_for_discussions_and_the_app(project):
    assert ps.giscus(project, {"discussions": True}) == {}
    found = ps.giscus(project, {"discussions": True, "giscus": {"repo-id": "R", "category-id": "C"}})
    assert found["comments"]["giscus"]["repo"] == "cesarcastrocuba/forge"
