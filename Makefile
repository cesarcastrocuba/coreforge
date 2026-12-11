.PHONY: check full

PYTHON ?= python

# Fast checks: shell scripts, workflows (including the caller template), the baseline itself,
# and the coreforge package (ruff, mypy, pytest).
check:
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
