#!/usr/bin/env bash
# Read only the public instructions. Never execute content from another repo.
set -euo pipefail
org=Town-of-Provincetown
link="https://github.com/$org/.github/blob/production/CI-CD-standard.md"
read_file() {
  gh api -H 'Accept: application/vnd.github.raw+json' "repos/$org/$1/contents/$2?ref=$3"
}
standard=$(read_file .github CI-CD-standard.md production)
grep -Fxq '# Town of Provincetown CI/CD standard' <<< "$standard"
# Keep the original rollout in scope even if the workflow token limits discovery.
repos=$(gh api --paginate "orgs/$org/repos?type=public&per_page=100" --jq '.[] | select(.archived == false) | .name')
repos=$(printf '%s\n' .github data-catalog design-system lex macmillan pierkeeper tools woodblock "$repos" | sort -u)
failed=0
for repo in $repos; do
  for branch in development staging production; do
    if guide=$(read_file "$repo" AGENTS.md "$branch") &&
       grep -Fi 'read the [Town CI/CD standard]' <<< "$guide" | grep -F "$link" | grep -Fq 'standard revision'; then
      echo "OK $repo/$branch"
    else
      echo "::error::$repo/$branch needs a root AGENTS.md with the current CI/CD reading and revision instruction"
      failed=1
    fi
  done
done
exit "$failed"
