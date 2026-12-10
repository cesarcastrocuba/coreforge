import json

from coreforge.result import (
    EXIT_OK,
    EXIT_PROBLEMS,
    RESULT_SCHEMA,
    Problem,
    Result,
    Severity,
    exit_code,
    github_annotations,
    render_text,
)


def test_ok_ignores_warnings_and_info():
    result = Result("check", "demo")
    result.add("w", "careful", Severity.WARNING)
    result.add("i", "fyi", Severity.INFO)
    assert result.ok
    assert exit_code(result) == EXIT_OK
    result.add("e", "broken", file="a.md", line=3)
    assert not result.ok
    assert exit_code(result) == EXIT_PROBLEMS


def test_text_is_sorted_one_line_per_problem():
    result = Result("check", "demo")
    result.add("z", "second", file="b.md")
    result.add("a", "first", file="a.md", line=2)
    result.add("i", "hidden", Severity.INFO)
    lines = render_text(result).splitlines()
    assert lines == [
        "a.md:2: error[a]: first",
        "b.md: error[z]: second",
        "demo check: FAILED (2 error(s), 0 warning(s))",
    ]
    assert "hidden" in render_text(result, verbose=True)


def test_json_round_trip_is_stable():
    result = Result("doctor", "demo", data={"k": 1}, artifacts=["b", "a"])
    result.add("x", "msg", Severity.WARNING, file="f", line=1, ids=["n1"])
    doc = json.loads(result.to_json())
    assert doc["schema"] == RESULT_SCHEMA
    assert doc["ok"] is True
    assert doc["counts"] == {"error": 0, "warning": 1, "info": 0}
    assert doc["artifacts"] == ["a", "b"]
    again = Result.from_dict(doc)
    assert again.problems == result.problems
    assert again.to_json() == result.to_json()


def test_annotations_escape_properties_and_data():
    result = Result("check", "demo")
    result.extend([Problem("c,1", "line one\nline two 100%", Severity.WARNING, "dir/a:b.md", 4)])
    assert github_annotations(result) == (
        "::warning file=dir/a%3Ab.md,line=4,title=c%2C1::line one%0Aline two 100%25\n"
    )
    assert github_annotations(Result("check", "demo")) == ""
