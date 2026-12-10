# Status

**This file is the single source of current status for CoreForge.** Decisions and their rationale
live only in [`docs/decisions.md`](docs/decisions.md).

**Updated:** 2026-12-10

## Current facts

| Item | State |
| --- | --- |
| Repository | Public, created by the Owner on 2026-12-10 (`CF-DEC-001`) |
| SDLC baseline | Common tier moved from HandbookForge; first release `v0.1.0` pending the Owner's approval. Callers still pin HandbookForge `3906b02` until their repin pull requests merge |
| Code and content tiers | Not shipped yet (Ruff, mypy, CodeQL, pip-audit; HTML build on pull requests, Markdown lint); they will ship here as reusable workflows |
| Shared utilities | None extracted. A plan goes to the Owner before any code moves |

## Next actions

1. Owner: merge the first pull request, apply the settings with
   `bash sdlc/repo-settings.sh coreforge`, approve `v0.1.0`.
2. Repin the ten callers to `coreforge@v0.1.0` and remove `sdlc/` and `reusable-hygiene.yml` from
   HandbookForge (a "Moved" note stays).
3. Code and content tiers, then the shared-utility extractions the Owner approves.
