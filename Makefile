.PHONY: check full registry

# The registry ships in the package (coreforge.repos.packaged_registry): copy it after every edit.
registry:
	cp sdlc/repos.json src/coreforge/registry.json

PYTHON ?= python

# Fast checks: shell scripts, workflows (including the caller template), the baseline itself,
# and the coreforge package (ruff, mypy, pytest).
check:
	cmp sdlc/repos.json src/coreforge/registry.json || (echo "run: make registry" >&2; exit 1)
	shellcheck sdlc/*.sh scripts/*.sh
	actionlint
	actionlint -shellcheck= sdlc/templates/hygiene.yml sdlc/templates/code.yml sdlc/templates/release.yml sdlc/templates/content.yml
	scripts/check_baseline.sh
	$(PYTHON) -m ruff check .
	$(PYTHON) -m ruff format --check .
	$(PYTHON) -m mypy
	$(PYTHON) -m pytest -q

# Nothing slower yet; kept so every repository answers to the same two targets.
full: check
