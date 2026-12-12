from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from coreforge.cli import main
from coreforge.currency import (
    FORBID,
    CurrencyConfig,
    Fact,
    SourceError,
    Stale,
    Statement,
    check_currency,
    read_source,
)


def _repo(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "1.2.0"\n', encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text("Install tool `1.2.0`.\nOld tool `1.1.0`.\n", encoding="utf-8")
    (tmp_path / "docs" / "guide.md").write_text(
        "Uses tool `1.0.0`.\n\n## History\n\nWas tool `0.9.0`.\nstatus: planned\n", encoding="utf-8"
    )
    (tmp_path / "CHANGELOG.md").write_text("tool `0.1.0`, status: planned\n", encoding="utf-8")
    return tmp_path


def test_read_source_formats(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "data.json").write_text(json.dumps({"a": {"b": "x"}}), encoding="utf-8")
    assert read_source(root, {"file": "pyproject.toml", "toml": "project.version"}) == "1.2.0"
    assert read_source(root, {"file": "data.json", "json": "a.b"}) == "x"
    assert read_source(root, {"file": "README.md", "regex": r"Install tool `(\S+)`"}) == "1.2.0"
    with pytest.raises(SourceError):
        read_source(root, {"file": "pyproject.toml", "toml": "project.missing"})
    with pytest.raises(SourceError):
        read_source(root, {"file": "absent.toml", "toml": "a"})


def test_statements_history_and_stale(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    fact = Fact("tool", frozenset({"1.2.0"}), "pyproject.toml")
    config = CurrencyConfig(
        facts={"tool": fact},
        statements=(
            Statement("tool", re.compile(r"tool `(\d+\.\d+\.\d+)`"), ("*.md", "docs/*.md"), stop_at_history=True),
        ),
        stale=Stale(("status: planned",)),
        history=frozenset({"CHANGELOG.md"}),
    )
    found = {(Path(p.file or "").name, p.line, p.code) for p in check_currency(root, config)}
    assert found == {
        ("README.md", 2, "doc-currency-version"),
        ("guide.md", 1, "doc-currency-version"),
        ("guide.md", 6, "doc-currency-stale"),
    }
    message = check_currency(root, config)[0].message
    assert message == "states tool 1.1.0; pyproject.toml says 1.2.0"


def test_forbid_mode(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "README.md").write_text("Book `alpha` `v1.0.0` and `beta` `v2.0.0`.\n", encoding="utf-8")
    fact = Fact("catalog", frozenset({"alpha"}), "catalog/catalog.json")
    statement = Statement("catalog", re.compile(r"`([a-z]+)` `(v[\d.]+)`"), ("README.md",), mode=FORBID)
    problems = check_currency(root, CurrencyConfig({"catalog": fact}, (statement,)))
    assert [p.message for p in problems] == ["states alpha, which only catalog/catalog.json may state"]


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _repo(tmp_path)
    (root / "doc-currency.toml").write_text(
        """
history = ["CHANGELOG.md"]

[facts.tool]
source = { file = "pyproject.toml", toml = "project.version" }

[[statements]]
fact = "tool"
pattern = 'tool `(\\d+\\.\\d+\\.\\d+)`'
files = ["README.md"]

[stale]
phrases = ["status: planned"]
""",
        encoding="utf-8",
    )
    assert main(["doc-currency", "--root", str(root), "--config", str(root / "doc-currency.toml"), "--json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["command"] == "doc-currency"
    assert [p["code"] for p in data["problems"]] == ["doc-currency-stale", "doc-currency-version"]
    (root / "doc-currency.toml").write_text(
        '[facts.tool]\nsource = { file = "nope.toml", toml = "a" }\n', encoding="utf-8"
    )
    assert main(["doc-currency", "--root", str(root), "--config", str(root / "doc-currency.toml")]) == 1
