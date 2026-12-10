import sys

from coreforge.doctor import Requirement, parse_version, run_doctor, tool_versions


def fake_runner(output):
    return lambda argv: output


def test_parse_version():
    assert parse_version("Quarto 1.8.25") == (1, 8, 25)
    assert parse_version("no digits") is None


def test_missing_required_is_error_and_optional_is_warning():
    reqs = [
        Requirement("definitely-not-a-tool-xyz", "rendering"),
        Requirement("also-not-a-tool-xyz", "previews", required=False),
    ]
    result = run_doctor("demo", reqs)
    codes = sorted((p.code, p.severity.value) for p in result.problems)
    assert codes == [("missing-optional", "warning"), ("missing-required", "error")]
    assert not result.ok


def test_found_binary_reports_version_and_minimum():
    py = sys.executable.rsplit("/", 1)[-1]
    result = run_doctor("demo", [Requirement(py, "scripts", minimum="99.0")], runner=fake_runner("Python 3.12.4"))
    assert [p.code for p in result.problems] == ["version-too-old"]
    assert tool_versions(result)[py] == "3.12.4"
    assert "python" in tool_versions(result)


def test_python_module_probe():
    result = run_doctor("demo", [Requirement("json", "parsing", kind="python")])
    assert result.ok
    assert result.data["tools"]["json"]["found"] is True
