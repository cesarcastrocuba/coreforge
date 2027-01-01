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


# --- 0.12.0: exact pins, forges, uses and the generated docs block (CF-DEC-008) ---

from coreforge.repos import check_registry  # noqa: E402
from coreforge.stack import audit_markdown, audit_stack, render_stack_docs, write_stack_docs  # noqa: E402

CF_SHA = "a8d5c9485108c8bdeadc16af3aa26fd62b7f601f"
CF_OLD = "3af830b0000000000000000000000000000000aa"
DF_SHA = "cdae3d0b947494f027c8ebcd860365548dbcf1a9"
DOC_SHA = "52ee561d52eee1e980edf594a85e5c70136d146d"
UV = "d0cc045d04ccac9d8b7881df0226f9e82c39688e"
EXACT = {
    "owner": "cesarcastrocuba",
    "stack": {
        "python": {"minimum": "3.11", "ci": "3.12"},
        "quarto": "1.11.9",
        "uv": "0.13.14",
        "runner": "ubuntu-24.04",
        "actions": {
            "actions/checkout": {"version": "v7.0.1", "sha": CHECKOUT},
            "astral-sh/setup-uv": {"version": "v6.8.0", "sha": UV},
        },
        "forges": {
            "coreforge": {"version": "v0.11.0", "sha": CF_SHA},
            "designforge": {"version": "v0.4.1", "sha": DF_SHA},
            "docforge": {"version": "v0.5.3", "sha": DOC_SHA},
        },
    },
    "repos": [
        {"name": "product", "uses": ["python", "uv", "coreforge", "designforge"]},
        {"name": "cases", "uses": ["uv", "coreforge", "docforge"]},
    ],
}

PRODUCT_WORKFLOW = f"""jobs:
  hygiene:
    uses: cesarcastrocuba/coreforge/.github/workflows/reusable-hygiene.yml@{CF_SHA} # v0.11.0
  build:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@{CHECKOUT} # v7.0.1
      - uses: astral-sh/setup-uv@{UV} # v6.8.0
        with:
          version: "0.13.14"
          python-version: "3.12"
"""
PYPROJECT = f"""[project]
name = "product"
requires-python = ">=3.11"
dependencies = [
  "coreforge @ git+https://github.com/cesarcastrocuba/coreforge@{CF_SHA}", # v0.11.0
  "designforge @ git+https://github.com/cesarcastrocuba/designforge@{DF_SHA}", # v0.4.1
]
"""


def _product(tmp_path: Path, workflow: str = PRODUCT_WORKFLOW, pyproject: str = PYPROJECT) -> Path:
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text(workflow)
    (tmp_path / "pyproject.toml").write_text(pyproject)
    return tmp_path


def _codes(result) -> list[str]:
    return sorted(item.code for item in result.problems)


def test_product_matches_and_documents_its_stack(tmp_path):
    root = _product(tmp_path)
    assert _codes(check_stack(root, EXACT, repo="product")) == ["stack-docs-missing"]
    assert write_stack_docs(root, EXACT, repo="product") is True
    assert write_stack_docs(root, EXACT, repo="product") is False
    result = check_stack(root, EXACT, repo="product", exact=True)
    assert result.ok, result.problems
    assert result.data["uses"] == ["python", "uv", "coreforge", "designforge"]
    assert result.data["found"]["forges"] == {"coreforge": ["v0.11.0"], "designforge": ["v0.4.1"]}
    text = (root / "CONTRIBUTING.md").read_text()
    assert "| DesignForge | v0.4.1 |" in text and "| uv | 0.13.14 |" in text
    (root / "CONTRIBUTING.md").write_text(text.replace("v0.4.1 |", "v0.4.0 |"))
    assert _codes(check_stack(root, EXACT, repo="product")) == ["stack-docs-stale"]


def test_forge_pins_no_regression_and_exact(tmp_path):
    newer = "b" * 40
    pyproject = PYPROJECT.replace(f'{DF_SHA}", # v0.4.1', f'{newer}", # v0.4.2').replace(
        f'coreforge@{CF_SHA}", # v0.11.0', f'coreforge@{CF_OLD}", # v0.6.0'
    )
    root = _product(tmp_path, pyproject=pyproject)
    codes = _codes(check_stack(root, EXACT, repo="product", docs=False))
    assert codes == ["stack-forge-mixed", "stack-forge-old"]
    exact = _codes(check_stack(root, EXACT, repo="product", docs=False, exact=True))
    assert exact == ["stack-forge-drift", "stack-forge-drift", "stack-forge-mixed"]


def test_forge_pin_needs_version_and_registry_sha(tmp_path):
    pyproject = PYPROJECT.replace(f'{DF_SHA}", # v0.4.1', f'{"c" * 40}", # v0.4.1').replace('", # v0.11.0', '",')
    root = _product(tmp_path, pyproject=pyproject)
    assert _codes(check_stack(root, EXACT, repo="product", docs=False)) == [
        "stack-forge-sha",
        "stack-forge-unversioned",
    ]


def test_action_sha_drift_and_uv_unpinned(tmp_path):
    workflow = PRODUCT_WORKFLOW.replace(f"checkout@{CHECKOUT}", f"checkout@{'d' * 40}").replace(
        '          version: "0.13.14"\n', ""
    )
    root = _product(tmp_path, workflow=workflow)
    assert _codes(check_stack(root, EXACT, repo="product", docs=False)) == ["stack-action-sha", "stack-uv-unpinned"]


def test_uses_must_match_the_entry(tmp_path):
    pyproject = "\n".join(line for line in PYPROJECT.splitlines() if "designforge" not in line)
    root = _product(tmp_path, pyproject=pyproject)
    (root / "requirements-site.txt").write_text(
        f"docforge @ git+https://github.com/cesarcastrocuba/docforge@{DOC_SHA} # v0.5.3\n"
    )
    registry = json.loads(json.dumps(EXACT))
    registry["repos"][0]["uses"] = ["python", "uv", "quarto", "coreforge", "designforge"]
    codes = _codes(check_stack(root, registry, repo="product", docs=False))
    assert codes == ["stack-undeclared", "stack-unused", "stack-unused"]


def test_docforge_lock_and_self_pins(tmp_path):
    workflow = f"""jobs:
  hygiene:
    uses: cesarcastrocuba/coreforge/.github/workflows/reusable-hygiene.yml@{CF_SHA} # v0.11.0
  build:
    runs-on: ubuntu-24.04
    steps:
      - uses: astral-sh/setup-uv@{UV} # v6.8.0
        with:
          version: "0.13.14"
"""
    root = _product(tmp_path, workflow=workflow, pyproject="")
    (root / "pyproject.toml").unlink()
    (root / "docforge.lock").write_text(
        f"# DocForge tag v0.5.3 at {DOC_SHA}.\nsource = git+https://github.com/cesarcastrocuba/docforge\nref = {DOC_SHA}\n"
    )
    write_stack_docs(root, EXACT, repo="cases")
    result = check_stack(root, EXACT, repo="cases", exact=True)
    assert result.ok, result.problems
    assert result.data["found"]["forges"] == {"coreforge": ["v0.11.0"], "docforge": ["v0.5.3"]}
    # A forge's pins of itself (a template pinning its own release) are not checked.
    assert check_stack(root, EXACT, repo="docforge", docs=False).data["found"]["forges"] == {"coreforge": ["v0.11.0"]}


def test_audit_reports_every_repository_and_a_registry_behind(tmp_path):
    good = _product(tmp_path / "product")
    write_stack_docs(good, EXACT, repo="product")
    bad = _product(tmp_path / "cases")
    result = audit_stack(
        EXACT, {"product": good, "cases": bad}, latest={"designforge": "v0.4.2", "coreforge": "v0.11.0"}
    )
    assert result.data["repos"]["product"]["ok"] is True
    assert result.data["repos"]["cases"]["ok"] is False
    assert "stack-registry-behind" in _codes(result)
    table = audit_markdown(result)
    assert "| product | yes |" in table and "| cases | **no** |" in table


def test_registry_validates_pins_and_uses():
    registry = json.loads((ROOT / "sdlc" / "repos.json").read_text())
    assert check_registry(registry).ok
    registry["stack"]["forges"]["coreforge"] = {"version": "0.11", "sha": "short"}
    registry["repos"][0]["uses"] = ["python", "rust"]
    registry["repos"][0].pop("site_only", None)
    codes = {item.code for item in check_registry(registry).problems}
    assert codes == {"repos-stack-pin", "repos-uses"}


def test_render_lists_only_what_is_used():
    block = render_stack_docs(EXACT["stack"], {"forges": {}, "actions": {}, "runners": []}, ["uv"])
    assert "Python" not in block and "| uv | 0.13.14 |" in block


def test_cli_stack_docs(tmp_path, capsys):
    root = _product(tmp_path / "repo")
    registry = tmp_path / "repos.json"
    registry.write_text(json.dumps(EXACT))
    args = ["--registry", str(registry), "--repo", "product", "--root", str(root)]
    assert main(["stack-docs", *args]) == 1
    assert main(["stack-docs", *args, "--write"]) == 0
    assert main(["stack-docs", *args]) == 0
    assert main(["stack-check", *args, "--exact"]) == 0


def test_a_comment_line_above_names_the_pin(tmp_path):
    hf = "9ec58577d2e50b8f16ab7bc3be057c94fa4bb76a"
    registry = json.loads(json.dumps(EXACT))
    registry["stack"]["forges"]["handbookforge"] = {"version": "v0.28.0", "sha": hf}
    root = _product(tmp_path)
    (root / "requirements.txt").write_text(
        f"# HandbookForge v0.28.0 (9ec5857). Replace the full SHA when copied.\n"
        f"handbookforge @ git+https://github.com/cesarcastrocuba/handbookforge.git@{hf}\n"
    )
    found = check_stack(root, registry, repo="product", docs=False)
    assert found.data["found"]["forges"]["handbookforge"] == ["v0.28.0"]
    # A comment that names another commit does not count.
    (root / "requirements.txt").write_text(
        f"# HandbookForge v0.28.0 (1234567).\nhandbookforge @ git+https://github.com/cesarcastrocuba/handbookforge.git@{hf}\n"
    )
    codes = _codes(check_stack(root, registry, repo="product", docs=False))
    assert "stack-forge-unversioned" in codes


# --- stack.tools: the quality and build tools, by version ---

TOOLS = {"stack": {"tools": {"ruff": "0.17.7", "pip-audit": "2.10.1", "lychee": "0.24.2", "pytest": "9.2.0"}}}

TOOLS_WORKFLOW = """env:
  RUFF_VERSION: "0.17.7"
  PIP_AUDIT_VERSION: "2.10.1"
  LYCHEE_VERSION: "lychee-v0.24.2"
  QUARTO_VERSION: "1.11.9"
  OTHER_VERSION: "1.0.0"
jobs:
  lint:
    runs-on: ubuntu-24.04
    steps:
      - run: python -m pip install "ruff==${RUFF_VERSION}" "pip-audit==2.10.1"
      # pip install "ruff==0.1.0" in a comment is not a pin
"""


def _tools_repo(tmp_path: Path, workflow: str = TOOLS_WORKFLOW, pyproject: str = "", lock: str = "") -> Path:
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text(workflow)
    if pyproject:
        (tmp_path / "pyproject.toml").write_text(pyproject)
    if lock:
        (tmp_path / "uv.lock").write_text(lock)
    return tmp_path


def test_tools_are_read_from_variables_literals_and_locks(tmp_path):
    pyproject = '[project]\nname = "x"\n[project.optional-dependencies]\ndev = ["pytest==9.2.0", "ruff>=0.6"]\n'
    lock = 'version = 1\n\n[[package]]\nname = "pytest"\nversion = "9.2.0"\n'
    result = check_stack(_tools_repo(tmp_path, pyproject=pyproject, lock=lock), TOOLS, exact=True)
    assert result.ok, result.problems
    assert result.data["found"]["tools"] == {
        "lychee": ["0.24.2"],
        "pip-audit": ["2.10.1"],
        "pytest": ["9.2.0"],
        "ruff": ["0.17.7"],
    }


def test_tools_old_newer_and_mixed(tmp_path):
    workflow = TOOLS_WORKFLOW.replace('RUFF_VERSION: "0.17.7"', 'RUFF_VERSION: "0.16.0"').replace(
        '"pip-audit==2.10.1"', '"pip-audit==2.11.0"'
    )
    lock = 'version = 1\n\n[[package]]\nname = "ruff"\nversion = "0.17.7"\n'
    root = _tools_repo(tmp_path, workflow=workflow, lock=lock)
    # ruff 0.16.0 (variable) and 0.17.7 (lock); pip-audit 2.10.1 (variable) and 2.11.0 (literal).
    assert _codes(check_stack(root, TOOLS)) == ["stack-tool-mixed", "stack-tool-mixed", "stack-tool-old"]
    exact = _codes(check_stack(root, TOOLS, exact=True))
    assert exact == ["stack-tool-drift", "stack-tool-drift", "stack-tool-mixed", "stack-tool-mixed"]


def test_registry_tools_need_plain_versions():
    registry = json.loads((ROOT / "sdlc" / "repos.json").read_text())
    registry["stack"]["tools"]["ruff"] = "v0.17.7"
    assert "repos-stack-tool" in [item.code for item in check_registry(registry).problems]


def test_coreforge_installs_the_registry_tools():
    """The registry's tools are the versions CoreForge's own workflows and package pin."""

    registry = json.loads((ROOT / "sdlc" / "repos.json").read_text())
    found = check_stack(ROOT, registry, repo="coreforge", exact=True).data["found"]["tools"]
    # Playwright is pinned by the products that drive a browser (HandbookForge's edition preview);
    # CoreForge's `evidence` extra only sets a lowest version.
    assert set(found) == set(registry["stack"]["tools"]) - {"playwright"}


def test_repin_moves_forge_and_action_pins_to_the_registry(tmp_path):
    from coreforge.stack import repin_stack

    old_cf, new_cf = "1" * 40, "2" * 40
    old_hf, new_hf = "3" * 40, "4" * 40
    registry = {
        "owner": "acme",
        "stack": {
            "actions": {"actions/checkout": {"version": "v7.0.1", "sha": CHECKOUT}},
            "forges": {
                "coreforge": {"version": "v0.22.0", "sha": new_cf},
                "handbookforge": {"version": "v0.41.0", "sha": new_hf},
            },
        },
    }
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text(
        f"jobs:\n  hygiene:\n    uses: acme/coreforge/.github/workflows/reusable-hygiene.yml@{old_cf} # v0.19.0\n"
        f"  build:\n    steps:\n      - uses: actions/checkout@{OLD_CHECKOUT} # v4.4.0\n"
    )
    (tmp_path / "requirements.txt").write_text(
        f"# HandbookForge v0.37.0 ({old_hf[:7]}).\nhandbookforge @ git+https://github.com/acme/handbookforge.git@{old_hf}\n"
    )
    changes = repin_stack(tmp_path, registry)
    assert {(c["name"], c["old"], c["new"]) for c in changes} == {
        ("coreforge", "v0.19.0", "v0.22.0"),
        ("actions/checkout", "v4.4.0", "v7.0.1"),
        ("handbookforge", "v0.37.0", "v0.41.0"),
    }
    workflow = (workflows / "ci.yml").read_text()
    assert f"@{new_cf} # v0.22.0" in workflow and f"@{CHECKOUT} # v7.0.1" in workflow
    assert (tmp_path / "requirements.txt").read_text() == (
        f"# HandbookForge v0.41.0 ({new_hf[:7]}).\nhandbookforge @ git+https://github.com/acme/handbookforge.git@{new_hf}\n"
    )
    assert check_stack(tmp_path, registry, exact=True).ok
    assert repin_stack(tmp_path, registry) == []


def test_repin_never_moves_a_pin_back(tmp_path):
    from coreforge.stack import repin_stack

    new = "5" * 40
    registry = {"owner": "acme", "stack": {"forges": {"coreforge": {"version": "v0.19.0", "sha": "6" * 40}}}}
    (tmp_path / "requirements.txt").write_text(f"coreforge @ git+https://github.com/acme/coreforge@{new} # v0.22.0\n")
    assert repin_stack(tmp_path, registry) == []


def test_bump_registry_moves_only_forward():
    from coreforge.stacksync import bump_registry

    registry = {
        "stack": {
            "forges": {
                "coreforge": {"version": "v0.19.0", "sha": "1" * 40},
                "docforge": {"version": "v0.12.0", "sha": "2" * 40},
            }
        }
    }
    latest = {"coreforge": {"version": "v0.22.0", "sha": "3" * 40}, "docforge": {"version": "v0.11.1", "sha": "4" * 40}}
    assert bump_registry(registry, latest) == ["coreforge v0.19.0 -> v0.22.0"]
    assert registry["stack"]["forges"]["coreforge"] == {"version": "v0.22.0", "sha": "3" * 40}
    assert registry["stack"]["forges"]["docforge"]["version"] == "v0.12.0"


def test_open_pull_request_creates_then_updates():
    from coreforge.stacksync import open_pull_request

    calls = []
    state = {"open": []}

    def http(method, url, payload):
        calls.append((method, url.split("/repos/")[1]))
        if method == "GET":
            return state["open"]
        if method == "POST":
            state["open"] = [{"number": 7}]
            return {"number": 7}
        return {}

    assert open_pull_request(http, "acme/book", branch="build/stack-sync", title="t", body="b") == ("created", 7)
    assert open_pull_request(http, "acme/book", branch="build/stack-sync", title="t", body="b2") == ("updated", 7)
    assert calls[0] == ("GET", "acme/book/pulls?state=open&head=acme:build/stack-sync&per_page=10")
    assert calls[-1] == ("PATCH", "acme/book/pulls/7")


def test_repin_rewrites_a_docforge_lock(tmp_path):
    from coreforge.stack import repin_stack

    old, new = "7" * 40, "8" * 40
    registry = {"owner": "acme", "stack": {"forges": {"docforge": {"version": "v0.12.0", "sha": new}}}}
    (tmp_path / "docforge.lock").write_text(
        "# docforge lock pin --tag vX.Y.Z\n"
        f"# DocForge tag v0.9.2 at {old}.\n"
        "version = 0.9.2\n"
        "source = git+https://github.com/acme/docforge\n"
        f"ref = {old}\n"
    )
    changes = repin_stack(tmp_path, registry)
    assert [(c["name"], c["old"], c["new"]) for c in changes] == [("docforge", "v0.9.2", "v0.12.0")]
    assert (tmp_path / "docforge.lock").read_text() == (
        "# docforge lock pin --tag vX.Y.Z\n"
        f"# DocForge tag v0.12.0 at {new}.\n"
        "version = 0.12.0\n"
        "source = git+https://github.com/acme/docforge\n"
        f"ref = {new}\n"
    )
    assert check_stack(tmp_path, registry, exact=True).ok


def test_repin_moves_a_book_toolkit_with_its_handbookforge_pin(tmp_path):
    from coreforge.stack import repin_stack

    old, new = "9" * 40, "a" * 40
    registry = {"owner": "acme", "stack": {"forges": {"handbookforge": {"version": "v0.41.0", "sha": new}}}}
    (tmp_path / "requirements.txt").write_text(
        f"handbookforge @ git+https://github.com/acme/handbookforge.git@{old} # v0.36.0\n"
    )
    (tmp_path / "book.yaml").write_text('title: Sample\ntoolkit: "0.36.0"\nprofile: standard\n')
    assert [c["new"] for c in repin_stack(tmp_path, registry)] == ["v0.41.0"]
    assert (tmp_path / "book.yaml").read_text() == 'title: Sample\ntoolkit: "0.41.0"\nprofile: standard\n'


def test_write_registry_keeps_the_packaged_copy_and_coreforge_pins(tmp_path):
    from coreforge.stacksync import write_registry

    old, new = "b" * 40, "c" * 40
    (tmp_path / "sdlc").mkdir()
    (tmp_path / "src" / "coreforge").mkdir(parents=True)
    (tmp_path / "sdlc" / "repos.json").write_text("{}\n")
    (tmp_path / "src" / "coreforge" / "registry.json").write_text("{}\n")
    (tmp_path / "requirements-site.txt").write_text(
        f"designforge @ git+https://github.com/acme/designforge@{old} # v0.16.2\n"
    )
    registry = {"owner": "acme", "repos": [], "stack": {"forges": {"designforge": {"version": "v0.20.0", "sha": new}}}}
    changes = write_registry(tmp_path, registry)
    assert [(c["name"], c["old"], c["new"]) for c in changes] == [("designforge", "v0.16.2", "v0.20.0")]
    shipped = (tmp_path / "sdlc" / "repos.json").read_bytes()
    assert json.loads(shipped) == registry
    assert (tmp_path / "src" / "coreforge" / "registry.json").read_bytes() == shipped
    assert f"@{new} # v0.20.0" in (tmp_path / "requirements-site.txt").read_text()


def test_sync_checkout_refreshes_stale_blocks_without_a_pin_move(tmp_path):
    from coreforge.stacksync import BLOCKS, sync_checkout

    sha = "d" * 40
    registry = {"owner": "acme", "repos": [], "stack": {"forges": {"coreforge": {"version": "v0.22.0", "sha": sha}}}}
    (tmp_path / "requirements.txt").write_text(f"coreforge @ git+https://github.com/acme/coreforge@{sha} # v0.22.0\n")
    stale = "<!-- coreforge:versions:begin -->\nold\n<!-- coreforge:versions:end -->\n"
    (tmp_path / "README.md").write_text("# Readme\n\n" + stale)
    changes = sync_checkout(tmp_path, registry, "book", lock=False)
    assert [(c["name"], c["file"]) for c in changes] == [(BLOCKS, "README.md")]
    assert "| CoreForge | v0.22.0 |" in (tmp_path / "README.md").read_text()
    assert sync_checkout(tmp_path, registry, "book", lock=False) == []


def test_describe_failure_shows_stderr_and_masks_the_token():
    import subprocess

    from coreforge.stacksync import describe_failure

    exc = subprocess.CalledProcessError(
        128, ["git", "push"], stderr=b"remote: Permission to acme/book.git denied.\nhttps://x:s3cret@github.com\n"
    )
    text = describe_failure(exc, "s3cret")
    assert "Permission to acme/book.git denied." in text and "s3cret" not in text and "***" in text


def test_repin_grants_attestations_to_a_case_site_release(tmp_path):
    """DocForge 0.17.0 seals case-site downloads: the caller's job needs `attestations: write`."""

    from coreforge.stack import repin_stack

    old, new = "7" * 40, "8" * 40
    registry = {"owner": "acme", "stack": {"forges": {"docforge": {"version": "v0.17.0", "sha": new}}}}
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "release.yml").write_text(
        "jobs:\n  release:\n    permissions:\n      contents: write\n      id-token: write\n"
        f"    uses: acme/docforge/.github/workflows/reusable-cases-release.yml@{old} # v0.16.0\n"
    )
    changes = repin_stack(tmp_path, registry)
    assert [(c["name"], c["old"], c["new"]) for c in changes] == [("docforge", "v0.16.0", "v0.17.0")]
    assert (workflows / "release.yml").read_text() == (
        "jobs:\n  release:\n    permissions:\n      contents: write\n      id-token: write\n"
        "      attestations: write # store the origin seal of every download\n"
        f"    uses: acme/docforge/.github/workflows/reusable-cases-release.yml@{new} # v0.17.0\n"
    )
    assert repin_stack(tmp_path, registry) == []
