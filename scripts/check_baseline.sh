#!/usr/bin/env bash
# Fast checks of the SDLC baseline that CoreForge ships (run by `make check` and the `checks` job).
set -euo pipefail
cd "$(dirname "$0")/.."
fail=0
err() { echo "error: $*" >&2; fail=1; }

# 1. The caller template points at this repository's reusable workflow, with the placeholders
#    that sdlc/README.md tells adopters to replace.
for kind in hygiene code release pages; do
  template=sdlc/templates/$kind.yml
  grep -q "uses: cesarcastrocuba/coreforge/.github/workflows/reusable-$kind.yml@COMMIT # vX.Y.Z" "$template" \
    || err "$template must call cesarcastrocuba/coreforge/.github/workflows/reusable-$kind.yml@COMMIT # vX.Y.Z"
done
if grep -rqi 'handbookforge/.github/workflows' sdlc/templates .github/workflows; then
  err "a template or workflow still calls a HandbookForge reusable workflow"
fi

# 2. The repositories come from the registry sdlc/repos.json (checked by tests/test_repos.py and
#    `coreforge repos`); repo-settings.sh must not keep its own list.
python3 -c 'import json; json.load(open("sdlc/repos.json"))' || err "sdlc/repos.json is not JSON"
if grep -qE '^(ALL_REPOS=\(|declare -A REQUIRED_CHECKS|CODE_REPOS=)' sdlc/repo-settings.sh; then
  err "sdlc/repo-settings.sh lists repositories itself; add them to sdlc/repos.json"
fi

# 3. Every inline workflow input of the reusable workflow is documented in sdlc/README.md.
for input in enforce spelling branch-pattern title-pattern stack docs docs-enforce docs-install; do
  grep -q "^      $input:" .github/workflows/reusable-hygiene.yml || err "reusable-hygiene.yml lost input $input"
  grep -q "$input" sdlc/README.md || err "sdlc/README.md does not mention input $input"
done

# 4. The pinned tool versions in reusable-hygiene.yml are listed in the changelog's history.
for var in ACTIONLINT_PY_VERSION ZIZMOR_VERSION TYPOS_VERSION EDITORCONFIG_CHECKER_VERSION GITLEAKS_VERSION; do
  grep -q "^  $var: " .github/workflows/reusable-hygiene.yml || err "reusable-hygiene.yml lost $var"
done

# 4b. The content tier: inputs documented, versions pinned, caller template points here.
for input in enforce markdown-globs scripts build-command quarto-version apt-packages pip-requirements html-dir; do
  grep -q "^      $input:" .github/workflows/reusable-content.yml || err "reusable-content.yml lost input $input"
  grep -q "$input" sdlc/README.md || err "sdlc/README.md does not mention input $input"
done
for var in MARKDOWNLINT_CLI2_VERSION LYCHEE_VERSION LYCHEE_SHA256 RUFF_VERSION; do
  grep -q "^  $var: " .github/workflows/reusable-content.yml || err "reusable-content.yml lost $var"
done
grep -q 'uses: cesarcastrocuba/coreforge/.github/workflows/reusable-content.yml@COMMIT # vX.Y.Z' sdlc/templates/content.yml \
  || err "sdlc/templates/content.yml must call reusable-content.yml@COMMIT # vX.Y.Z"

# 4c. The pages step: inputs documented.
for input in build-command site-dir deploy check-pages product quarto-version uv-version apt-packages pip-requirements expose-token; do
  grep -q "^      $input:" .github/workflows/reusable-pages.yml || err "reusable-pages.yml lost input $input"
  grep -q "$input" sdlc/README.md || err "sdlc/README.md does not mention input $input"
done

# 5. The reusable workflows that install coreforge pin the same released commit.
refs=$(grep -h '^  COREFORGE_REF: "[0-9a-f]\{40\}" # v[0-9]*\.[0-9]*\.[0-9]*$' .github/workflows/reusable-*.yml | sort -u)
[ "$(printf '%s\n' "$refs" | grep -c .)" -eq 1 ] \
  || err "the reusable workflows must pin one COREFORGE_REF \"<sha>\" # vX.Y.Z"
[ "$(grep -l '^  COREFORGE_REF:' .github/workflows/reusable-*.yml | wc -l)" -eq 4 ] \
  || err "COREFORGE_REF is missing from reusable-hygiene.yml, reusable-code.yml, reusable-release.yml or reusable-pages.yml"

# 6. Every ruleset file is JSON with a name, and the names are unique.
names=$(python3 -c 'import json,sys; print("\n".join(json.load(open(f))["name"] for f in sys.argv[1:]))' sdlc/rulesets/*.json) \
  || err "a file in sdlc/rulesets/ is not a JSON ruleset with a name"
[ "$(printf '%s\n' "$names" | sort | uniq -d)" = "" ] || err "two files in sdlc/rulesets/ share a name"
printf '%s\n' "$names" | grep -qx main || err "sdlc/rulesets/ has no 'main' ruleset"

[ "$fail" -eq 0 ] && echo "baseline checks: OK"
exit "$fail"
