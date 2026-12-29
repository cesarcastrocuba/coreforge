import json
import subprocess
from pathlib import Path

from coreforge.cli import main
from coreforge.repos import check_catalog, check_registry, load_registry, parse_registry

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "sdlc" / "repos.json"
SETTINGS = ROOT / "sdlc" / "repo-settings.sh"

HYGIENE = [
    "hygiene / Workflow lint",
    "hygiene / Secret scan",
    "hygiene / Spelling and editorconfig",
    "hygiene / Branch and title conventions",
]
CONTENT = ["content / Documentation lint", "content / Preview build"]
# "code / Minimum Python" joined the code tier in 0.12.0 (CF-DEC-008); "code / Architecture" and
# "code / Coverage" in 0.19.0, when they started to block (CF-DEC-013).
CODE = ["code / Code checks", "code / Minimum Python", "code / Architecture", "code / Coverage"]
# Each active repository with a site also requires the pull-request check that builds the site as
# its deployment does (`site_check`, CF-DEC-015, 0.21.0); the hub's portal-preview and the books'
# "content / Preview build" (the sample's "Fast checks") already were required.
PAGES = "pages / Build the site"
SITE = "Site build"
# What repo-settings.sh required before the registry existed: the registry must not change it.
BEFORE = {
    "coreforge": ["checks", PAGES, *HYGIENE, *CONTENT, *CODE],
    "handbookforge": ["checks", "quickstart", "template-install", "publication-build", PAGES, *HYGIENE, *CODE],
    "handbooks-hub": ["checks", "portal-preview", *HYGIENE, *CODE],
    "handbooks-template": ["Fast checks", *HYGIENE, *CONTENT],
    "handbook-sample-01": ["Fast checks", *HYGIENE, *CONTENT],
    "handbook-solutions-architecture": ["Fast checks", *HYGIENE, *CONTENT],
    "handbook-software-architecture": ["Fast checks", *HYGIENE, *CONTENT],
    "handbook-enterprise-architecture": ["Fast checks", *HYGIENE, *CONTENT],
    "docforge": ["tests", "sensitive-data", PAGES, *HYGIENE, *CODE],
    "docforge-solutions-architecture": ["documents", SITE, *HYGIENE, *CONTENT],
    "docforge-software-architecture": ["documents", SITE, *HYGIENE, *CONTENT],
    "docforge-enterprise-architecture": ["documents", SITE, *HYGIENE, *CONTENT],
    "designforge": ["checks", PAGES, *HYGIENE, *CODE],
    "diagramforge": ["checks", PAGES, *HYGIENE, *CODE],
    "mediaforge": ["checks", PAGES, *HYGIENE, *CODE],
}
NEW = {
    "forge-platform": ["checks", PAGES, *HYGIENE, *CONTENT],
    # Active since 2026-12-11, once its CI ran green on the shared stack.
    "handbook-security-architecture": ["Fast checks", *HYGIENE, *CONTENT],
    # The security case sites (2026-12-16).
    "docforge-security-architecture": ["documents", SITE, *HYGIENE, *CONTENT],
    "docforge-secure-software-delivery": ["documents", SITE, *HYGIENE, *CONTENT],
    "docforge-detection-response": ["documents", SITE, *HYGIENE, *CONTENT],
    # The AI trilogy, released as 1.0.0 on 2026-12-24.
    "handbook-enterprise-ai-governance": ["Fast checks", *HYGIENE, *CONTENT],
    "handbook-ai-systems-architecture": ["Fast checks", *HYGIENE, *CONTENT],
    "handbook-ai-software-engineering": ["Fast checks", *HYGIENE, *CONTENT],
    "docforge-enterprise-ai-governance": ["documents", SITE, *HYGIENE, *CONTENT],
    "docforge-ai-systems-architecture": ["documents", SITE, *HYGIENE, *CONTENT],
    "docforge-ai-software-engineering": ["documents", SITE, *HYGIENE, *CONTENT],
    # The data trilogy, released as 1.0.0 on 2026-12-27.
    "handbook-data-governance": ["Fast checks", *HYGIENE, *CONTENT],
    "handbook-data-architecture": ["Fast checks", *HYGIENE, *CONTENT],
    "handbook-data-engineering": ["Fast checks", *HYGIENE, *CONTENT],
    "docforge-data-governance": ["documents", SITE, *HYGIENE, *CONTENT],
    "docforge-data-architecture": ["documents", SITE, *HYGIENE, *CONTENT],
    "docforge-data-engineering": ["documents", SITE, *HYGIENE, *CONTENT],
    # The cloud and infrastructure series: books 1 to 3 released as 1.0.0 on 2026-12-29.
    "handbook-enterprise-cloud-strategy": ["Fast checks", *HYGIENE, *CONTENT],
    "handbook-cloud-network-architecture": ["Fast checks", *HYGIENE, *CONTENT],
    "handbook-infrastructure-engineering": ["Fast checks", *HYGIENE, *CONTENT],
}
PENDING = [
    # The common AI engine: active once its CI is green with a release that has this entry.
    "assistforge",
    "handbook-secure-software-delivery",
    "handbook-detection-response",
    # The cloud and infrastructure series: active once each repository is released.
    "docforge-enterprise-cloud-strategy",
    "docforge-cloud-network-architecture",
    "docforge-infrastructure-engineering",
]


def _data() -> dict:
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def test_shipped_registry_is_valid():
    result = check_registry(_data())
    assert result.ok, [p.message for p in result.problems]
    assert set(load_registry(REGISTRY).names()) == set(BEFORE) | set(NEW) | set(PENDING)


def test_required_checks_did_not_change():
    registry = load_registry(REGISTRY)
    for name, checks in {**BEFORE, **NEW}.items():
        assert registry.required_checks(name) == checks, name


def test_pending_repositories_require_nothing_yet():
    registry = load_registry(REGISTRY)
    for name in PENDING:
        assert registry.get(name).status == "pending"
        assert registry.required_checks(name) == []
        assert not registry.codeql(name)


def test_codeql_on_code_repositories_only():
    registry = load_registry(REGISTRY)
    assert {r.name for r in registry.repos if registry.codeql(r.name)} == {
        "coreforge",
        "handbookforge",
        "docforge",
        "designforge",
        "diagramforge",
        "mediaforge",
        "handbooks-hub",
    }


def test_repo_settings_reads_the_same_registry():
    """The script's own reader (plain python3, no coreforge) gives the same answers."""
    registry = load_registry(REGISTRY)
    script = SETTINGS.read_text(encoding="utf-8")
    start = script.index("registry() {")
    end = script.index("\n}\n", start) + 3
    function = script[start:end]
    for repo in registry.repos:
        out = subprocess.run(
            [
                "bash",
                "-c",
                f'{function}\nREGISTRY="$1"; registry checks "$2"; registry codeql "$2"',
                "x",
                str(REGISTRY),
                repo.name,
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
        assert out[:-1] == registry.required_checks(repo.name), repo.name
        assert out[-1] == ("yes" if registry.codeql(repo.name) else "no"), repo.name
    names = subprocess.run(
        ["bash", "-c", f'{function}\nREGISTRY="$1"; registry repos', "x", str(REGISTRY)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    assert names == registry.names()


def test_registry_problems():
    data = _data()
    data["repos"] = [
        *data["repos"][:2],
        dict(data["repos"][0]),
        {"name": "x", "kind": "robot", "title": "X", "status": "later", "site": "http://x", "checks": []},
        {"name": "z", "kind": "book", "title": "Z", "site": None, "checks": []},
        {
            "name": "y",
            "kind": "forge",
            "title": "Y",
            "catalog": "y-book",
            "checks": ["c"],
            "tiers": ["lint"],
            "layer": "base",
        },
    ]
    codes = {p.code for p in check_registry(data).problems}
    assert codes == {
        "repos-duplicate",
        "repos-kind-unknown",
        "repos-status",
        "repos-site",
        "repos-checks",
        "repos-catalog",
        "repos-tier-unknown",
    }


def _book(slug: str, repo: str, site: str) -> dict:
    url = f"https://github.com/cesarcastrocuba/{repo}/releases/tag/v1.0.0"
    return {"slug": slug, "reading_url": site, "latest_release": {"url": url}}


def test_catalog_agrees_with_registry():
    registry = load_registry(REGISTRY)
    books = [_book(r.catalog, r.name, r.site or "") for r in registry.repos if r.catalog]
    assert check_catalog(registry, books).ok


def test_catalog_drift_is_reported():
    registry = parse_registry(
        {
            "owner": "cesarcastrocuba",
            "kinds": {"book": {}},
            "repos": [
                {
                    "name": "handbook-a",
                    "kind": "book",
                    "title": "A",
                    "catalog": "a",
                    "site": "https://e/a/",
                    "checks": ["c"],
                },
                {
                    "name": "handbook-b",
                    "kind": "book",
                    "title": "B",
                    "catalog": "b",
                    "site": "https://e/b/",
                    "checks": ["c"],
                },
            ],
        }
    )
    books = [_book("a", "handbook-z", "https://e/other/"), _book("c", "handbook-c", "https://e/c/")]
    codes = sorted(p.code for p in check_catalog(registry, books).problems)
    assert codes == ["catalog-missing", "catalog-repository", "catalog-site", "catalog-unregistered"]


def test_cli_lists_and_checks(capsys, tmp_path):
    assert main(["repos", "--file", str(REGISTRY), "--checks", "docforge"]) == 0
    assert capsys.readouterr().out.splitlines() == BEFORE["docforge"]
    assert main(["repos", "--file", str(REGISTRY), "--kind", "book", "--active"]) == 0
    assert "handbook-detection-response" not in capsys.readouterr().out
    bad = tmp_path / "repos.json"
    bad.write_text(json.dumps({"schema": "other", "owner": "o", "kinds": {}, "tiers": {}, "repos": []}))
    assert main(["repos", "--file", str(bad)]) == 1


def test_packaged_registry_is_the_shipped_file():
    from coreforge.repos import packaged_registry

    assert (ROOT / "src" / "coreforge" / "registry.json").read_bytes() == (ROOT / "sdlc" / "repos.json").read_bytes()
    assert packaged_registry().names() == load_registry(ROOT / "sdlc" / "repos.json").names()


def test_case_sites_name_their_book_and_package():
    registry = load_registry(ROOT / "sdlc" / "repos.json")
    cases = registry.companions("handbook-software-architecture")
    assert [repo.name for repo in cases] == ["docforge-software-architecture"]
    assert cases[0].pack == "architecture" and cases[0].read_branch == "read"
    assert registry.repository(cases[0].name) == "https://github.com/cesarcastrocuba/docforge-software-architecture"
    assert registry.by_catalog("software-architecture-handbook").name == "handbook-software-architecture"


def test_case_fields_are_checked():
    data = json.loads((ROOT / "sdlc" / "repos.json").read_text(encoding="utf-8"))
    for entry in data["repos"]:
        if entry["name"] == "docforge":
            entry["pack"] = "architecture"
        if entry["name"] == "docforge-software-architecture":
            entry["companion_of"] = "nowhere"
    codes = {problem.code for problem in check_registry(data).problems}
    assert {"repos-cases-field", "repos-companion"} <= codes


def test_a_site_names_the_check_that_builds_it():
    data = _data()
    for entry in data["repos"]:
        if entry["name"] == "docforge":
            entry.pop("site_check")
        if entry["name"] == "designforge":
            entry["site_check"] = "nowhere"
        if entry["name"] == "handbooks-template":
            entry["site_check"] = "Fast checks"
    messages = sorted(p.message for p in check_registry(data).problems if p.code == "repos-site-check")
    assert len(messages) == 3
    assert any(m.startswith("docforge:") for m in messages)
    assert any("'nowhere' is not one of its required checks" in m for m in messages)
    assert any(m.startswith("handbooks-template: site_check without a site") for m in messages)
