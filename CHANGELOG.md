# Changelog

All notable changes to CoreForge are recorded here. The format follows Keep a Changelog; versions
use semantic versioning.

## [Unreleased]

## [0.2.0] - 2026-12-10

### Added

- The forge contract (`docs/contract.md`, `CF-DEC-002`) and the stdlib-only Python package
  `coreforge` (Python 3.11+): `result` (`Problem`, `Result`, text, JSON
  `coreforge.result/v1` and GitHub annotations, exit codes 0/1/2), `doctor` (tool probes with
  minimum versions), `buildinfo` (`build-info.json` `coreforge.build-info/v1` and
  `SHA256SUMS`, verification), `ci` (job summary and annotations), `release` (semantic
  version, version files, changelog section, existing tag) and `pins` (exact Git pins, remote
  tags, newest release), and the `coreforge` command with `release-check`, `build-info`,
  `verify-checksums`, `check-pins` and `ci-report`.
- `make check` and the `checks` job also run Ruff, mypy (strict) and pytest on Python 3.11.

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
