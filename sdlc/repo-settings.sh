#!/usr/bin/env bash
# Applies the repository settings of the CoreForge SDLC baseline (sdlc/README.md) to every repository of
# the project. Run it once by the Owner, from a terminal where `gh` is signed in with admin rights
# on the repositories. It is idempotent: running it again updates the same rulesets by name.
#
#   sdlc/repo-settings.sh --dry-run          # print what would change
#   sdlc/repo-settings.sh                    # apply to every repository
#   sdlc/repo-settings.sh docforge           # apply to the named repositories only
#
# What it sets on each repository:
#   - squash merge only, PR title as the commit title, delete the branch after merging;
#   - Dependabot alerts and security updates, secret scanning with push protection and private
#     vulnerability reporting;
#   - the rulesets in sdlc/rulesets/*.json, matched by name:
#     "main": pull request required, no force-push, no deletion, linear history;
#     "release-tags": release tags (v*, toolkit-v*, template-v*) cannot be moved or
#     deleted; creating them stays allowed for the release workflows.
#   - CodeQL default setup on the code repositories;
#   - required status checks on "main": each repository's own CI gate and the blocking SDLC
#     baseline jobs (hygiene, and content or code) it runs.
# The repositories, their kinds and checks come from the registry sdlc/repos.json; a repository
# with "status": "pending" (no CI yet) gets everything except required checks and CodeQL.
#
#   sdlc/repo-settings.sh --report           # show classic branch protection left on "main"
#                                            # and rulesets that sdlc/rulesets/ does not manage
set -euo pipefail

SDLC_DIR="$(cd "$(dirname "$0")" && pwd)"
# The repositories, their kinds, required checks and CodeQL come from the registry
# sdlc/repos.json (coreforge.repos/v1); adding a repository means adding one entry there.
# When the script was downloaded on its own, the registry and the rulesets are fetched from
# CoreForge's main.
fetch_sdlc_file() {
  gh api "repos/cesarcastrocuba/coreforge/contents/sdlc/$1" --jq .content | base64 -d > "$2"
}
REGISTRY="$SDLC_DIR/repos.json"
if [ ! -f "$REGISTRY" ]; then
  REGISTRY="$(mktemp)"
  fetch_sdlc_file repos.json "$REGISTRY"
fi

# Reads the registry. `registry owner`, `registry repos` (every repository), `registry checks REPO`
# (the checks the main ruleset requires: none while the repository is pending), `registry codeql
# REPO` (prints yes or no). Plain python3 with the standard library, so any Python 3 works.
registry() {
  python3 - "$REGISTRY" "$@" <<'PY'
import json, sys
data = json.load(open(sys.argv[1]))
what = sys.argv[2]
kinds = data["kinds"]
repos = {r["name"]: r for r in data["repos"]}
def tiers(r):
    return r.get("tiers", kinds[r["kind"]].get("tiers", []))
def active(r):
    return r.get("status", "active") == "active"
if what == "owner":
    print(data["owner"])
elif what == "repos":
    print("\n".join(r["name"] for r in data["repos"]))
elif what == "checks":
    r = repos[sys.argv[3]]
    if active(r):
        checks = list(r.get("checks", []))
        for tier in tiers(r):
            checks += data["tiers"][tier]
        print("\n".join(checks))
elif what == "codeql":
    r = repos[sys.argv[3]]
    print("yes" if active(r) and r.get("codeql", kinds[r["kind"]].get("codeql", False)) else "no")
PY
}

OWNER="$(registry owner)"
mapfile -t ALL_REPOS < <(registry repos)

DRY_RUN=0
REPORT=0
REPOS=()
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --report) REPORT=1 ;;
    -h|--help) sed -n '2,25p' "$0"; exit 0 ;;
    *) REPOS+=("$arg") ;;
  esac
done
[ ${#REPOS[@]} -eq 0 ] && REPOS=("${ALL_REPOS[@]}")

run() {
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "  would run: gh api $*"
  else
    gh api "$@" > /dev/null
  fi
}

# Creates the named ruleset or replaces the one that already has that name.
apply_ruleset() {
  local repo="$1" name="$2" body="$3" id
  id=$(gh api "repos/$OWNER/$repo/rulesets" --jq ".[] | select(.name == \"$name\") | .id" || true)
  if [ -n "$id" ]; then
    if [ "$DRY_RUN" -eq 1 ]; then echo "  would update ruleset $name ($id)"; return; fi
    printf '%s' "$body" | gh api -X PUT "repos/$OWNER/$repo/rulesets/$id" --input - > /dev/null
  else
    if [ "$DRY_RUN" -eq 1 ]; then echo "  would create ruleset $name"; return; fi
    printf '%s' "$body" | gh api -X POST "repos/$OWNER/$repo/rulesets" --input - > /dev/null
  fi
}

# The rulesets live as JSON in sdlc/rulesets/ (one file per ruleset, matched by its "name"). The
# "main" ruleset gets each repository's required checks added here.
RULESETS_DIR="$SDLC_DIR/rulesets"
if [ ! -d "$RULESETS_DIR" ]; then
  RULESETS_DIR="$(mktemp -d)"
  for name in main release-tags; do
    fetch_sdlc_file "rulesets/$name.json" "$RULESETS_DIR/$name.json"
  done
fi

# Code repositories (the registry's kinds with "codeql": true) get CodeQL "default setup" (free
# on public repositories): GitHub picks the languages and runs it on pull requests and weekly,
# with no workflow to maintain.

# Turns on CodeQL default setup and reports what GitHub answered. A failure here is reported and
# counted, never fatal: the rulesets below must still be applied. GitHub configures default setup
# asynchronously, so the state is read back after the request.
CODEQL_FAILED=()
enable_codeql() {
  local repo="$1" out state
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "  would run: gh api -X PATCH repos/$OWNER/$repo/code-scanning/default-setup -f state=configured -f query_suite=default"
    return
  fi
  if ! out=$(gh api -X PATCH "repos/$OWNER/$repo/code-scanning/default-setup" \
      -f state=configured -f query_suite=default 2>&1); then
    echo "  CodeQL default setup FAILED: $out" >&2
    CODEQL_FAILED+=("$repo")
    return
  fi
  for _ in 1 2 3 4 5 6; do
    state=$(gh api "repos/$OWNER/$repo/code-scanning/default-setup" --jq .state 2>/dev/null || echo unknown)
    [ "$state" = configured ] && break
    sleep 5
  done
  echo "  CodeQL default setup: $state"
  if [ "$state" != configured ]; then
    echo "  (GitHub answered: $out)" >&2
    CODEQL_FAILED+=("$repo")
  fi
}

# Prints one ruleset file, with a required_status_checks rule for the named checks (if any).
ruleset_body() {
  local file="$1"
  shift
  python3 - "$file" "$@" <<'PY'
import json, sys
body = json.load(open(sys.argv[1]))
checks = [c for c in sys.argv[2:] if c]
if checks:
    body["rules"].append({"type": "required_status_checks", "parameters": {
        "strict_required_status_checks_policy": False, "do_not_enforce_on_create": False,
        "required_status_checks": [{"context": c} for c in checks]}})
print(json.dumps(body, indent=2))
PY
}

if [ "$REPORT" -eq 1 ]; then
  for repo in "${REPOS[@]}"; do
    if out=$(gh api "repos/$OWNER/$repo/branches/main/protection" 2>/dev/null); then
      echo "$repo: classic protection on main (remove it; the rulesets replace it):"
      printf '%s' "$out" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  checks:", (d.get("required_status_checks") or {}).get("contexts"), "| reviews:", bool(d.get("required_pull_request_reviews")), "| admins:", d["enforce_admins"]["enabled"])'
      echo "  remove: gh api -X DELETE repos/$OWNER/$repo/branches/main/protection"
    else
      echo "$repo: no classic protection on main"
    fi
    managed=$(python3 -c 'import json,sys; print("\n".join(json.load(open(f))["name"] for f in sys.argv[1:]))' "$RULESETS_DIR"/*.json)
    gh api "repos/$OWNER/$repo/rulesets" --jq '.[].name' | while read -r name; do
      grep -qxF "$name" <<< "$managed" || echo "  ruleset not managed by sdlc/rulesets/: $name"
    done
  done
  exit 0
fi

for repo in "${REPOS[@]}"; do
  echo "== $OWNER/$repo"
  run -X PATCH "repos/$OWNER/$repo" \
    -F allow_squash_merge=true -F allow_merge_commit=false -F allow_rebase_merge=false \
    -F delete_branch_on_merge=true -F allow_auto_merge=true \
    -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=PR_BODY
  run -X PUT "repos/$OWNER/$repo/vulnerability-alerts"
  run -X PUT "repos/$OWNER/$repo/automated-security-fixes"
  run -X PUT "repos/$OWNER/$repo/private-vulnerability-reporting"
  run -X PATCH "repos/$OWNER/$repo" \
    -f "security_and_analysis[secret_scanning][status]=enabled" \
    -f "security_and_analysis[secret_scanning_push_protection][status]=enabled"
  if [ "$(registry codeql "$repo")" = yes ]; then
    enable_codeql "$repo"
  fi
  mapfile -t checks < <(registry checks "$repo")
  for file in "$RULESETS_DIR"/*.json; do
    name=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["name"])' "$file")
    if [ "$name" = "main" ]; then
      apply_ruleset "$repo" "$name" "$(ruleset_body "$file" "${checks[@]}")"
    else
      apply_ruleset "$repo" "$name" "$(ruleset_body "$file")"
    fi
  done
done
if [ ${#CODEQL_FAILED[@]} -gt 0 ]; then
  echo "CodeQL default setup is not configured in: ${CODEQL_FAILED[*]}" >&2
  echo "Open Settings > Code security > Code scanning > CodeQL analysis > Set up > Default there," >&2
  echo "or re-run this script for those repositories once the error above is fixed." >&2
fi
echo "Done. Check one repository under Settings > Rules > Rulesets."
