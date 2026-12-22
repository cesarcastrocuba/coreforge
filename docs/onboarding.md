# Onboarding

Your first day on CoreForge: set up, run the checks, make a change and see it on the site.

## 1. Read the rules

[`AGENTS.md`](../AGENTS.md) sets the roles (Owner, Implementer, Reviewer) and the rules: callers
pin a released commit, released tags never move, shared code moves here only after an Owner
decision names it, and no build result is ever invented. [Contributing](../CONTRIBUTING.md) has
the branch and pull request conventions.

## 2. Set up and check

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
make check PYTHON=.venv/bin/python   # registry copy, shellcheck, actionlint, ruff, mypy, pytest
```

`make check` also needs `shellcheck` and `actionlint` on the path; CI runs them on every pull
request.

## 3. Know where things are

The [Codebase guide](codebase-guide.md) maps the folders; [Architecture](architecture.md) says how
the parts fit. The [Baseline](../baseline/index.qmd) pages explain each tier and module.

## 4. Make a change

1. Branch from `main` as `<type>/<topic>` (`feat/site-builder`, `fix/audit-ignore`).
2. Change the code, its tests, `CHANGELOG.md` under `Unreleased`, and the page that documents it.
3. A change to a reusable workflow's inputs that makes a passing caller fail is breaking: say so
   in the changelog and release it as a new minor version.
4. Open the pull request with a Conventional Commit title and the commands you ran.

## 5. See it on the site

```bash
pip install ".[site]" pyyaml -r requirements-site.txt
python -m docsite fetch-project   # facts from GitHub (optional; needs network)
python -m docsite build && python -m docsite check
quarto render _docsite           # the site in _docsite/_site
```
