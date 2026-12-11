# Decisions

Owner decisions for CoreForge, numbered `CF-DEC-NNN`. The SDLC baseline was approved in the
project on 2026-12-10 and first recorded in HandbookForge (`sdlc/README.md` there); this register
starts with its move.

| ID | Status | Decision | Rationale |
| --- | --- | --- | --- |
| CF-DEC-001 | Approved | Owner decision 2026-12-10: the Owner created `coreforge` (public) as the common base of the forges. It holds (1) the SDLC baseline now in HandbookForge (`sdlc/`, the reusable workflows, `sdlc/repo-settings.sh`, the conventions: `<type>/<topic>` branches, Conventional Commit titles, squash only) and (2) utilities shared by HandbookForge, DocForge and the future MediaForge. Product-specific logic stays in each forge. The eleven repositories repin their callers here; HandbookForge drops its copies. | A repository named `.github` cannot be added to the agents' project, and the baseline should not live inside one product. MediaForge starts from this base. |
| CF-DEC-002 | Approved | Owner decision 2026-12-10 (reuse as much as possible of the utilities that several products need): every generic part of the forges lives in CoreForge and the forges import it. The first shared part is the forge contract ([`contract.md`](contract.md)): one result model with stable problem codes, text/JSON/CI output and exit codes 0/1/2; the common commands `doctor`, `status`, `release` and `upgrade`; `build-info.json` and `SHA256SUMS`; exact pins with tag comments. It ships as the stdlib-only Python package `coreforge`, installed from Git at a released commit. Each forge keeps its own CLI framework and its product logic. | HandbookForge and DocForge already wrote the same pieces twice (issue models, doctor, status, lock checks, release scripts) and MediaForge would write them a third time. A stdlib-only package adds no dependency to any forge. |
| CF-DEC-003 | Approved | Owner decision 2026-12-10: CoreForge takes good practices proven in another of the Owner's projects, reimplemented from scratch and generically, never by copying that project's code: one convention checker for local hooks and CI, rulesets as code, a license policy check, reproducible build time and an updated-in-place pull request report. The code tier (Ruff, mypy, dependency audit, licenses) ships as a reusable workflow here. | The practices are generic and already worked; writing them anew keeps this public repository free of material from a private one. |
| CF-DEC-004 | Approved | Owner decision 2026-12-11: the common, code and content tiers become blocking in every repository of the project. Each repository fixes its findings (or records a scoped, commented exception such as a Ruff per-file ignore) and sets `enforce: true` in one `ci/sdlc-enforce` pull request; the template ships it as `1.20.1`. `repo-settings.sh` then lists the baseline job names in `REQUIRED_CHECKS` so the `main` ruleset requires them. A new repository may start in report-only mode only until its first clean run. | Report-only findings were ignored once the counts reached zero; required checks keep them at zero. The hub's catalog batch branches move to `chore/catalog-batch-<run>` so they pass the branch convention. |

## Recording a decision

1. Add the proposal in a pull request with context, alternatives and consequences.
2. Keep the status **Proposed** until the Owner confirms it.
3. Do not rewrite an approved decision; supersede it with a new row that references the old ID.
