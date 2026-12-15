#!/usr/bin/env bash
# Exercise server-side enforcement with a fast-forward commit containing no
# file changes. Never force, reset a tip, or test an unprotected branch.
set -euo pipefail
repo=${1:?repository name}
case "$repo" in design-system|pierkeeper|lex|macmillan|tools|data-catalog) ;; *) exit 2 ;; esac
test "$(git remote get-url origin)" = "https://github.com/Town-of-Provincetown/$repo.git"
for branch in staging production; do
  rules=$(gh api "repos/Town-of-Provincetown/$repo/rules/branches/$branch")
  jq -e 'any(.[]; .type=="pull_request" or .type=="update") and
         any(.[]; .type=="required_status_checks") and any(.[]; .type=="non_fast_forward")' <<< "$rules" >/dev/null
  git fetch -q --no-tags origin "$branch"
  base=$(git rev-parse "origin/$branch")
  probe=$(git commit-tree "$base^{tree}" -p "$base" -m "Verify direct updates are restricted on $branch")
  # Respect PierKeeper's local production build hook even for an empty commit.
  if [[ $repo == pierkeeper && $branch == production ]]; then
    bash scripts/build-alpha.sh "$probe"
  fi
  if result=$(git push origin "$probe:refs/heads/$branch" 2>&1); then
    echo "Unexpectedly accepted $probe on $branch. Stop and investigate." >&2
    exit 1
  fi
  echo "$result"
  grep -q 'GH013' <<< "$result"
  grep -Eiq 'cannot update|through a pull request|must be made through|restricted.*update' <<< "$result"
  test "$(git ls-remote origin "refs/heads/$branch" | cut -f1)" = "$base"
  echo "$repo $branch refused $probe and retained $base"
done
