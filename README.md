# Town of Provincetown release procedure

Read the [CI/CD standard](CI-CD-standard.md) before working in a Town repository. Use its current `production` revision. Keep a link in each repository's root `AGENTS.md` and have other agent entry points refer to that file.

To read the exact revision from a terminal, run the following with GitHub CLI.

```sh
repo=Town-of-Provincetown/.github
revision=$(gh api "repos/$repo/commits/production" --jq .sha) &&
  echo "$revision" &&
  gh api -H 'Accept: application/vnd.github.raw+json' "repos/$repo/contents/CI-CD-standard.md?ref=$revision"
```

This documentation repository starts at Alpha. It serves the procedure directly from GitHub. Push updates to `development`. Automation checks the files and advances the same commit through `staging` and `production`. Obtain human approval for policy or level changes first.

The [agent instruction audit](../../actions/workflows/audit.yml) reads the root instructions on all three branches of each public Town repository daily and on demand. It flags missing references. It cannot tell whether a person or agent read the procedure.
