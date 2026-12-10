import json

from coreforge.ci import report, summary_markdown
from coreforge.cli import main
from coreforge.result import Result, Severity


def test_summary_limits_problems():
    result = Result("check", "demo")
    for i in range(5):
        result.add(f"c{i}", "bad")
    text = summary_markdown([result, Result("doctor", "demo")], limit=2)
    assert "| `demo check` | ❌ Failed | 5 | 0 |" in text
    assert "| `demo doctor` | ✅ OK | 0 | 0 |" in text
    assert "… and 3 more in the job log" in text


def test_report_appends_summary(tmp_path, capsys):
    summary = tmp_path / "summary.md"
    result = Result("check", "demo")
    result.add("w", "careful", Severity.WARNING)
    assert report([result], summary_path=summary)
    assert "careful" in summary.read_text()


def test_cli_release_check_and_build_info(tmp_path, capsys):
    (tmp_path / "CHANGELOG.md").write_text("## [0.2.0] - 2026-12-10\n\n- New.\n")
    notes = tmp_path / "notes.md"
    code = main(["release-check", "0.2.0", "--root", str(tmp_path), "--notes", str(notes), "--json"])
    assert code == 0
    assert notes.read_text() == "- New.\n"
    assert json.loads(capsys.readouterr().out)["ok"] is True
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "a.txt").write_text("a")
    assert main(["build-info", str(dist), "--version", "0.2.0", "--tool", "quarto=1.8.25"]) == 0
    assert main(["verify-checksums", str(dist)]) == 0
    (dist / "a.txt").write_text("b")
    assert main(["verify-checksums", str(dist)]) == 1


def test_cli_check_pins_and_errors(tmp_path, capsys):
    f = tmp_path / "requirements.txt"
    f.write_text("x @ git+https://github.com/o/x@main\n")
    assert main(["check-pins", str(f)]) == 1
    assert main(["check-pins", str(tmp_path / "missing.txt")]) == 2


def test_cli_ci_report(tmp_path, capsys):
    path = tmp_path / "r.json"
    result = Result("check", "demo")
    result.add("e", "bad", file="a.md")
    path.write_text(result.to_json())
    assert main(["ci-report", str(path)]) == 1
    assert "::error file=a.md,title=e::bad" in capsys.readouterr().out
