"""Documentation that CI verifies: generated blocks, commands, links, docs-touched and the audit issues."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from coreforge.cli import main
from coreforge.docs import (
    check_blocks,
    check_commands,
    check_docs_touched,
    check_links,
    docs_check,
    help_commands,
    invocations,
    shell_lines,
    sync_issues,
)

REGISTRY: dict[str, Any] = {
    "schema": "coreforge.repos/v1",
    "owner": "acme",
    "stack": {"python": {"minimum": "3.14", "ci": "3.14"}, "forges": {"coreforge": {"version": "v1.0.0"}}},
    "layers": [{"id": "base", "title": "Base"}, {"id": "products", "title": "Products"}],
    "testing": {
        "types": {"unit": {"title": "Unit", "checks": "Functions alone"}},
        "kinds": {"forge": {"unit": "required"}},
    },
    "repos": [
        {"name": "coreforge", "kind": "forge", "title": "CoreForge", "status": "active", "layer": "base"},
        {
            "name": "tool",
            "kind": "forge",
            "title": "Tool",
            "status": "active",
            "layer": "products",
            "site": "https://acme.example/tool/",
            "uses": ["python", "coreforge"],
            "coverage": {"floor": 80},
        },
        {"name": "home", "kind": "platform", "title": "Home", "status": "active", "site": "https://acme.example/"},
    ],
}

SHA = "a" * 40


def _repo(tmp_path: Path, readme: str) -> Path:
    root = tmp_path / "tool"
    (root / ".github" / "workflows").mkdir(parents=True)
    (root / "pyproject.toml").write_text('[project]\nname = "tool"\nversion = "2.0.0"\n', encoding="utf-8")
    (root / "requirements.txt").write_text(f"coreforge @ git+https://github.com/acme/coreforge@{SHA} # v1.0.0\n")
    (root / "README.md").write_text(readme, encoding="utf-8")
    return root


def _block(name: str) -> str:
    return f"<!-- coreforge:{name}:begin -->\nold\n<!-- coreforge:{name}:end -->"


def test_blocks_are_reported_stale_then_written(tmp_path: Path) -> None:
    root = _repo(tmp_path, f"# Tool\n\n{_block('versions')}\n\n{_block('links')}\n\n{_block('testing')}\n")
    stale = check_blocks(root, REGISTRY, "tool")
    assert [p.code for p in stale.problems] == ["docs-block-stale"] * 3

    written = check_blocks(root, REGISTRY, "tool", write=True)
    assert written.data["written"] == ["README.md"]
    text = (root / "README.md").read_text(encoding="utf-8")
    assert "| Tool (this repository) | 2.0.0 |" in text
    assert "| CoreForge | v1.0.0 |" in text
    assert "- Site: <https://acme.example/tool/>" in text
    assert "- Platform: [Home](https://acme.example/)" in text
    assert "Layer: Products; coverage floor: 80 %" in text
    assert "| Unit | required | Functions alone |" in text
    assert check_blocks(root, REGISTRY, "tool").ok


def test_unknown_block_and_contributing_stack_block(tmp_path: Path) -> None:
    root = _repo(tmp_path, _block("nope") + "\n")
    (root / "CONTRIBUTING.md").write_text(_block("stack") + "\n", encoding="utf-8")
    result = check_blocks(root, REGISTRY, "tool")
    assert [(p.code, p.file) for p in result.problems] == [("docs-block-unknown", "README.md")]


def test_history_files_are_not_checked(tmp_path: Path) -> None:
    root = _repo(tmp_path, "# Tool\n")
    (root / "CHANGELOG.md").write_text(_block("versions") + "\n", encoding="utf-8")
    assert check_blocks(root, REGISTRY, "tool").data["blocks"] == 0


def test_shell_lines_and_invocations(tmp_path: Path) -> None:
    doc = tmp_path / "a.md"
    doc.write_text(
        "```bash\n$ uv run tool build --out x \\\n  --fast\nTOOL=1 tool --root . check\n"
        "tool skip  # coreforge: no-check\n```\n\n```python\ntool python\n```\n\n"
        "```bash coreforge: no-check\ntool never\n```\n",
        encoding="utf-8",
    )
    lines = shell_lines(doc)
    assert lines == [(2, "uv run tool build --out x --fast"), (4, "TOOL=1 tool --root . check")]
    assert invocations(lines[0][1], ["tool"]) == [("tool", ["build", "=x"], ["--fast", "--out"])]
    assert invocations(lines[1][1], ["tool"]) == [("tool", ["check"], ["--root"])]
    assert invocations("echo hi && tool run --x", ["tool"]) == [("tool", ["run"], ["--x"])]
    assert invocations("other run", ["tool"]) == []


def test_help_commands_argparse_and_rich() -> None:
    argparse_help = "usage: tool [-h] {build,check} ...\n\npositional arguments:\n  {build,check}\n    build\n"
    assert help_commands(argparse_help) == {"build", "check"}
    rich = "Usage: tool [OPTIONS] COMMAND\n\n╭─ Commands ─────╮\n│ build   Build. │\n│ new     New.   │\n╰────────────────╯\n"
    assert help_commands(rich) == {"build", "new"}
    assert help_commands("Usage: tool prep [OPTIONS] {slug}\n╭─ Arguments ─╮\n│ slug │\n╰─╯\n") is None


def test_check_commands_against_help(tmp_path: Path) -> None:
    root = tmp_path / "r"
    root.mkdir()
    (root / "README.md").write_text(
        "```bash\ntool build --fast\ntool nosuch\ntool build --slow\ngone run\n```\n", encoding="utf-8"
    )
    helps = {
        ("tool",): "usage: tool {build}\n\npositional arguments:\n  {build}\n",
        ("tool", "build"): "usage: tool build [--fast] PATH\n",
    }
    result = check_commands(
        root, ["tool", "gone"], runner=lambda cmd: helps.get(tuple(cmd)), available=lambda cli: cli == "tool"
    )
    codes = sorted(p.code for p in result.problems)
    assert codes == ["doc-command-option", "doc-command-skipped", "doc-command-unknown"]
    assert result.data["skipped"] == ["gone"]


def test_links_between_repositories(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        "[ok](https://github.com/acme/coreforge/blob/main/docs/a.md)\n"
        "[gone](https://github.com/acme/coreforge/tree/main/old/)\n"
        "[self](https://github.com/acme/tool/blob/main/README.md)\n"
        "[selfgone](https://github.com/acme/tool/blob/main/nope.md)\n"
        "[pinned](https://github.com/acme/coreforge/blob/v1.0.0/old.md)\n"
        "[other](https://github.com/someone/coreforge/blob/main/old.md)\n",
    )
    result = check_links(root, REGISTRY, "tool", {"coreforge": {"docs", "docs/a.md"}})
    missing = sorted(p.message.split(" (")[0] for p in result.problems if p.code == "doc-link-missing")
    assert missing == ["coreforge has no 'old' on main", "tool has no 'nope.md' on main"]
    skipped = check_links(root, REGISTRY, "tool", {})
    assert any(p.code == "doc-link-skipped" for p in skipped.problems)


def test_docs_check_requires_doc_currency(tmp_path: Path) -> None:
    root = _repo(tmp_path, "# Tool\n")
    result = docs_check(root, REGISTRY, "tool", commands=False)
    assert [p.code for p in result.problems if p.severity == "error"] == ["docs-currency-missing"]
    (root / "doc-currency.toml").write_text(
        '[facts.version]\nsource = { file = "pyproject.toml", toml = "project.version" }\n\n'
        '[[statements]]\nfact = "version"\npattern = \'Tool `(\\d+\\.\\d+\\.\\d+)`\'\nfiles = ["README.md"]\n',
        encoding="utf-8",
    )
    (root / "README.md").write_text("# Tool\n\nTool `1.0.0` is current.\n", encoding="utf-8")
    result = docs_check(root, REGISTRY, "tool", commands=False)
    assert [(p.code, p.file) for p in result.problems if p.severity == "error"] == [
        ("doc-currency-version", "README.md")
    ]


def test_docs_touched() -> None:
    assert check_docs_touched(["src/x.py", "README.md"], "").ok
    assert check_docs_touched(["tests/test_x.py"], "").ok
    missing = check_docs_touched(["src/x.py"], "## Summary\nfix")
    assert [p.code for p in missing.problems] == ["docs-not-touched"]
    assert check_docs_touched(["src/x.py"], "Docs: not needed because it is an internal refactor").ok
    assert check_docs_touched([".github/workflows/ci.yml"], "- Docs: n/a, only a CI timeout").ok


def test_sync_issues_creates_updates_and_closes() -> None:
    calls: list[tuple[str, str, Any]] = []

    def http(method: str, url: str, payload: Any) -> Any:
        calls.append((method, url, payload))
        if method == "GET":
            return [
                {"number": 5, "title": "docs-audit: clean-now"},
                {"number": 6, "title": "docs-audit: still"},
            ]
        return {}

    problem = {"code": "docs-block-stale", "message": "the versions block | differs", "file": "README.md", "line": 3}
    actions = sync_issues(
        "acme/coreforge", {"clean-now": [], "still": [problem], "new": [problem], "fine": []}, owner="acme", http=http
    )
    assert actions == {"clean-now": "closed", "fine": "clean", "new": "created", "still": "updated"}
    created = next(payload for method, _, payload in calls if method == "POST")
    assert created["title"] == "docs-audit: new"
    assert "`README.md:3`" in created["body"] and "\\|" in created["body"]


def test_cli_docs_blocks_write_and_check(tmp_path: Path) -> None:
    root = _repo(tmp_path, f"{_block('links')}\n")
    registry = tmp_path / "repos.json"
    registry.write_text(json.dumps(REGISTRY), encoding="utf-8")
    args = ["--registry", str(registry), "--repo", "tool", "--root", str(root)]
    assert main(["docs-blocks", *args]) == 1
    assert main(["docs-blocks", *args, "--write"]) == 0
    assert main(["docs-blocks", *args]) == 0


def test_cli_docs_touched_with_files(tmp_path: Path) -> None:
    body = tmp_path / "body.md"
    body.write_text("nothing", encoding="utf-8")
    assert main(["docs-touched", "--file", "src/a.py", "--body-file", str(body)]) == 1
    assert main(["docs-touched", "--file", "src/a.py", "--file", "docs/a.md", "--body-file", str(body)]) == 0


def test_cli_doc_links_reads_own_repository(tmp_path: Path) -> None:
    root = _repo(tmp_path, "[x](https://github.com/acme/tool/blob/main/missing.md)\n")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    registry = tmp_path / "repos.json"
    registry.write_text(json.dumps(REGISTRY), encoding="utf-8")
    assert main(["doc-links", "--registry", str(registry), "--repo", "tool", "--root", str(root)]) == 1


def test_markers_in_prose_are_text(tmp_path: Path) -> None:
    root = _repo(tmp_path, "Between `<!-- coreforge:links:begin -->` and `<!-- coreforge:links:end -->`.\n")
    assert check_blocks(root, REGISTRY, "tool", write=True).data == {"blocks": 0, "written": []}
