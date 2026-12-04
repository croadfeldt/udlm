#!/usr/bin/env bash
# Pre-post signoff — run before opening any PR or publishing content.
# Runs every automated gate, then prints the human judgment checklist.
# Exit 0 only if all HARD gates pass. Procedure: docs/guides/signoff.md.
#
# Usage: scripts/signoff.sh [base-ref] [--only REGEX]
#   --only REGEX   run only the gates whose name or command matches (case-insensitive). A subset is
#                  a quick check while you work; it is not signoff. Run the full set before you post.
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 2
base="origin/main"; only=""
while [ $# -gt 0 ]; do
  case "$1" in
    --only) only="${2:-}"; shift 2 ;;
    --only=*) only="${1#--only=}"; shift ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) base="$1"; shift ;;
  esac
done
fail=0; warn=0
run() { # run "name" hard|soft cmd...
  local name="$1" kind="$2"; shift 2
  if out=$("$@" 2>&1); then printf '  \033[32m✓\033[0m %s\n' "$name"
  elif [ "$kind" = soft ]; then printf '  \033[33m!\033[0m %s (report-only)\n' "$name"; warn=$((warn+1))
  else printf '  \033[31m✗ %s\033[0m\n' "$name"; echo "$out" | tail -6 | sed 's/^/      /'; fail=$((fail+1)); fi
}
# Untracked files are invisible to nine gates. check_terminology, check_links,
# check_duplicate_yaml_keys, check_model_vocabulary, check_precedence_ladders,
# check_tier_state_conflation, check_estate_tokens, check_session_narration and
# check_spec_change_narration all enumerate work with `git ls-files`, so a file that has never been
# committed is not scanned. Signoff runs BEFORE the commit, so a new file passes here and fails in
# CI — which happened twice before this warning existed, both times on a gate's own docstring.
#
# `git add -N` registers intent to add: the path becomes visible to ls-files while its content stays
# unstaged, so the gates below see new files without this script staging anything.
_untracked=$(git ls-files -o --exclude-standard | wc -l | tr -d ' ')
if [ "${_untracked}" -gt 0 ]; then
  echo "note: ${_untracked} untracked file(s) — registering intent-to-add so the ls-files gates can see them"
  git add -N . >/dev/null 2>&1 || true
fi

echo "== Automated gates =="
# The gate list is DERIVED from .github/workflows/validate.yml, never restated here. A restated
# list drifts: 20 of CI's steps were missing from this script, and twice in one week a PR passed
# signoff and failed CI. Adding a step to CI is now the only edit needed — see scripts/ci-steps.py.
steps=$(python3 scripts/ci-steps.py) || { echo "  could not read the CI step list"; exit 2; }
# Fail closed on a short list. An empty or truncated read would run nothing and report PASS, which
# is the failure this script exists to prevent — a green signoff that checked nothing.
n_steps=$(printf '%s\n' "$steps" | grep -c .)
if [ "$n_steps" -lt 20 ]; then
  printf '\033[31m  refusing to run: derived only %s step(s) from validate.yml.\033[0m\n' "$n_steps"
  echo "  A short list means the workflow moved or the parser broke. Passing here would be vacuous."
  exit 2
fi
if [ -n "$only" ]; then
  all_steps="$steps"
  steps=$(printf '%s\n' "$all_steps" | grep -Ei -- "$only")
  n_only=$(printf '%s\n' "$steps" | grep -c .)
  echo "  --only '$only': running $n_only of $n_steps gates (a subset is not signoff)"
  [ "$n_only" -eq 0 ] && { echo "  no gate matches; names come from: python3 scripts/ci-steps.py"; exit 2; }
fi
while IFS=$'\t' read -r name kind cmd; do
  [ -z "$cmd" ] && continue
  cmd=${cmd//origin\/main/$base}          # honour a non-default base ref
  run "$name" "$kind" bash -c "$cmd"
done <<< "$steps"

if [ -n "$only" ]; then
  echo ""
  if [ "$fail" -gt 0 ]; then printf '\033[31m%d of the selected gate(s) failed.\033[0m\n' "$fail"; exit 1; fi
  printf '\033[32mSelected gates PASS.\033[0m Run the full set (no --only) before you post.\n'; exit 0
fi
echo ""
echo "== Judgment checklist (self-check — not automatable) =="
cat <<'EOF'
  [ ] Scope — peer test (ADR-008): computed/negotiated/executed -> DCM; portable data -> UDLM
  [ ] Reduce to existing (T7): no net-new mechanism unless nothing composes to cover it
  [ ] Adopt by reference (T5): don't re-express a credible external standard
  [ ] Adopt tools by reference (T8): wrap a mature tool as a Provider, don't reimplement
  [ ] Data point earns its keep: has a real consumer OR is a derived predicate (no duplicate data)
  [ ] Written for engineers: no internal/session refs, no PII/colleague names, references carry their gist
  [ ] Naming: canonical terms only (docs/spec/principles/naming-charter.md); no unratified renames
  [ ] Sizing: <=2-3k lines, one subject; split if larger
  [ ] Document the why: rationale in the repo (design note / tenet / ADR), not just the diff
  [ ] Git hygiene: rebased on freshly-fetched origin/main
  [ ] Cleanliness Q1-Q7 semantic residues (single-source prose, vocab drift in prose,
      boundary/ADR-008, provider-neutrality, doc scoping) — the nine-question brief:
      croadfeldt/dav docs/repo-cleanliness-review.md
EOF
echo ""
if [ "$fail" -gt 0 ]; then printf '\033[31mSIGNOFF FAILED — %d hard gate(s) failed.\033[0m\n' "$fail"; exit 1; fi
printf '\033[32mAutomated gates PASS'; [ "$warn" -gt 0 ] && printf ' (%d report-only)' "$warn"; printf '.\033[0m Complete the judgment checklist, then post.\n'
