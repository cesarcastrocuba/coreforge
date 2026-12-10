# Changelog

All notable changes to CoreForge are recorded here. The format follows Keep a Changelog; versions
use semantic versioning.

## [Unreleased]

## [0.1.0] - 2026-12-10

### Added

- SDLC baseline, moved from HandbookForge (`sdlc/` and `reusable-hygiene.yml` at HandbookForge
  `cf20114`, `CF-DEC-001`): the reusable workflow `reusable-hygiene.yml` (branch name and
  Conventional Commit title, actionlint, zizmor, gitleaks, typos, editorconfig-checker;
  report-only unless `enforce: true`), the caller and policy templates under `sdlc/templates/`,
  and `sdlc/repo-settings.sh`, which now also manages `coreforge` (required check `checks`).
  Inputs and tool versions are unchanged, so a caller moves by changing its `uses:` line only.
- CoreForge's own gates: `ci` (`checks`: shellcheck, actionlint on the workflows and the caller
  template, `scripts/check_baseline.sh`) and `hygiene` in blocking mode; Dependabot for actions;
  `release` workflow for `vX.Y.Z` tags; `.editorconfig`, `SECURITY.md`, `_typos.toml`.

### Fixed

- `reusable-hygiene.yml`: the actionlint step no longer trips shellcheck SC2016 on its own Go
  template (a comment-only change; behaviour is the same).
