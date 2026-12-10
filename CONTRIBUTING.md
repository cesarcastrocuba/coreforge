# Contributing

## Checks

```bash
make check    # shellcheck, actionlint, baseline checks, ruff, mypy, pytest
make full     # the same today
```

The `ci` workflow runs `make check` as the `checks` job, the required check on `main`. The
`hygiene` workflow runs this repository's own reusable workflow at the pull request's commit, in
blocking mode (`enforce: true`): CoreForge must pass the baseline it ships. Add a real word that
`typos` flags to `_typos.toml`.

Set up the package once with `python -m venv .venv && .venv/bin/pip install -e ".[dev]"` and run
`make check PYTHON=.venv/bin/python` (shellcheck and actionlint come from `pip install
shellcheck-py actionlint-py`).

## Pull requests

- Branch `<type>/<topic>`, title as a Conventional Commit, squash merge only
  ([conventions](sdlc/README.md#branches-commits-and-pull-requests)).
- One concern per pull request. Update `CHANGELOG.md` under `[Unreleased]` and, when behaviour
  changes for callers, `sdlc/README.md`.
- The description states purpose, files, commands run with results, checks not run and open Owner
  decisions.

## Releasing

1. Move the `[Unreleased]` entries to `## [X.Y.Z] - YYYY-MM-DD` in a pull request.
2. After it merges, the Owner (or an agent with the Owner's approval) runs the `release`
   workflow with `version: X.Y.Z`, first with `dry_run: true`.
3. Callers move to the new commit through Dependabot, or in one pull request per repository.
