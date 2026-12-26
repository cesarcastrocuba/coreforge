"""Architecture checks from the registry (PLAT-DEC-007): layers, uses, stdlib only."""

import json
from pathlib import Path

from coreforge.arch import check_architecture
from coreforge.cli import main
from coreforge.repos import check_registry, load_registry, parse_registry

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = load_registry(ROOT / "sdlc" / "repos.json")


def _registry(**changes):
    data = {
        "schema": "coreforge.repos/v1",
        "owner": "example",
        "tiers": {},
        "kinds": {"forge": {"tiers": []}, "hub": {"tiers": []}},
        "layers": [{"id": "base", "title": "Base"}, {"id": "products", "title": "Products"}],
        "repos": [
            {
                "name": "coreforge",
                "kind": "forge",
                "title": "C",
                "checks": ["c"],
                "layer": "base",
                "stdlib_only": True,
                "uses": ["python", "docforge"],
                "site_only": ["docforge"],
            },
            {
                "name": "docforge",
                "kind": "forge",
                "title": "D",
                "checks": ["c"],
                "layer": "products",
                "uses": ["python", "coreforge"],
            },
            {
                "name": "mediaforge",
                "kind": "forge",
                "title": "M",
                "checks": ["c"],
                "layer": "products",
                "uses": ["python"],
            },
        ],
    }
    data.update(changes)
    return data


def _write(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def _codes(result):
    return [problem.code for problem in result.problems]


def test_shipped_registry_places_every_forge_in_a_layer():
    assert check_registry(json.loads((ROOT / "sdlc" / "repos.json").read_text())).ok
    assert {name: REGISTRY.get(name).layer for name in REGISTRY.forges()} == {
        "coreforge": "base",
        "assistforge": "base",
        "designforge": "look",
        "diagramforge": "look",
        "handbookforge": "products",
        "docforge": "products",
        "mediaforge": "products",
    }


def test_declared_imports_pass(tmp_path):
    root = _write(tmp_path, {"src/docforge/a.py": "import coreforge.result\nfrom docforge import b\nimport json\n"})
    result = check_architecture(root, parse_registry(_registry()), "docforge")
    assert result.ok, result.problems
    assert result.data["imports"] == ["coreforge"]


def test_undeclared_and_upward_imports_fail(tmp_path):
    media = _write(tmp_path / "media", {"src/mediaforge/a.py": "import docforge\n"})
    core = _write(tmp_path / "core", {"src/coreforge/b.py": "def f():\n    import docforge\n"})
    registry = parse_registry(_registry())
    assert _codes(check_architecture(media, registry, "mediaforge")) == ["arch-undeclared-import"]
    # coreforge lists docforge only for its site, and docforge is a higher layer anyway.
    assert _codes(check_architecture(core, registry, "coreforge")) == ["arch-upward-import"]


def test_stdlib_only_allows_guarded_extras(tmp_path):
    root = _write(
        tmp_path,
        {
            "src/coreforge/ok.py": (
                "from __future__ import annotations\nimport json\nfrom typing import TYPE_CHECKING\n"
                "if TYPE_CHECKING:\n    import yaml\n"
                "try:\n    import markdown\nexcept ImportError as exc:\n    raise ImportError('extra') from exc\n"
                "def f():\n    import playwright\n"
            ),
            "src/coreforge/bad.py": "import requests\n",
        },
    )
    result = check_architecture(root, parse_registry(_registry()), "coreforge")
    assert [(p.code, p.file) for p in result.problems] == [("arch-stdlib-only", "src/coreforge/bad.py")]


def test_local_rules_are_listed_and_must_exist(tmp_path):
    root = _write(
        tmp_path,
        {
            "pyproject.toml": "[tool.coreforge.arch]\nrules = ['tests/test_boundary.py', 'tests/gone.py']\n",
            "tests/test_boundary.py": "",
        },
    )
    result = check_architecture(root, parse_registry(_registry()), "docforge")
    assert _codes(result) == ["arch-rule-missing"]
    assert result.data["rules"] == ["tests/test_boundary.py", "tests/gone.py"]


def test_unknown_repository(tmp_path):
    assert _codes(check_architecture(tmp_path, parse_registry(_registry()), "nope")) == ["arch-registry"]


def test_registry_rejects_upward_uses_and_cycles():
    data = _registry()
    data["repos"][0]["site_only"] = []
    codes = _codes(check_registry(data))
    assert "repos-layer-upward" in codes and "repos-uses-cycle" in codes
    data = _registry()
    data["repos"][0]["site_only"] = ["mediaforge"]
    assert "repos-site-only" in _codes(check_registry(data))
    data = _registry()
    data["repos"][2]["layer"] = "nowhere"
    data["repos"][1]["coverage"] = {"floor": 120}
    assert {"repos-layer", "repos-coverage"} <= set(_codes(check_registry(data)))


def test_registry_checks_the_testing_table():
    data = _registry(testing={"types": {"unit": {}}, "kinds": {"forge": {"unit": "required", "fuzz": "maybe"}}})
    messages = [p.message for p in check_registry(data).problems]
    assert any("unknown test type 'fuzz'" in m for m in messages)
    assert any("'maybe' is not one of" in m for m in messages)


def test_cli_arch_check_this_repository(capsys):
    assert (
        main(
            [
                "arch-check",
                "--repo",
                "coreforge",
                "--root",
                str(ROOT),
                "--registry",
                str(ROOT / "sdlc" / "repos.json"),
                "--json",
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["data"]["layer"] == "base"


def test_cli_testing_lists_types_per_repository(capsys):
    assert main(["testing", "--registry", str(ROOT / "sdlc" / "repos.json"), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    rows = {row["repo"]: row for row in data["repos"]}
    assert rows["coreforge"]["coverage_floor"] == 85
    assert rows["handbook-sample-01"]["tests"]["content"] == "required"
    assert "input-safety" in data["types"]
