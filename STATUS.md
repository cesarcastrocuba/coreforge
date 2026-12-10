# Status

**This file is the single source of current status for CoreForge.** Decisions and their rationale
live only in [`docs/decisions.md`](docs/decisions.md).

**Updated:** 2026-12-10

## Current facts

| Item | State |
| --- | --- |
| Repository | Public, created by the Owner on 2026-12-10 (`CF-DEC-001`) |
| SDLC baseline | Common tier moved from HandbookForge and released as `v0.1.0`. The hub, the four books and the three case sites call CoreForge `v0.1.0`; DocForge's repin is in review; the template takes it in its next release; HandbookForge drops its copy after its 0.26.0 |
| Code and content tiers | Code tier: `reusable-code.yml` (`0.4.0`), CoreForge runs it in blocking mode; CodeQL by default setup through `repo-settings.sh`. Content tier: `reusable-content.yml`, in progress in the SDLC thread |
| Shared utilities | `CF-DEC-002`, `CF-DEC-003`: the forge contract ([`docs/contract.md`](docs/contract.md)) and the `coreforge` package (`v0.2.0` released; `0.3.0` adds conventions, reproducible time, pull request reports and licenses). No forge uses it yet; HandbookForge is first |

## Next actions

1. Remove `sdlc/` and `reusable-hygiene.yml` from HandbookForge (a "Moved" note stays).
2. HandbookForge builds `doctor`, `status`, `release` and `upgrade` on `coreforge`; then DocForge
   adopts it; MediaForge starts on it.
3. A reusable release workflow; the code and content tiers of the baseline.
