# Status

**This file is the single source of current status for CoreForge.** Decisions and their rationale
live only in [`docs/decisions.md`](docs/decisions.md).

**Updated:** 2026-12-11

## Current facts

| Item | State |
| --- | --- |
| Repository | Public, created by the Owner on 2026-12-10 (`CF-DEC-001`) |
| SDLC baseline | Common tier released in `v0.1.0`. The hub, the four books, the three case sites and DocForge call CoreForge `v0.1.0`; HandbookForge calls `v0.3.0` and has no copy of the baseline any more; the template takes it in its next release |
| Code and content tiers | Code tier: `reusable-code.yml` (`0.4.0`), report-only in the hub, HandbookForge and DocForge, blocking in CoreForge; CodeQL by default setup through `repo-settings.sh`. Content tier: `reusable-content.yml` (`0.5.0`; `0.6.0` adds the weekly external link check, `external-links`); adoption in the template, the books and the case sites follows |
| Shared utilities | `CF-DEC-002`, `CF-DEC-003`: the forge contract ([`docs/contract.md`](docs/contract.md)) and the `coreforge` package (conventions, reproducible time, pull request reports, licenses since `0.3.0`). The code and release workflows use it; HandbookForge is the first forge to build on it |

## Next actions

1. Adopt the content tier (`content.yml`) in the template, the four books and the three case sites.
2. HandbookForge builds `doctor`, `status`, `release` and `upgrade` on `coreforge`; then DocForge
   adopts it; MediaForge starts on it.
3. Turn the code and content tiers to blocking per repository once their findings are clean.
