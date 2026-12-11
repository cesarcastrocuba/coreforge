# Status

**This file is the single source of current status for CoreForge.** Decisions and their rationale
live only in [`docs/decisions.md`](docs/decisions.md).

**Updated:** 2026-12-11

## Current facts

| Item | State |
| --- | --- |
| Repository | Public, created by the Owner on 2026-12-10 (`CF-DEC-001`) |
| SDLC baseline | Common tier released in `v0.1.0`; every repository of the project calls it (HandbookForge and the template at `v0.3.0`, the others at `v0.1.0`, same job definitions) |
| Code and content tiers | Code tier: `reusable-code.yml` (`0.4.0`) in CoreForge, the hub, HandbookForge and DocForge; CodeQL by default setup through `repo-settings.sh`. Content tier: `reusable-content.yml` (`0.6.0`, with the weekly external link check) in CoreForge, the template (`1.20.0`), the four books and the three case sites |
| Blocking mode | `CF-DEC-004`: every tier runs with `enforce: true` in every repository once its `ci/sdlc-enforce` pull request is merged (template `1.20.1`), and `repo-settings.sh` requires the baseline jobs in each `main` ruleset after the Owner runs it |
| Shared utilities | `CF-DEC-002`, `CF-DEC-003`: the forge contract ([`docs/contract.md`](docs/contract.md)) and the `coreforge` package (conventions, reproducible time, pull request reports, licenses since `0.3.0`; static-site helpers `site`, `sitecheck`, `contrast` and the `docsite` generator since `0.7.0`, `CF-DEC-005`; the forges' common header and footer in `docsite` since `0.8.0`; the repository registry `repos` since `0.9.0`, `CF-DEC-006`; `stack` and `stack-check` since `0.10.0`, `CF-DEC-007`). The code and release workflows use it; HandbookForge is the first forge to build on it. The visual theme goes to DesignForge |
| Repository registry | `CF-DEC-006`: `sdlc/repos.json` lists the 19 repositories (6 forges, Forge Platform, the hub, the template, 7 books of which 3 are `pending`, 3 case sites) with their sites and checks; `repo-settings.sh` reads it, `coreforge repos --catalog` checks the hub catalog against it |
| Technical stack | `CF-DEC-007`, `CF-DEC-008`: exact stack in the registry (Python 3.14 per `CF-DEC-009`, Quarto 1.11.9, uv 0.13.14, `ubuntu-24.04`, each action and forge release by version and commit, `uses` per repository); `coreforge stack-check` on every pull request, generated block in each `CONTRIBUTING.md`, daily `stack-audit`. First audit (2026-12-11): every repository drifts on forge pins (CoreForge 0.1.0 to 0.11.0, DesignForge 0.3.0 to 0.4.1, HandbookForge 0.27.0 and 0.28.0); alignment pull requests followed the 0.12.0 release: every product is on Python 3.14, CoreForge v0.12.1, DesignForge v0.4.3 and HandbookForge v0.29.0 where it uses them, and the registry names those releases |
| Documentation site | `pages` workflow: `coreforge-docsite` with the DesignForge `0.4.0` site theme (common header and footer, `DF-DEC-003`), deployed from `main` to <https://cesarcastrocuba.github.io/coreforge/> |

## Extraction clean-up

Every extraction ends by deleting the original in the forge it left (`CF-DEC-005`, DiagramForge
`DG-DEC-001`). A row is closed only when the copy is gone from `main` and the forge pins the
released package instead.

| Original copy | Moved to | Deleted by | State |
| --- | --- | --- | --- |
| DocForge `src/docforge/diagrams/` and its engine tests | DiagramForge `0.1.0` | DocForge PR 53 | Done (2026-12-11) |
| HandbookForge theme: `design/tokens.json`, token schema, fonts, `render_data/html`, `portal.css`, DOCX and Typst references, favicon | DesignForge `0.2.0` | HandbookForge PR 24 | Done (2026-12-11) |
| HandbookForge's generators of DesignForge assets (`generate_reference_docx.py`, `subset_web_fonts.py`) | DesignForge | DesignForge and HandbookForge PRs | Pending |
| HandbookForge web utilities: `llms.txt`, sitemap and head metadata in `book_seo.py`/`portal_seo.py`, `site_check.py`, contrast | CoreForge `0.7.0` (`site`, `sitecheck`, `contrast`) | HandbookForge PR 25; `handbookforge.site_check` stays as a forwarder until template and hub call `coreforge site-check`; contrast arrives through DesignForge `0.3.0` | Done (2026-12-11; the forwarder goes with the template and hub switch) |
| DocForge look and web duplicates: copied TTF fonts, `llms_txt` in `design/portal.py`, `contrast_ratio`, the web look taken from HandbookForge | DesignForge `0.2.0` and CoreForge `0.7.0` | DocForge PR 54 | Done (2026-12-11) |
| DesignForge's own `contrast_ratio` | CoreForge `0.7.0` `contrast` | DesignForge PR 5, released in `0.3.0` | Done (2026-12-11) |
| Handbook site chrome that DocForge borrows from HandbookForge (`site_chrome`, `reading_site.mark_table_scrollers`, portal `metadata.html`, `portal_markup.icon`, `stars.source_item`) | DesignForge `0.3.0` `sitechrome` (`DF-DEC-002`) | HandbookForge PR 26; DocForge PR 55 (DocForge no longer installs HandbookForge) | Done (2026-12-11) |
| The books' three `scripts/render_diagrams.py` copies (Solutions, Software, Enterprise) | One shared renderer (DiagramForge phase D3) | One PR per book | Pending |

DiagramForge's packaged tokens (`tokens/*.json`) are not a copy to delete: they are its standalone
default when no host answers.

## Next actions

1. Merge the `ci/sdlc-enforce` pull requests, publish template `1.20.1`, then the Owner runs
   `sdlc/repo-settings.sh` so the rulesets require the baseline jobs.
2. HandbookForge builds `doctor`, `status`, `release` and `upgrade` on `coreforge`; then DocForge
   adopts it; MediaForge starts on it, with the baseline in blocking mode from its first pull
   request.
3. Raise the Ruff rule set to `B,I` and add `ruff-format: true` per repository, each after its
   own clean-up pull request.
