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
    for page in pages.values():
        assert "## Description {#description}" in page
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
    assert page.count("## Description") == 1
    assert '<section class="site-col site-col-planned">' in page and "## Done" not in page
    assert 'href="https://cesarcastrocuba.github.io/forge-platform/testing.html"' in page


def test_done_rows_are_a_table_newest_first_with_the_rest_folded(project):
    rows = [
        {"column": "Done", "work": f"Work {n}", "repositories": "Forge", "state": "ok", "day": f"2026-12-{n:02d}"}
        for n in range(1, 11)
    ]
    page = ps.roadmap_page(project, {"gathered": "now", "roadmap": {"rows": rows}})
    assert "## Done" in page and "Open work" not in page
    assert page.index("Work 10") < page.index("Work 9") and "Show the other 2 done rows" in page


def test_decisions_are_rows_that_open_with_status_filters(project):
    register = (
        "Lead.\n\n| ID | Status | Decision | Rationale |\n| --- | --- | --- | --- |\n"
        "| FG-DEC-001 | Approved | Owner decision 2026-12-01 (card): use `it`. More. | Simple. |\n"
        "| FG-DEC-002 | Proposed | Owner request 2026-12-02: try [this](a.md). | Faster. |\n"
    )
    html = ps.decision_rows(register)
    assert html.index("FG-DEC-002") < html.index("FG-DEC-001")
    assert 'data-site-filter="Approved"' in html and "All · 2" in html
    assert "<code>it</code>" in html and "<strong>Why:</strong> Simple." in html
    assert '<span class="site-dec-text">Use <code>it</code>.</span>' in html and "\n" not in html.strip("`{=html}\n")


def test_links_inside_the_decision_rows_point_to_github(project):
    (project.root / "docs" / "decisions.md").write_text(
        "# Decisions\n\n| Id | Status | Decision |\n|---|---|---|\n"
        "| FG-DEC-001 | Approved | Use the contract ([`contract.md`](contract.md)). |\n",
        encoding="utf-8",
    )
    page = ps.decisions_page(project, {"gathered": "now", "decisions": {}})
    assert 'href="https://github.com/cesarcastrocuba/forge/blob/main/docs/contract.md"' in page
    assert 'href="contract.md"' not in page


def test_a_decision_preamble_with_quotes_and_colons_is_left_out():
    text = 'Owner approvals 2026-12-30 (sketch: "do it: all", card "A"): the catalogue grows. More.'
    assert ps._decision_first(text) == "The catalogue grows."
    assert ps._decision_first("Use it. More.") == "Use it."


def test_release_summary_is_the_first_item_without_headings():
    notes = "### Fixed\n\n- units: the key stands beside the columns,\n  one entry per line.\n- Other."
    assert ps.release_summary(notes) == "The key stands beside the columns, one entry per line."
    assert ps.release_summary("feat: a thing by @me in https://x/pull/3") == "A thing"


def test_giscus_waits_for_discussions_and_the_app(project):
    assert ps.giscus(project, {"discussions": True}) == {}
    found = ps.giscus(project, {"discussions": True, "giscus": {"repo-id": "R", "category-id": "C"}})
    assert found["comments"]["giscus"]["repo"] == "cesarcastrocuba/forge"


def _github(project):
    """Every source answering, as GitHub, the platform and CoreForge's registry would."""
    run = {"status": "completed", "event": "push", "updated_at": "2026-12-20T10:00:00Z"}
    return fake(
        {
            ps.GISCUS_API: {"repositoryId": "R_1", "categories": [{"id": "C_9", "name": ps.GISCUS_CATEGORY}]},
            "/releases?per_page=100": [
                {
                    "tag_name": "v1.2.3",
                    "name": "Forge 1.2.3",
                    "published_at": "2026-12-18T10:02:28Z",
                    "html_url": "https://github.com/x/forge/releases/tag/v1.2.3",
                    "body": "# Notes\n\nA [page](docs/page.md).",
                },
                {"tag_name": "v1.3.0", "draft": True},
            ],
            "/compare/": {"ahead_by": 3},
            "/pulls?": [{"number": 7, "title": "feat: menu", "html_url": "https://github.com/x/forge/pull/7"}],
            "/actions/runs": {
                "workflow_runs": [
                    run | {"name": "CI", "conclusion": "success", "path": ".github/workflows/ci.yml", "html_url": "r1"},
                    run | {"name": "CI", "conclusion": "failure", "path": ".github/workflows/ci.yml", "html_url": "r0"},
                    run | {"name": "Graph", "conclusion": "success", "path": "dynamic/graph", "html_url": "r2"},
                ]
            },
            "roadmap.json": {
                "rows": [
                    {
                        "work": "Pages ([Testing](testing.md))",
                        "repositories": "Forge",
                        "column": "In progress",
                        "state": "Open.",
                    },
                    {"work": "Books", "repositories": "The books", "column": "Planned", "state": "Waiting."},
                ]
            },
            "sdlc/repos.json": {
                "stack": {"forges": {"coreforge": {"version": "v99.0.0", "sha": "abc"}}},
                "repos": [
                    {"name": "forge-cases", "title": "Cases", "site": "https://x/cases/", "uses": ["forge"]},
                    {"name": "other", "uses": ["python"]},
                ],
            },
            "designforge/main/docs/decisions.md": OSError("offline"),
            "/decisions.md": "| Id | Status | Decision |\n|---|---|---|\n"
            "| XF-DEC-001 | Approved | Owner decision: Forge draws ([testing](testing.md)). More. |\n"
            "| XF-DEC-002 | Approved | Nothing about it. |\n",
            "/repos/cesarcastrocuba/forge": {"has_discussions": True},
        }
    )


def test_every_page_shows_the_gathered_facts(project, tmp_path):
    from datetime import UTC, datetime

    facts = ps.fetch_project(
        project,
        tmp_path / "out",
        fetch=_github(project),
        token="",
        now=datetime(2026, 12, 20, 12, tzinfo=UTC),
        log=lambda m: None,
    )
    assert facts["gathered"] == "2026-12-20 12:00 UTC" and facts["discussions"] is True
    assert facts["runs"] == [{"workflow": "CI", "conclusion": "success", "date": "2026-12-20", "url": "r1"}]
    assert [r["tag"] for r in facts["releases"]] == ["v1.2.3"]
    assert "decisions designforge: OSError" in facts["missing"]
    deps = [
        {
            "name": "coreforge",
            "version": "0.24.0",
            "licence": "MIT",
            "direct": True,
            "commit": "f" * 40,
            "via": "forge",
        },
        {"name": "jsonschema", "version": "4.0", "licence": "MIT", "direct": False, "commit": "", "via": "x"},
    ]
    text = {p.relative_to(tmp_path).as_posix(): page for p, page in ps.project_pages(project, tmp_path, facts).items()}
    roadmap = text["project/roadmap.qmd"]
    assert 'Pages (<a href="https://cesarcastrocuba.github.io/forge-platform/testing.html">Testing</a>)' in roadmap
    assert "Books" not in roadmap
    assert (
        "[v1.2.3](https://github.com/x/forge/releases/tag/v1.2.3) | 2026\u201112\u201118 | A page. |"
        in text["project/releases.qmd"]
    )
    status = text["project/status.qmd"]
    assert (
        "| Commits on `main` since v1.2.3 | 3 |" in status
        and "[#7]" in status
        and 'href="r1"' in status
        and "site-dot-ok" in status
    )
    changelog = text["project/changelog.qmd"]
    assert "### Notes" in changelog and "A thing." in changelog
    decisions = text["project/decisions.qmd"]
    assert "FG-DEC-001" in decisions and "XF-DEC-001" in decisions and "XF-DEC-002" not in decisions
    assert "Not checked in this build" in decisions
    assert "[Cases](https://x/cases/)" in text["reference/dependencies.qmd"]
    table = ps.forges_table(project, facts, deps)
    assert "newer release: v99.0.0" in table and "fffffff" in table
    giscus = ps.giscus(project, facts)["comments"]["giscus"]
    assert giscus["repo"] == "cesarcastrocuba/forge" and giscus["repo-id"] == "R_1"
    assert ps.giscus(project, {}) == {}


def test_dependencies_read_the_installed_packages():
    deps = ps.dependencies("pytest")
    assert deps and deps[0]["direct"] and all(d["version"] for d in deps)
    assert ps.dependencies("") == [] and ps.dependencies("no-such-distribution-x") == []


def test_decision_rows_can_group_by_topic():
    register = (
        "| ID | Status | Decision | Rationale |\n| --- | --- | --- | --- |\n"
        "| FG-DEC-001 | Approved | Owner decision 2026-12-01: one. | A. |\n"
        "| FG-DEC-002 | Approved | Owner decision 2026-12-02: two. | B. |\n"
    )
    html = ps.decision_rows(register, groups={"FG-DEC-001": "Sites"}, label="Topic")
    assert "<span>Topic</span>" in html and 'data-site-filter="Sites"' in html
    assert 'data-site-filter="Other"' in html and 'data-site-filter="Approved"' not in html


def test_roadmap_board_draws_progress_and_can_leave_out_headings():
    rows = [
        {"column": "In progress", "work": "Ship", "repositories": "A", "state": "half", "met": 1, "total": 2},
        {"column": "Done", "work": "Old", "repositories": "B", "state": "ok", "day": "2026-12-01"},
    ]
    page = ps.roadmap_board(rows, "", headings=False, state_label="Conditions")
    assert '<span style="width:50%"></span>' in page and "1 of 2 done" in page
    assert "<summary>Conditions</summary>" in page and "## " not in page
    assert '<p class="site-eyebrow">Done · 1</p>' in page
    assert "## Open work" in ps.roadmap_board(rows, "") and "width:" not in ps.roadmap_board(rows[1:], "")
