import json

from coreforge.cli import main
from coreforge.coverage import check_coverage, suggested_floor


def _report(tmp_path, percent):
    path = tmp_path / "coverage.json"
    path.write_text(json.dumps({"totals": {"percent_covered": percent, "covered_lines": 9, "num_statements": 10}}))
    return path


def _codes(result):
    return [problem.code for problem in result.problems]


def test_suggested_floor_rounds_down_to_five():
    assert [suggested_floor(p) for p in (92.7, 90.0, 64.99, 3)] == [90, 90, 60, 0]


def test_below_floor_fails(tmp_path):
    result = check_coverage(_report(tmp_path, 84.9), product="x", floor=85)
    assert not result.ok and _codes(result) == ["coverage-below-floor"]


def test_at_floor_passes_and_high_coverage_suggests_raising(tmp_path):
    assert check_coverage(_report(tmp_path, 86), product="x", floor=85).problems == []
    result = check_coverage(_report(tmp_path, 92), product="x", floor=85)
    assert result.ok and _codes(result) == ["coverage-floor-low"]


def test_no_floor_only_reports(tmp_path):
    result = check_coverage(_report(tmp_path, 71.3), product="x", floor=None)
    assert result.ok and _codes(result) == ["coverage-no-floor"]
    assert result.data["suggested_floor"] == 70


def test_unreadable_report(tmp_path):
    path = tmp_path / "coverage.json"
    path.write_text("{}")
    assert _codes(check_coverage(path, product="x", floor=50)) == ["coverage-report"]


def test_cli_reads_the_floor_from_the_registry(tmp_path, capsys):
    assert main(["coverage", str(_report(tmp_path, 89)), "--repo", "coreforge", "--registry", "sdlc/repos.json"]) == 1
    assert main(["coverage", str(_report(tmp_path, 89)), "--repo", "coreforge", "--floor", "80"]) == 0
