# SDLC baseline

One way of working for every repository of the project: CoreForge, HandbookForge, the hub, the
template, the books, DocForge, the DocForge case sites, DesignForge, DiagramForge and MediaForge. CoreForge
ships the shared pieces; each repository pins them by commit, so nothing is copied by hand and an
update is one Dependabot pull request.

The baseline was approved by the Owner on 2026-12-10 (rollout in phases). It was first shipped
from HandbookForge (`sdlc/` up to HandbookForge commit `cf20114`) and moved here the same day
(`CF-DEC-001`), so that every forge, not only the handbook toolkit, takes it from one neutral
place. It adds to each repository's own `make check` / `make full` gates; it does not replace
them.

## Tiers

| Tier | Repositories | Checks |
| --- | --- | --- |
| Common | all | Branch name and Conventional Commit title, workflow lint (actionlint), workflow security (zizmor), the technical stack (`coreforge stack-check`), the documentation (`coreforge docs-check` and, on pull requests, `docs-touched`; see [Verified documentation](#verified-documentation)), secret scan of the history (gitleaks), spelling (typos), `.editorconfig`; Dependabot; actions pinned by commit; `SECURITY.md`; repository settings below |
| Code | CoreForge, HandbookForge, hub, DocForge, MediaForge | Ruff lint and format, gradual type checks (mypy), CodeQL, dependency audit (pip-audit), architecture from the registry (`coreforge arch-check`) and coverage held to the registry's floor (`coreforge coverage`); see [Testing strategy](#testing-strategy) |
| Content | template, books, case sites | `reusable-content.yml`: build of the edition preview on every pull request (books) with an offline link check of the built HTML, Markdown lint and an offline link and anchor check of the repository documentation, Ruff on helper scripts; spelling comes from the common tier; `external-links: true` on the weekly scheduled run adds the external link check |

## What CoreForge provides

| File | Use |
| --- | --- |
| `.github/workflows/reusable-hygiene.yml` | The common tier, called with `uses:` and pinned by commit. `enforce: false` reports findings as warnings; `enforce: true` fails the job. |
| `.github/workflows/reusable-code.yml` | The code tier: Ruff with an explicit rule list (and optionally `ruff format --check`), Ruff's security rules (`S`, report-only unless `security-enforce`), mypy on chosen paths, pip-audit on the installed packages and `coreforge licenses`; report-only unless `enforce: true`. Two more jobs: "Architecture" (`coreforge arch-check`, on unless `architecture: false`) and "Coverage" (`test-command` with coverage, then `coreforge coverage`; skipped while `test-command` is empty), both blocking unless `architecture-enforce` / `coverage-enforce` is `false`. The repository's own tests stay in its CI. |
| `.github/workflows/reusable-release.yml` | The release step: `coreforge release-check` (version files, changelog section, new tag), optional release files and a CycloneDX SBOM (`sbom-install`) with `build-info.json` and `SHA256SUMS`, build-provenance and SBOM attestations (`attest`), then the tag and the GitHub release. Dry run by default; never moves a tag. |
| `.github/workflows/reusable-pages.yml` | The documentation-site step: runs the caller's `build-command` (with optional `quarto-version`, `uv-version`, `apt-packages`, `pip-requirements` and `expose-token`), checks the built folder with `coreforge site-check --dir` served under `base-path` (default `/<repository>/`; `local-check: false` turns it off), uploads `site-dir`, and when `deploy: true` deploys it to Pages and runs `coreforge site-check` on the home page and `check-pages` of the deployed site (`product` names the result). Callers run it on `pull_request` too, so its "Build the site" job is a check of every pull request ([Sites: the pull request builds what the deployment builds](#sites-the-pull-request-builds-what-the-deployment-builds)). The checks install the CoreForge commit the caller pins for this workflow. |
| `sdlc/templates/hygiene.yml`, `code.yml`, `release.yml`, `pages.yml` | The caller workflows to copy into a repository; replace `COMMIT` and `vX.Y.Z`. |
| `.github/workflows/reusable-content.yml` | The content tier (see [Content tier](#content-tier)), called the same way. |
| `sdlc/templates/content.yml` | Its caller for a book; a case site keeps only `enforce`. |
| `sdlc/templates/dependabot-actions.yml` | Dependabot for content repositories (actions only). Code repositories add their package ecosystem. |
| `sdlc/templates/_typos.toml` | Shared spelling exceptions (commit hashes, RTO, PDF and PNG terms, cited authors). Copy as `_typos.toml` and add the repository's words. |
| `sdlc/templates/doc-currency.toml` | The documentation facts of a repository (`coreforge doc-currency`, `docs-check`): copy to the root and name its versions and the phrases that must not come back. |
| `sdlc/templates/pull_request_template.md` | The common pull request template; its Documentation section is what `docs-touched` reads. Copy to `.github/pull_request_template.md` (a repository may add sections). |
| `.github/workflows/scorecard-audit.yml` | The weekly OpenSSF Scorecard of every active repository (`coreforge scorecard`), report only. |
| `.github/workflows/docs-audit.yml` | The daily documentation audit of every active repository, with one issue per repository in CoreForge. |
| `sdlc/templates/SECURITY.md` | The security policy: private reporting through the Security tab. |
| `sdlc/repo-settings.sh` | The repository settings, applied by the Owner (cloud agents cannot change settings). |
| `sdlc/repos.json` | The repository registry: every repository of the project, its kind, title, site, own CI checks, baseline tiers and status. `repo-settings.sh` reads it; see [The repository registry](#the-repository-registry). |
| `sdlc/rulesets/*.json` | The rulesets as code, one file per ruleset, matched by name; `repo-settings.sh` adds each repository's required checks to `main`. |
| `.pre-commit-hooks.yaml` | Local `commit-msg` and `pre-push` hooks with the same convention checks as CI (`coreforge conventions`). |

## Repository settings

`sdlc/repo-settings.sh` sets, on every repository:

- squash merge only, with the pull request title as the commit title, and branch deletion after
  merging;
- Dependabot alerts and security updates, secret scanning with push protection, and private
  vulnerability reporting;
- a `main` ruleset: pull request required, no force-push, no deletion, linear history;
- a `release-tags` ruleset: `v*`, `toolkit-v*` and `template-v*` tags cannot be moved or deleted,
  which also protects the hub's `toolkit-v*` tags that earlier pins install from.

- required status checks on `main`: each repository's own CI gate (for example `Fast checks` in
  the books, `checks` in HandbookForge and the hub, `tests` in DocForge, `documents` in the case
  sites, `checks` in CoreForge), so a pull request cannot be merged while its CI is red or still
  running. The `hygiene`
  jobs join when a repository switches them to `enforce: true`.

The owner can bypass nothing: an emergency change goes through a pull request, or the ruleset is
disabled for the time it takes. Creating release tags stays open, because the release workflows
create them. `sdlc/repo-settings.sh --report` lists any classic branch protection left on `main`;
remove it so that the rulesets are the only source of protection. The report also lists rulesets
that no file in `sdlc/rulesets/` manages. A change to a ruleset is a pull request that edits its
JSON file; the Owner then runs the script again. Downloaded on its own, the script fetches the
ruleset files from CoreForge's `main`.

## The repository registry

`sdlc/repos.json` (`coreforge.repos/v1`, `CF-DEC-006`) lists every repository of the project
once. Adding a repository, a site or a book means adding one entry there; `repo-settings.sh`
and the tests read it, so nobody edits the script.

```json
{"name": "handbook-software-architecture", "kind": "book", "title": "Software Architecture Handbook",
 "status": "active", "catalog": "software-architecture-handbook",
 "site": "https://cesarcastrocuba.github.io/handbook-software-architecture/", "checks": ["Fast checks"]}
```

| Field | Meaning |
| --- | --- |
| `kind` | `forge`, `platform`, `hub`, `template`, `book` or `cases`. The kind gives the default baseline `tiers` and whether CodeQL default setup runs (`kinds` at the top of the file) |
| `title` | The name a site or portal shows for the repository |
| `status` | `active`, or `pending` for a repository that exists but has no CI yet: it gets the settings and the rulesets, but no required checks and no CodeQL, so nothing blocks its first pull request. Switch it to `active` once its CI is green, then run `repo-settings.sh <repository>` |
| `site` | The published site (GitHub Pages), or `null` |
| `site_check` | An active repository with a `site`: the pull-request check that builds the site as its deployment does. It must be one of its required checks (its `checks` or a check of its tiers), so the `main` ruleset requires it (`CF-DEC-015`) |
| `checks` | The repository's own CI gate, as its jobs report on pull requests |
| `tiers` | Optional: overrides the kind's tiers (CoreForge also runs `content`). `tiers` at the top of the file maps each tier to its job names |
| `catalog` | A book listed in the hub catalog names its catalog slug |
| `pack` | A case site: the DocForge package its documents belong to (`architecture`) |
| `read_branch` | A case site: the branch where its release publishes the cases as Markdown that github.com renders |
| `companion_of` | A case site: the registered book whose sections its cases develop; the book links it (HandbookForge `HF-DEC-007`) |
| `layer` | The platform layer (`layers` at the top of the file, from the base up: `base`, `look`, `products`, `library`). Every forge has one; `forge-platform` has none |
| `site_only` | Entries of `uses` that only the documentation site's build uses (CoreForge takes DesignForge's theme); they are left out of the layer rules and the code may not import them |
| `stdlib_only` | The package imports only the standard library at module level (CoreForge) |
| `coverage` | `{"floor": N}`: the line-and-branch coverage the repository's tests keep (see [Testing strategy](#testing-strategy)) |

The registry also ships inside the `coreforge` package (`coreforge/registry.json`, read with
`coreforge.repos.packaged_registry()`), so a forge that pins CoreForge reads the sites, case sites
and companions without a list of its own: DocForge's site switcher and HandbookForge's companion
links come from it. After editing `sdlc/repos.json`, run `make registry` (`make check` fails while
the two differ). The repository's address is `https://github.com/<owner>/<name>`
(`Registry.repository(name)`).

The registry says what a repository *is*; the hub catalog says what a book *publishes* (edition
title, summary, releases, reading URL). Neither copies the other: `coreforge repos --catalog
catalog/catalog.json` checks that every catalog book comes from a registered book whose
`catalog` slug and `site` match, and that every registered slug is in the catalog.

`coreforge repos` checks the file and lists it: `--kind book`, `--active`, `--sites` (name, title
and site of every published site, for a portal or a footer that links all products),
`--checks REPO` (what the `main` ruleset requires) and `--codeql`. `repo-settings.sh` reads the
same file with plain `python3`, so it runs without CoreForge installed; downloaded on its own, it
fetches the registry from CoreForge's `main`.

## Testing strategy

The platform's testing strategy (`PLAT-DEC-007`, explained on the platform site's
[Testing](https://cesarcastrocuba.github.io/forge-platform/testing.html) page) is data in the
registry, so a repository gets its obligations from its kind:

- `testing.types`: the twelve test types (unit, contract, architecture, CLI, golden, input
  safety, end-to-end build, browser, accessibility, content, minimum Python, security);
- `testing.kinds`: per kind, each type as `required`, `recommended`, `when it draws` or
  `when it publishes a site`;
- `layers` and each repository's `layer`, `uses` and `site_only`: the architecture rules;
- `coverage.floor`: the coverage a repository keeps. It starts at the coverage measured when it
  is introduced, rounded down to a multiple of five (`coreforge coverage` suggests it), and only
  goes up.

`coreforge testing [--repo NAME] [--json]` prints them per active repository, for sites and
generated documentation blocks.

`coreforge arch-check --repo NAME` reads the imports under `src` and `scripts` with `ast` and
reports `arch-undeclared-import` (a forge not in the repository's `uses`), `arch-upward-import`
(a forge of a higher layer) and, for `stdlib_only`, `arch-stdlib-only` (a module-level import
outside the standard library; an extra imports its dependency inside a function or in a
`try`/`except ImportError` that names the extra). A repository's own boundary tests stay its tests
and are listed in `pyproject.toml`:

```toml
[tool.coreforge.arch]
rules = ["tests/test_host_boundary.py"]
```

`coreforge repos` rejects a `uses` that points to a higher layer or goes round in a circle.

`coreforge coverage coverage.json --repo NAME` compares a coverage.py JSON report with the floor:
`coverage-below-floor` fails, `coverage-no-floor` and `coverage-floor-low` only inform. In the code
tier, set `test-command` (a pytest command; coverage flags are appended), `coverage-source`
(default `src`) and, when the tests need Ubuntu packages, `apt-packages` (such as `qpdf
poppler-utils`). A repository whose full suite needs a heavier environment measures coverage in its
own CI job and runs `coreforge coverage` there (DocForge's `tests` job).

Since 0.19.0 (`CF-DEC-013`) "Architecture" and "Coverage" block: `architecture-enforce` and
`coverage-enforce` default to `true`, and both are in the code tier's required checks. A
repository with no floor in the registry only gets its figure reported; a skipped Coverage job
(no `test-command`) passes.

### Security tests

| Check | Where | Blocks |
| --- | --- | --- |
| Ruff's security rules (`S`, from Bandit) on `src` and `scripts` | code tier, "Code checks" (`security`, `security-paths`, `security-ignore`) | only with `security-enforce: true` (CoreForge) |
| Known vulnerabilities (`pip-audit`), CodeQL, secret scan with push protection | code tier, CodeQL default setup, common tier and repository settings | yes |
| Input safety: hostile paths, malformed files, property-based tests (Hypothesis) on parsers | each repository's tests (`tests/test_input_safety.py` in CoreForge) | yes |
| Mixed content: an HTTPS page that loads a stylesheet, script or image over HTTP | `coreforge site-check` (`site-mixed-content`), in `reusable-pages.yml` | yes |
| OpenSSF Scorecard of every active repository | `scorecard-audit.yml` (weekly, `coreforge scorecard`) | no: a job-summary table and warnings |
| SBOM (CycloneDX) and signed build provenance of release files | `reusable-release.yml` (`sbom-install`, `attest`) | the release fails if they cannot be made |

`security-ignore` leaves out on purpose S101 (`assert`), S603 and S607 (a subprocess with an
argument list, the safe form; S602, S604 and S605 still catch a shell), S110 and S112
(`try`-`except`-`pass` and `continue`) and S314 (`xml.etree`, which never resolves external
entities). A finding that is a false positive gets `# noqa: S<number> (reason)` on its line.

`audit-ignore` takes reviewed advisories that `pip-audit` leaves out, one `ID=REASON` per line.
It is for an advisory with no fixed release yet whose code path the package never calls; each one
is listed in the job summary, and it is removed once a fixed release exists.

A release's attestations are checked with `gh attestation verify FILE --repo OWNER/REPO`; the
caller's release job needs `id-token: write` and `attestations: write`
([`sdlc/templates/release.yml`](templates/release.yml)).

## Sites: the pull request builds what the deployment builds

`CF-DEC-015` (forge-platform `PLAT-DEC-010`): a change must not be able to pass its pull request
and then break the deployment of the site. Every repository that publishes a site runs, on every
pull request, the same build and the same audits that its deployment runs, without deploying:

| Repository | Pull-request check (`site_check`) | What it runs |
| --- | --- | --- |
| Forges, Forge Platform | `pages / Build the site` | `reusable-pages.yml` on `pull_request` with `deploy: false`: the caller's whole `build-command` (DocForge's includes `docforge site audit`), then `coreforge site-check --dir` on the built folder |
| Hub | `portal-preview` | The `portal-pages` build: catalog verification, portal, library context |
| Case sites | `Site build` | The release's `docforge site build`, `docforge site check`, `quarto render` and `docforge site audit`, without the release URL and the upload |
| Books with a site | `content / Preview build` (the sample: `Fast checks`) | The release's `handbookforge build-book` on the pull request's commit, in release mode (no `--preview`; `--require-page-numbers`, `--github-edition`), then the offline link check of its HTML edition |

Rules:

- The deploy runs the same command as the pull request; a step added to one is added to the other
  in the same pull request. `reusable-pages.yml` makes this automatic: the build job is one job
  for both, and only `deploy` differs.
- `coreforge site-check --dir SITE --base /repo/` serves the built folder on the runner under the
  path Pages will serve it from and checks the home page, the `check-pages` and every stylesheet,
  script and image they load from the site. Assets of other sites on the same host (`/designforge/`
  from `/docforge/`) are counted as `outside` and not requested. After the deployment, the same
  check runs against the live URL.
- No `paths` filter on the pull-request trigger: a required check that does not run leaves the pull
  request waiting. A slow build (DocForge's is about 15 minutes, shorter than its tests) runs on
  every pull request; long runs belong in CI (Owner decision 2026-12-08).
- The registry names the check (`site_check`), which must be one of the repository's required checks;
  `coreforge repos` fails when an active repository with a site names none. The Owner re-runs `repo-settings.sh` after the
  repositories adopt it, so the `main` ruleset requires it.

## The technical stack

The registry's `stack` section (`CF-DEC-007`, `CF-DEC-008`) is the one place that says which
versions the project uses, and each repository entry says what it uses (`uses`):

| Key | Value | Checked in |
| --- | --- | --- |
| `python.minimum` | `3.14` | `requires-python = ">=3.14"` in `pyproject.toml`; the code tier's "Minimum Python" job |
| `python.ci` | `3.14` | every literal `python-version:` in the workflows (or the minimum, for the minimum-version job) |
| `quarto` | `1.11.9` | `quarto-actions/setup` must name `version:`; every `quarto-version:` and `QUARTO_VERSION` literal |
| `uv` | `0.13.14` | `setup-uv` must name `version:` |
| `runner` | `ubuntu-24.04` | every literal `runs-on:` (a `${{ matrix.os }}` matrix is left alone) |
| `actions` | `{version, sha}` per action | every `uses: owner/action@<sha> # vX.Y.Z` |
| `forges` | `{version, sha}` per forge release | every pin of a forge: reusable workflows, `pyproject.toml`, `requirements*.txt`, `docforge.lock` |
| `tools` | `X.Y.Z` per tool (ruff, mypy, pytest, pip-audit, actionlint-py, shellcheck-py, zizmor, gitleaks, typos, editorconfig-checker, markdownlint-cli2, lychee, playwright) | every literal version: a `<TOOL>_VERSION:` workflow variable, `tool==X.Y.Z` or `tool@X.Y.Z` in a workflow, `pyproject.toml` or `requirements*.txt`, a `uv.lock` package (a range such as `ruff>=0.6` is left alone) |
| `uses` (per repository) | `python`, `quarto`, `uv` and the forges it pins | what the checkout really uses, both ways |

Every action and forge pin carries a `# vX.Y.Z` comment (for a forge pin, on its line or on
the comment line right above it that names its commit), and each is pinned to one commit across
the repository (a repository cannot mix two CoreForge releases in its workflows and its
`pyproject.toml`). A tool has one version per repository and is never older than the registry
(exactly the registry's in the audit and in CoreForge itself). The tools that the reusable
workflows install (`reusable-hygiene.yml`, `reusable-code.yml`, `reusable-content.yml`) are the
registry's, so a caller runs them at the registry's versions through its CoreForge pin; a
repository only needs its own pin when it installs a tool itself. A forge's pins of itself (the template's pin of HandbookForge) are not checked.

**Generated documentation.** `coreforge stack-docs --write` writes the versions the repository
uses into its `CONTRIBUTING.md`, between `<!-- coreforge:stack:begin -->` and
`<!-- coreforge:stack:end -->` (Python, Quarto, uv, runner and forge releases; actions stay in the
registry and the audit). The check fails when that block is missing or stale, so the documented
versions are the versions in use.

**Two levels of checking.**

- *Every pull request* (blocking): the common tier's "Workflow lint" job runs `coreforge
  stack-check` with the CoreForge commit the repository pins for `reusable-hygiene.yml` (its
  `sdlc/repos.json` and its code). Python, Quarto, uv and the runner are exact; an action or forge
  is never older than the registry and has the registry's commit when it has the registry's
  version. In CoreForge itself the check is exact, so a Dependabot bump must update the registry.
- *Every day and on each registry change* (`stack-audit.yml`): `coreforge stack-audit` clones
  every active repository and checks it **exactly** against the registry on `main`, and fails
  when a forge has a newer release than the registry pins. Its job summary is one table of
  versions for every product; `stack-audit.json` has the details.

**Moving a version** (automatic, `CF-DEC-016`). `stack-sync.yml` runs every six hours and on
each registry change. `coreforge stack-sync --bump-registry` opens one pull request here
(`build/stack-registry`) that moves `forges` to the newest release tags, with the packaged copy
`src/coreforge/registry.json` and CoreForge's own pins (its site's DesignForge) moved in the same
commit so the pull request passes CoreForge's checks; once it merges, the same workflow opens or
refreshes one alignment pull request per drifting repository (`build/stack-sync`, "build: align
pins with the CoreForge registry"): `coreforge repin` moves its pins forward to the registry (never
back), refreshes the stack and versions blocks and `uv.lock`, and the repository's own checks decide
whether the new versions work there. A repository whose pins already match but whose generated
blocks are stale (its pins moved by another pull request) gets a pull request with the refreshed
blocks alone. A repository the token cannot push to is reported with git's own error. With the repository variable
`STACK_SYNC_AUTOMERGE=true` a green alignment pull request merges itself. The workflow needs the
secret `STACK_SYNC_TOKEN` (a pull request opened with the workflow's own token would not start the
checks); without it it only reports what it would change. `coreforge repin --repo NAME` does the
same alignment in a local checkout. Actions still come from CoreForge's Dependabot; a tool moves in
`tools` and in the reusable workflows' variables together, since CoreForge's own check is exact. Callers' Dependabot leaves forge pins alone (`ignore: cesarcastrocuba/*` in
the template) because they move with those alignment pull requests.

## Content tier

`reusable-content.yml` has two jobs:

- **Documentation lint** (always): `markdownlint-cli2` on `markdown-globs` (default
  `*.md docs/**/*.md`), `lychee --offline --include-fragments` on the same files (relative links
  and anchors; no network), and Ruff (`E4,E7,E9,F`) on the directories in `scripts` (default
  `scripts .github/scripts`, missing ones skipped). A repository's own `.markdownlint-cli2.*` or
  `.markdownlint.*` wins; otherwise the defaults allow long lines, inline HTML, a first line that
  is not a heading and any table pipe style, and repeated headings only clash between siblings.
  With `enforce: false` the findings are warnings and counts in the job summary.
- **Preview build** (when `build-command` is set): installs `quarto-version`, `apt-packages` and
  `pip-requirements`, runs `build-command`, which must write into `$PREVIEW_DIR`, checks the links
  inside `$PREVIEW_DIR/<html-dir>` offline, and uploads `content-preview` for 14 days. A failed
  build fails the job whatever `enforce` says, so a broken edition shows on the pull request and
  not at release time.

**External links** (`external-links: true`): both lychee steps drop `--offline` and also check
external URLs, with three retries, a 30-second timeout and HTTP 429 accepted as alive; lychee
reads `.lycheeignore` (one regular expression per line) from the repository root and uses the
job's `GITHUB_TOKEN` for github.com. The caller template turns it on only for its weekly
scheduled run (`external-links: ${{ github.event_name == 'schedule' }}`), so pull requests stay
offline and fast while link rot is still reported each week in the job summary. Findings follow
`enforce` like the other checks.

Books use the template as it is; it builds the edition with `build-book --preview` and checks
the HTML edition. The case sites build their documents in their own `documents` job and call the
content tier for the documentation lint only.

## Rollout

The rollout ran in these steps between 2026-12-10 and 2026-12-11; a new repository follows the
same order, faster.

1. Repository settings: the Owner runs `sdlc/repo-settings.sh --dry-run`, then without
   `--dry-run`.
2. Common tier in report-only mode: one pull request per repository adds `hygiene.yml`,
   Dependabot, `SECURITY.md` and `_typos.toml`.
3. Code tier: `code.yml` in report-only mode with Ruff `E4,E7,E9,F` first (then `B,I`), mypy on
   new and public modules first, pip-audit and licenses; CodeQL through GitHub's default setup
   (`repo-settings.sh` turns it on for the code repositories); a formatting pull request per
   repository, listed in `.git-blame-ignore-revs`, before `ruff-format: true`.
4. Content tier: HTML build on pull requests, spelling and Markdown lint.
5. Each repository switches to `enforce: true` once it is clean, and the Owner marks the checks
   as required in the `main` ruleset (`CF-DEC-004`: done for every repository on 2026-12-11).

## Verified documentation

`PLAT-DEC-008` (`CF-DEC-012`): every version, command or link that a document repeats has an
owner, and CI compares the document with it. The common tier's "Documentation" job runs on every
push and pull request; `docs-audit.yml` runs every morning across the registry.

| Check | Command | What it compares | Owner of the fact |
| --- | --- | --- | --- |
| Generated blocks | `coreforge docs-blocks [--write]` | Text between `<!-- coreforge:<name>:begin -->` and `<!-- coreforge:<name>:end -->` in any Markdown file: `versions` (this product and the forges it pins), `links` (site, repository, platform, products it depends on, decisions), `testing` (layer, coverage floor and test types, `PLAT-DEC-007`), `stack` (the stack table; in `CONTRIBUTING.md` it belongs to `stack-docs`) | The registry and the repository's pins |
| Documentation currency | `coreforge doc-currency` | Versions written in prose and phrases that must not come back, from `doc-currency.toml` (every repository has one; copy `sdlc/templates/doc-currency.toml`) | The files the TOML names |
| Commands | `coreforge doc-commands` | Each line of a `bash`, `sh`, `shell`, `console` or `zsh` block that runs a forge CLI: its subcommands and long options must appear in the installed CLI's `--help` (a CLI that is not installed is skipped) | The CLI |
| Links between repositories | `coreforge doc-links [--clone]` | Links to `https://github.com/<owner>/<repo>/blob/main/<path>` or `tree/main/` of a registered repository: the path must exist on `main` | The linked repository |
| Code without documentation | `coreforge docs-touched` | A pull request that changes code (`src/`, scripts, workflows, `pyproject.toml`, lock and requirements files) and no documentation must say why in its description: `Docs: not needed because <reason>` | The author |

`coreforge docs-check --repo NAME [--clone]` runs the first four together. History files
(`CHANGELOG.md`, `docs/decisions.md` and the `history` list of `doc-currency.toml`) are never
checked; a line or a code fence that carries `coreforge: no-check` is skipped, and the `[docs]`
table of `doc-currency.toml` can `exclude` files and name the `clis` to check.

**Inputs of `reusable-hygiene.yml`.** `docs` (default `true`) turns the job on;
`docs-enforce` (default `false`, separate from `enforce`) makes a finding fail it, after the
week in report-only mode;
`docs-install` is a shell command that installs the CLIs the documentation shows, so that their
commands are checked (for example `pip install .` in a forge or `pip install -r requirements.txt`
in a book). The job checks the documentation with the CoreForge commit the repository pins; an
older pin skips it with a notice.

**Every morning.** `docs-audit.yml` clones every active repository, runs the blocks, currency and
link checks against CoreForge's `main` (a release elsewhere can make a document stale without
any change in its repository) and keeps one issue per repository with findings in CoreForge,
titled `docs-audit: <repository>` and labelled `docs-audit`; the issue is closed when the
repository is clean. Commands are checked in each repository's own pull requests, where its CLIs
are installed.

**Fixing a finding.** `coreforge docs-blocks --write --repo NAME` refreshes the generated
blocks; a command or link finding is fixed in the document (or marked `coreforge: no-check`
when the example is meant to fail); a `doc-currency` finding names the fact and its source.

## Adopting the baseline in a repository

1. Copy `sdlc/templates/hygiene.yml` to `.github/workflows/hygiene.yml` and set the commit of the
   CoreForge release it pins (and its version in the comment, such as `# v0.1.0`; Dependabot
   reads that comment to propose the next release).
2. Copy `sdlc/templates/dependabot-actions.yml` to `.github/dependabot.yml`; a code repository
   adds its `pip` or `uv` entry.
3. Copy `sdlc/templates/SECURITY.md` and `sdlc/templates/_typos.toml` to the repository root.
4. Mention the `hygiene` check in the repository's `CONTRIBUTING.md` or `README.md`, copy
   `sdlc/templates/doc-currency.toml` and `sdlc/templates/pull_request_template.md`, and put the
   generated `versions` and `links` blocks in `README.md` or `STATUS.md` (`coreforge docs-blocks
   --write`).
5. A code repository also copies `sdlc/templates/code.yml` and sets `install`, `ruff-paths` and
   `mypy-paths` and `minimum-python-command` (the tests, or a fast subset, run on the stack's
   minimum Python) for its layout (for example `install: python -m pip install -r
   requirements-dev.txt -e .`).
6. A repository that releases with `workflow_dispatch` can replace its release script with
   `sdlc/templates/release.yml`, listing its `version-files`; a build job that uploads an
   artifact passes it as `artifact-name` so the release attaches it with its checksums.
7. A repository with a documentation site copies `sdlc/templates/pages.yml`, sets its
   `build-command` (which writes `_site`, or `site-dir`) and the pages `check-pages` opens after
   deploying. The caller job grants `pages: write` and `id-token: write`.

## From report-only to blocking

1. Open the latest `hygiene` run on `main` and read its job summary: each tool reports its count.
2. Fix the findings, or add genuine words to `_typos.toml`. Do not silence a secret finding:
   rotate the secret first, then record the false positive in `.gitleaksignore` with its
   fingerprint.
3. When the summary shows zero for every tool, set `enforce: true` in `hygiene.yml` in its own
   pull request.
4. After it is merged, the Owner runs `sdlc/repo-settings.sh <repository>`: the registry
   (`sdlc/repos.json`) gives the baseline jobs (`hygiene / ...`, `content / ...`, `code / Code checks`) next to the
   repository's own CI gate, so the `main` ruleset requires them. The same steps apply to the
   content and code tiers. Since 2026-12-11 every repository of the project runs its tiers in
   blocking mode and requires them.

## Branches, commits and pull requests

- **Branches** are short-lived and named `<type>/<topic>` in lower case with hyphens, such as
  `feat/xref-checker`, `fix/portal-search` or `content/chapter-12-review`. Types:
  `feat`, `fix`, `docs`, `content`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `release`,
  `revert`. Dependabot branches (`dependabot/...`) are accepted as they are. Agents follow the same rule (Owner
  decision 2026-12-10): no tool-specific prefixes such as `claude/`. A branch is deleted when its
  pull request merges.
- **Pull request titles** follow [Conventional Commits](https://www.conventionalcommits.org/):
  `<type>(<optional scope>): <summary>`, with `!` before the colon for a breaking change, such as
  `fix(portal): keep the search box visible`. Because `main` takes squash merges only, the title
  becomes the commit on `main`, and the changelog and version bump are read from it.
- **Commits on a branch** should follow the same format, but only the pull request title is
  checked: the branch's commits are squashed away.
- **Provenance:** a tool that contributed may be named in a `Co-Authored-By` trailer; it assigns no
  role.
- The `conventions` job of `reusable-hygiene.yml` checks the branch name and the title on every
  pull request. Its patterns are the inputs `branch-pattern` and `title-pattern`.

## Release conventions

- Semantic versions; tags `vX.Y.Z` (the hub keeps `toolkit-v*` and the template keeps
  `template-v*`). CoreForge releases the same way, so callers pin a released commit.
- Releases run through `workflow_dispatch` with a dry run where offered, and publish checksums.
- Every pull request that changes behaviour updates `CHANGELOG.md` or the release notes.

## Updating a tool version

The tool versions are pinned in the `env` block of `reusable-hygiene.yml`. Bump them in one pull
request, run it on this repository, and record the change in `CHANGELOG.md`. After the release,
the callers pick it up through Dependabot.

## Moving a caller from HandbookForge to CoreForge

Callers that still pin `cesarcastrocuba/handbookforge/.github/workflows/reusable-hygiene.yml`
keep working, because a commit pin never changes. To move one, replace the `uses:` line with
`cesarcastrocuba/coreforge/.github/workflows/reusable-hygiene.yml@<commit> # vX.Y.Z` and point the
repository's `CONTRIBUTING.md` to this guide. The inputs are the same.
