import json

from coreforge.cli import main
from coreforge.scorecard import check_scorecard, summary_table


def _result(tmp_path, name, score, checks):
    path = tmp_path / f"{name}.json"
    path.write_text(
        json.dumps(
            {
                "repo": {"name": f"github.com/owner/{name}"},
                "score": score,
                "checks": [
                    {"name": check, "score": value, "reason": f"{check} reason"} for check, value in checks.items()
                ],
            }
        )
    )
    return path


def test_low_checks_warn_but_never_fail(tmp_path):
    report = _result(
        tmp_path, "forge", 6.4, {"Pinned-Dependencies": 10, "Token-Permissions": 3, "Branch-Protection": -1}
    )
    result = check_scorecard([report])
    assert result.ok
    assert [(p.code, p.severity) for p in result.problems] == [("scorecard-check-low", "warning")]
    assert "forge: Token-Permissions 3/10" in result.problems[0].message
    row = result.data["repos"][0]
    assert row["repo"] == "forge" and row["score"] == 6.4
    assert row["checks"]["Branch-Protection"] is None


def test_summary_lists_each_repository_sorted(tmp_path):
    reports = [
        _result(tmp_path, "zeta", 8.0, {"Fuzzing": 0}),
        _result(tmp_path, "alpha", -1, {"Maintained": 10}),
    ]
    table = summary_table(check_scorecard(reports))
    assert table.index("| alpha | – | none |") < table.index("| zeta | 8.0 | Fuzzing |")


def test_unreadable_result_is_an_error(tmp_path):
    broken = tmp_path / "broken.json"
    broken.write_text("{not json")
    missing_checks = tmp_path / "empty.json"
    missing_checks.write_text("{}")
    result = check_scorecard([broken, missing_checks])
    assert not result.ok
    assert [p.code for p in result.problems] == ["scorecard-report", "scorecard-report"]


def test_cli_writes_summary(tmp_path, capsys):
    report = _result(tmp_path, "forge", 7.0, {"SAST": 2})
    summary = tmp_path / "summary.md"
    assert main(["scorecard", str(report), "--summary", str(summary), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["data"]["repos"][0]["repo"] == "forge"
    assert "| forge | 7.0 | SAST |" in summary.read_text()
