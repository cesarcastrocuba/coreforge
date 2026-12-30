# Status

**This file is the single source of current status for CoreForge.** Decisions and their rationale
live only in [`docs/decisions.md`](docs/decisions.md).

**Updated:** 2026-12-22

## Current facts

| Item | State |
| --- | --- |
| Repository | Public, created by the Owner on 2026-12-10 (`CF-DEC-001`) |
| SDLC baseline | Common tier released in `v0.1.0`; every repository of the project calls it at CoreForge `v0.16.0` (the two `pending` security books at `v0.13.1` until their next repin), same job definitions |
| Code and content tiers | Code tier: `reusable-code.yml` in CoreForge, the hub, HandbookForge, DocForge and DesignForge; CodeQL by default setup through `repo-settings.sh`. Content tier: `reusable-content.yml` (with the weekly external link check) in CoreForge, the template, the books and the three case sites. Pages: `reusable-pages.yml` (since `0.14.0`) for every forge site |
| Blocking mode | `CF-DEC-004`: every tier runs with `enforce: true` in every repository once its `ci/sdlc-enforce` pull request is merged (template `1.20.1`), and `repo-settings.sh` requires the baseline jobs in each `main` ruleset after the Owner runs it |
| Shared utilities | `CF-DEC-002`, `CF-DEC-003`: the forge contract ([`docs/contract.md`](docs/contract.md)) and the `coreforge` package (conventions, reproducible time and archives (`zip_tree` since `0.14.0`), pull request reports, licenses since `0.3.0`; static-site helpers `site`, `sitecheck`, `contrast` and the `docsite` generator since `0.7.0`, `CF-DEC-005`; the forges' common header and footer in `docsite` since `0.8.0`; the repository registry `repos` since `0.9.0`, `CF-DEC-006`, shipped in the package with case-site fields since `0.15.0`; `stack` and `stack-check` since `0.10.0`, `CF-DEC-007`; `currency` and `doc-currency`, head tags (`set_head_tags`) and the `evidence` extra since `0.16.0`, `CF-DEC-010`; `arch`, `coverage` and the testing registry since `0.17.0`, `CF-DEC-011`; `docs` and the Documentation job since `0.18.0`, `CF-DEC-012`; `scorecard`, the security rules and blocking architecture and coverage since `0.19.0`, `CF-DEC-013`). The code and release workflows use it; HandbookForge, DocForge and DesignForge build on it. The visual theme is DesignForge's |
| Repository registry | `CF-DEC-006`: `sdlc/repos.json` lists the 19 repositories (6 forges, Forge Platform, the hub, the template, 7 books of which 2 are `pending`, 3 case sites) with their sites and checks; `repo-settings.sh` reads it, `coreforge repos --catalog` checks the hub catalog against it |
| Technical stack | `CF-DEC-007`, `CF-DEC-008`: exact stack in the registry (Python 3.14 per `CF-DEC-009`, Quarto 1.11.9, uv 0.13.14, `ubuntu-24.04`, each action and forge release by version and commit, `uses` per repository); `coreforge stack-check` on every pull request, generated block in each `CONTRIBUTING.md`, daily `stack-audit`. First audit (2026-12-11): every repository drifts on forge pins (CoreForge 0.1.0 to 0.11.0, DesignForge 0.3.0 to 0.4.1, HandbookForge 0.27.0 and 0.28.0); alignment pull requests followed each release since 0.12.0. Since the 2026-12-12 extraction waves every active repository is on Python 3.14, CoreForge v0.16.0, DesignForge v0.8.0, DiagramForge v0.3.0, DocForge v0.8.0 and HandbookForge v0.34.0 where it uses them, and the registry names those releases. Since 2026-12-12 the registry also pins the quality and build tools (`stack.tools`: ruff, mypy, pytest, pip-audit, actionlint, zizmor, gitleaks, typos, editorconfig-checker, markdownlint-cli2, lychee, Playwright) and `stack-check` checks every literal tool version; the local audit of that day found every active repository on the registry's tools (callers' pull-request check reads them from CoreForge `0.17.0` on) |
| Site template | `CF-DEC-017` (`0.24.0`): `coreforge.quartosite` (a section's menu and sidebar from one list of pages, the Project section in four groups, the whole `_quarto.yml`) and `coreforge.projectsite` (Project pages from data); DesignForge draws the look (`DF-DEC-014`). DocForge and DiagramForge are on it; `CF-DEC-018` (`0.25.0`): `coreforge.sitebuild`, the shared parts of a site builder (links, Commands page, redirects, link check), for CoreForge, DesignForge and MediaForge (phase F4); `CF-DEC-019` (`0.26.0`): the Project pages and the FAQ take the platform's look; `0.27.0`: the platform draws its Decisions and Roadmap with the same functions. |
| Stack sync | `CF-DEC-016` (released in `0.23.0`): `coreforge repin` and `coreforge stack-sync`; `stack-sync.yml` opens the registry pull request and one alignment pull request per drifting repository every six hours. It reports only until the Owner adds the secret `STACK_SYNC_TOKEN`; `STACK_SYNC_AUTOMERGE=true` lets green alignment pull requests merge themselves. |
| Testing strategy | `CF-DEC-011` (`PLAT-DEC-007`, released in `0.17.0`): registry `layers`, `layer`, `site_only`, `stdlib_only`, `coverage.floor` and `testing`; `coreforge arch-check`, `coreforge coverage` and `coreforge testing`; code tier "Architecture" and "Coverage" jobs. `CF-DEC-013` (released in `0.19.0`): both block by default and are required checks; Ruff `S`, weekly OpenSSF Scorecard, SBOM and attestations in releases, `site-mixed-content`, input-safety tests. Floors: CoreForge 85, DesignForge 90, DiagramForge 65, HandbookForge 75, hub 95, MediaForge 90, DocForge 85 (measured in its own `tests` job, 88 %) |
| Verified documentation | `CF-DEC-012` (`PLAT-DEC-008`, released in `0.18.0`): `coreforge docs-check` (generated blocks, `doc-currency.toml`, commands against `--help`, links between repositories) and `docs-touched` in the common tier's "Documentation" job, report-only for a week after the cascade, then blocking; daily `docs-audit` keeps one issue per repository here. Local run on 2026-12-14: every forge's commands match its `--help` (DocForge 323 commands checked), no broken link between repositories, no repository has `doc-currency.toml` yet |
| Documentation sites | `reusable-pages.yml` (`0.14.0`): build, Pages deployment and `coreforge site-check` for every forge site; since `0.20.0` `coreforge-docsite` draws the shared hero, breadcrumbs, contents row, search index and 404 page (`CF-DEC-014`); CoreForge's own `pages` workflow calls the copy under test |
| Documentation site | `pages` workflow: the common Quarto template of the forge sites (`CF-DEC-018`; `docsite/` with `quartosite`, `projectsite`, `sitebuild` and DesignForge `v0.16.1`), 50 pages, rebuilt every six hours, deployed from `main` to <https://cesarcastrocuba.github.io/coreforge/> |

## Extraction clean-up

The extraction clean-up table (`CF-DEC-005`: every extraction deletes the original in the forge it
left) moved to the Forge Platform roadmap, which spans every repository (`PLAT-DEC-001`,
`PLAT-DEC-002`): <https://cesarcastrocuba.github.io/forge-platform/roadmap.html#extraction-clean-up>.
Row updates go to `docs/roadmap.md` in `cesarcastrocuba/forge-platform`.

## Next actions

1. The Owner re-runs `sdlc/repo-settings.sh` from `main` so the rulesets also require
   "code / Minimum Python" (added to the registry's code tier by `CF-DEC-008`).
2. HandbookForge builds `doctor`, `status`, `release` and `upgrade` on `coreforge`; then DocForge
   adopts it; MediaForge starts on it, with the baseline in blocking mode from its first pull
   request.
3. Raise the Ruff rule set to `B,I` and add `ruff-format: true` per repository, each after its
   own clean-up pull request.
4. Testing strategy (`CF-DEC-013`, released in `0.19.0`): repin every repository (HandbookForge, the
   hub and MediaForge set `test-command`, release callers grant attestation permissions), set
   DocForge's floor from its first measured run, then the Owner re-runs `repo-settings.sh` so
   "code / Architecture" and "code / Coverage" are required. Later: mark tests by type, clear the
   Ruff `S` findings and enforce them per repository.
5. Verified documentation (`CF-DEC-012`, CoreForge `0.18.0`): one pull
   request per repository adds `doc-currency.toml`, the generated blocks in `README.md` and
   `STATUS.md`, the pull request template and `docs-install`; a week later `docs-enforce: true` and
   "hygiene / Documentation" in the registry's required checks (the Owner re-runs
   `repo-settings.sh`).
