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
| Shared utilities | `CF-DEC-002`, `CF-DEC-003`: the forge contract ([`docs/contract.md`](docs/contract.md)) and the `coreforge` package (conventions, reproducible time, pull request reports, licenses since `0.3.0`; static-site helpers `site`, `sitecheck`, `contrast` and the `docsite` generator since `0.7.0`, `CF-DEC-005`). The code and release workflows use it; HandbookForge is the first forge to build on it. The visual theme goes to DesignForge |
| Documentation site | `pages` workflow: `coreforge-docsite` with the DesignForge `0.2.0` site theme, deployed from `main` to <https://cesarcastrocuba.github.io/coreforge/> |

## Next actions

1. Merge the `ci/sdlc-enforce` pull requests, publish template `1.20.1`, then the Owner runs
   `sdlc/repo-settings.sh` so the rulesets require the baseline jobs.
2. HandbookForge builds `doctor`, `status`, `release` and `upgrade` on `coreforge`; then DocForge
   adopts it; MediaForge starts on it, with the baseline in blocking mode from its first pull
   request.
3. Raise the Ruff rule set to `B,I` and add `ruff-format: true` per repository, each after its
   own clean-up pull request.
