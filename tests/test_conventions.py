import pytest

from coreforge.conventions import (
    Conventions,
    check_branch,
    check_commit_message,
    check_header,
    check_tag,
    commit_subject,
    load_conventions,
)


def codes(result):
    return sorted(p.code for p in result.problems)


@pytest.mark.parametrize("name", ["feat/xref-checker", "fix/portal-search", "dependabot/pip/x-1.0", "ci/a.b_c-1"])
def test_good_branches(name):
    assert check_branch(name).ok


@pytest.mark.parametrize("name", ["main", "Feature/x", "feat/", "feat/Upper", "wip/thing"])
def test_bad_branches(name):
    assert codes(check_branch(name)) == ["branch-name"]


def test_tool_prefix_hint_and_length():
    result = check_branch("claude/project-thread-abc")
    assert "Tool prefixes are not types" in result.problems[0].message
    assert codes(check_branch("feat/" + "x" * 60)) == ["branch-too-long"]


def test_headers():
    assert check_header("fix(portal): keep the search box visible").ok
    assert check_header("feat!: drop python 3.10").ok
    assert codes(check_header("Fix the thing")) == ["title"]
    assert codes(check_header("fix(Portal): x y z")) == ["title-scope"]
    assert codes(check_header("docs: " + "x" * 100)) == ["title-too-long"]
    warn = check_header("docs: end with a period.")
    assert warn.ok and codes(warn) == ["title-period"]


def test_commit_messages():
    assert check_commit_message("# comment\n\nfix: correct latency figure\n\nBody.\n").ok
    assert check_commit_message("Merge branch 'main' into feat/x\n").ok
    assert check_commit_message("fixup! fix: thing\n").ok
    assert codes(check_commit_message("updated stuff\n")) == ["commit"]
    assert codes(check_commit_message("fix: thing\nbody right away\n")) == ["commit-body"]
    assert commit_subject("# only comments\n") is None


def test_tags():
    assert check_tag("v1.2.3").ok
    assert codes(check_tag("1.2.3")) == ["tag"]
    assert codes(check_tag("v1.2.3-rc.1")) == ["tag"]
    assert check_tag("v1.2.3-rc.1", Conventions(allow_prerelease_tags=True)).ok


def test_load_conventions(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[tool.coreforge.conventions]\nextra-types = ["spec", "golden"]\nbranch-max = 30\n'
    )
    conventions = load_conventions(tmp_path)
    assert "spec" in conventions.types and "feat" in conventions.types
    assert conventions.branch_max == 30
    assert check_branch("spec/new-load-path", conventions).ok
    assert load_conventions(tmp_path / "missing") == Conventions()
