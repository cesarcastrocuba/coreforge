import json
from pathlib import Path

from coreforge.cli import main
from coreforge.stack import check_stack, expected_stack

ROOT = Path(__file__).resolve().parent.parent
CHECKOUT = "3d3c42e5aac5ba805825da76410c181273ba90b1"
OLD_CHECKOUT = "11d5960a326750d5838078e36cf38b85af677262"
QUARTO = "8a96df13519ee81fd526f2dfca5962811136661b"
REGISTRY = {
    "stack": {
        "python": {"minimum": "3.11", "ci": "3.12"},
        "quarto": "1.11.9",
        "runner": "ubuntu-24.04",
        "actions": {"actions/checkout": "v7.0.1", "quarto-dev/quarto-actions/setup": "v2.2.0"},
    },
    "repos": [{"name": "special", "stack": {"python": {"ci": "3.13"}}}],
}

GOOD = f"""jobs:
  build:
    runs-on: ubuntu-24.04
    strategy:
      matrix:
        os: [ubuntu-24.04]
    steps:
      - uses: actions/checkout@{CHECKOUT} # v7.0.1
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: "3.12"
      - name: Quarto
        uses: quarto-dev/quarto-actions/setup@{QUARTO} # v2.2.0
        with:
          version: "1.11.9"
  matrix:
    runs-on: ${{{{ matrix.os }}}}
    steps:
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: ${{{{ matrix.python }}}}
"""

BAD = f"""env:
  QUARTO_VERSION: "1.9.0"
jobs:
  build:
    runs-on: macos-15
    steps:
      - uses: actions/checkout@{OLD_CHECKOUT} # v4.4.0
      - uses: actions/checkout@{CHECKOUT} # v7.0.1
      - uses: some/action@{"a" * 40}
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: "3.10"
      - uses: quarto-dev/quarto-actions/setup@{QUARTO} # v2.2.0
      - run: echo next
"""


def _repo(tmp_path: Path, workflow: str, requires: str = ">=3.11") -> Path:
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text(workflow)
    (tmp_path / "pyproject.toml").write_text(f'[project]\nname = "x"\nrequires-python = "{requires}"\n')
    return tmp_path


def test_aligned_repository_passes(tmp_path):
    result = check_stack(_repo(tmp_path, GOOD), REGISTRY)
    assert result.ok, [p.message for p in result.problems]
    found = result.data["found"]
    assert found["python"] == ["3.12"]
    assert found["quarto"] == ["1.11.9"]
    assert found["runners"] == ["ubuntu-24.04"]
    assert found["actions"]["actions/checkout"] == ["v7.0.1"]
    assert found["requires_python"] == ">=3.11"


def test_drift_is_reported(tmp_path):
    result = check_stack(_repo(tmp_path, BAD, requires=">=3.10"), REGISTRY)
    codes = sorted(p.code for p in result.problems)
    assert codes == [
        "stack-action-mixed",
        "stack-action-old",
        "stack-action-unversioned",
        "stack-python",
        "stack-quarto",
        "stack-quarto-unpinned",
        "stack-requires-python",
        "stack-runner",
    ]


def test_nested_template_workflows_are_read(tmp_path):
    nested = tmp_path / "template" / "book" / ".github" / "workflows"
    nested.mkdir(parents=True)
    (nested / "ci.yml").write_text(BAD)
    assert not check_stack(tmp_path, REGISTRY).ok


def test_repository_override():
    assert expected_stack(REGISTRY, "special")["python"] == {"minimum": "3.11", "ci": "3.13"}
    assert expected_stack(REGISTRY, "other")["python"]["ci"] == "3.12"


def test_coreforge_matches_its_own_stack(capsys):
    assert (
        main(
            [
                "stack-check",
                "--registry",
                str(ROOT / "sdlc" / "repos.json"),
                "--root",
                str(ROOT),
                "--repo",
                "coreforge",
                "--json",
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] and data["data"]["expected"]["quarto"] == "1.11.9"
