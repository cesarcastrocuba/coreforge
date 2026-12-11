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
#   - CodeQL default setup on the code repositories (CODE_REPOS below);
#   - required status checks on "main": each repository's own CI gate and the blocking SDLC
#     baseline jobs (hygiene, and content or code) it runs (REQUIRED_CHECKS below).
#
#   sdlc/repo-settings.sh --report           # show classic branch protection left on "main"
#                                            # and rulesets that sdlc/rulesets/ does not manage
set -euo pipefail

OWNER="cesarcastrocuba"
ALL_REPOS=(
  coreforge handbookforge handbooks-hub handbooks-template handbook-sample-01
  handbook-solutions-architecture handbook-software-architecture handbook-enterprise-architecture
  docforge docforge-solutions-architecture docforge-software-architecture
  docforge-enterprise-architecture designforge diagramforge mediaforge
)

DRY_RUN=0
REPORT=0
REPOS=()
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --report) REPORT=1 ;;
    -h|--help) sed -n '2,19p' "$0"; exit 0 ;;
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

# The check names each repository's CI reports on pull requests (job names, or job display names),
# separated by ";" because a name may contain spaces. The SDLC baseline jobs of a reusable workflow
# report as "<caller job> / <job name>"; a job that is skipped (the preview build of a repository
# that has none, the conventions job on a push) counts as passed.
HYGIENE="hygiene / Workflow lint;hygiene / Secret scan;hygiene / Spelling and editorconfig;hygiene / Branch and title conventions"
CONTENT="content / Documentation lint;content / Preview build"
CODE="code / Code checks"
declare -A REQUIRED_CHECKS=(
  [coreforge]="checks;$HYGIENE;$CONTENT;$CODE"
  [handbookforge]="checks;quickstart;template-install;publication-build;$HYGIENE;$CODE"
  [handbooks-hub]="checks;portal-preview;$HYGIENE;$CODE"
  [handbooks-template]="Fast checks;$HYGIENE;$CONTENT"
  [handbook-sample-01]="Fast checks;$HYGIENE;$CONTENT"
  [handbook-solutions-architecture]="Fast checks;$HYGIENE;$CONTENT"
  [handbook-software-architecture]="Fast checks;$HYGIENE;$CONTENT"
  [handbook-enterprise-architecture]="Fast checks;$HYGIENE;$CONTENT"
  [docforge]="tests;sensitive-data;$HYGIENE;$CODE"
  [docforge-solutions-architecture]="documents;$HYGIENE;$CONTENT"
  [docforge-software-architecture]="documents;$HYGIENE;$CONTENT"
  [docforge-enterprise-architecture]="documents;$HYGIENE;$CONTENT"
  [designforge]="checks;$HYGIENE;$CODE"
  [diagramforge]="checks;$HYGIENE;$CODE"
  [mediaforge]="checks;$HYGIENE;$CODE"
)

# The rulesets live as JSON in sdlc/rulesets/ (one file per ruleset, matched by its "name"). The
# "main" ruleset gets each repository's required checks added here.
RULESETS_DIR="$(cd "$(dirname "$0")" && pwd)/rulesets"
# When the script was downloaded on its own, fetch the ruleset files from CoreForge's main.
if [ ! -d "$RULESETS_DIR" ]; then
  RULESETS_DIR="$(mktemp -d)"
  for name in main release-tags; do
    gh api "repos/$OWNER/coreforge/contents/sdlc/rulesets/$name.json" --jq .content | base64 -d > "$RULESETS_DIR/$name.json"
  done
fi

# Code repositories get CodeQL "default setup" (free on public repositories): GitHub picks the
# languages and runs it on pull requests and weekly, with no workflow to maintain.
CODE_REPOS=" coreforge handbookforge handbooks-hub docforge mediaforge "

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

# The required checks of one repository, one per line (a check name may contain spaces).
required_checks() {
  tr ';' '\n' <<< "${REQUIRED_CHECKS[$1]:-}"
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
    -F delete_branch_on_merge=true \
    -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=PR_BODY
  run -X PUT "repos/$OWNER/$repo/vulnerability-alerts"
  run -X PUT "repos/$OWNER/$repo/automated-security-fixes"
  run -X PUT "repos/$OWNER/$repo/private-vulnerability-reporting"
  run -X PATCH "repos/$OWNER/$repo" \
    -f "security_and_analysis[secret_scanning][status]=enabled" \
    -f "security_and_analysis[secret_scanning_push_protection][status]=enabled"
  if [[ "$CODE_REPOS" == *" $repo "* ]]; then
    enable_codeql "$repo"
  fi
  mapfile -t checks < <(required_checks "$repo")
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
