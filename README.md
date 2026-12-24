# Town of Provincetown release procedure

Read the [CI/CD standard](CI-CD-standard.md) before working in a Town repository. Use its current `production` revision. Keep a link in each repository's root `AGENTS.md` and have other agent entry points refer to that file.

To read the exact revision from a terminal, run the following with GitHub CLI.

```sh
repo=Town-of-Provincetown/.github
revision=$(gh api "repos/$repo/commits/production" --jq .sha) &&
  echo "$revision" &&
  gh api -H 'Accept: application/vnd.github.raw+json' "repos/$repo/contents/CI-CD-standard.md?ref=$revision"
```

This documentation repository starts at Alpha. It serves the procedure directly from GitHub. Open a PR against current `production`. Require Alpha production checks, then verify the merged revision on GitHub. Obtain human approval for policy or level changes first.

The [release branch rules](release/README.md) protect the seven project repositories. Development accepts normal pushes, except in PierKeeper, which follows its own [release procedure](https://github.com/Town-of-Provincetown/pierkeeper/blob/development/docs/process/git-and-release.md). Each project restricts writes to staging and production, and checks each promoted revision. The rules preserve the separate Alpha, Beta and GA paths in the standard.

The [daily audit](https://github.com/Town-of-Provincetown/.github/actions/workflows/audit.yml) checks root instructions on all three branches, compares each project’s rules with the shared definitions, and verifies the controller code and permitted branch. It also runs on demand. It can flag missing references and configuration changes. It cannot tell whether a person or agent read the procedure.
