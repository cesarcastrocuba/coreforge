.PHONY: check full

# Fast checks: shell scripts, workflows (including the caller template) and the baseline itself.
check:
	shellcheck sdlc/*.sh scripts/*.sh
	actionlint
	actionlint -shellcheck= sdlc/templates/hygiene.yml
	scripts/check_baseline.sh

# Nothing slower yet; kept so every repository answers to the same two targets.
full: check
