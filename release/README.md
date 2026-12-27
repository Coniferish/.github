# Town release branch protections

Read the [release standard](../CI-CD-standard.md) first. GitHub Free enforces repository rulesets. This directory is the source of those rules. The scheduled [agent and branch audit](https://github.com/Town-of-Provincetown/.github/actions/workflows/audit.yml) reports drift. It cannot change repository settings.

| Scope | GitHub enforcement |
| --- | --- |
| All seven projects | Block deletion and force pushes on development, staging and production. These rules leave ordinary development pushes open. PierKeeper sets its own rule for development in its release procedure. |
| WoodBlock, Design System, Lex and MacMillan | Require an up-to-date production PR with Alpha production checks and resolved conversations. The controller still protects staging. |
| Shared procedure | Require the same production PR checks. The audit checks its rule separately. |
| PierKeeper | Require a PR merged with a merge commit, the full CI suite and a promotion check for staging and production. People open and merge these PRs. No app exception. |
| Tools | Require a PR and the corresponding branch check. The app can bypass the PR for scoped Alpha promotions only. It cannot bypass checks. |
| Data Catalog | Require a PR, resolved discussions and the five Catalog checks for staging and production. Routine changes require zero approving reviews. |

The [repository list](repositories.json) covers the seven project repositories. This procedure repository publishes separately. Adding a new repository requires an explicit review of its release level and workflow, then a policy change.

## Direct Alpha

When `direct_alpha` is enabled in the inventory, production requires a pull request, resolved discussions and an up-to-date **Alpha production checks** result from GitHub Actions. There are no bypass actors on that rule. Branch integrity and the staging controller stay in place. The production publisher runs only on the merged revision. Confirm that publisher and its deployment environment before enabling the route. Apply one repository at a time and publish the resulting inventory. The separate Tools and Data Catalog protections do not change.

For Tools, create an `alpha/<topic>` branch from production for changes entirely within the four eligible directories. Wait for **Tools verified production** on that commit. After merge verify **Direct Alpha** and the retained protected versions. Shared release infrastructure uses maintenance review.

## Legacy controller route during migration

1. The project’s normal development push runs its build, deployment and health checks.
2. At the point where it would advance staging or production, the job calls the copy of [request.sh](request.sh) in the project. It passes the run ID, candidate, exact target commit and current branch tip to GitHub Actions.
3. On the locked `town-promotion` branch, the controller checks the active release job, target, ancestry and environment evidence. It never checks out the proposed source. Each controller uses a private Town app installation limited to its repository and a short-lived token. The key stays in the `town-promotion` GitHub environment, restricted to that exact branch.
4. The controller requires a separate check for each target revision. The app can perform a fast-forward through the release route rule. It has no bypass for required checks, force pushes or deletion. The caller checks the remote tip before continuing.

The controller uses the repository’s existing dispatchable workflow filename on its isolated branch. Its run name identifies the parent release. The check’s `external_id` records the parent run ID and previous target commit, separated by `:`. GitHub may replace the check’s details link. The deployment workflow stays on the usual branches. Never copy the controller workflow into development.

Tools keeps its maintenance and scoped Beta and GA pull requests. Check each tool’s classification. The direct Alpha route includes Agents, Weather Station, and Harbormaster Forecast with its Wind and Tide redirect. Water Level retains GA review. Data Catalog uses pull requests and five required checks with no app exception. No new Code Owner or human review requirement applies to routine Catalog changes.

## Maintenance and verification

Run from the root of this repository with a signed-in GitHub CLI. The default command checks every configured repository without changing anything.

```sh
python3 -B -m unittest discover -s release
bash release/request_test.sh
python3 -B release/policy.py
```

Inspect failures before applying the definitions. An administrator may reconcile a single repository with `python3 -B release/policy.py --repo design-system --apply`. Review the recorded identities and edit times in `repositories.json` and publish that update through development. GitHub hides bypass lists from read-only jobs. The scheduled check compares visible rules, rule IDs and edit times, controller revision and file contents, and the environment branch restriction. The administrator check also reads bypass identities and the list of environment secret names.

To test direct writes, run `bash /path/to/.github/release/test-direct.sh design-system` inside the matching repository. It checks protections first, then attempts to fast-forward staging and production with same-tree commits. It requires a GitHub rule rejection and unchanged remote tips. Stop if a write unexpectedly succeeds. Never force a branch back.

For a controller upgrade, review the template and Python code, fetch current branches and use `python3 -B release/install.py design-system /path/to/design-system`. The installer temporarily permits a repository administrator to fast-forward only the controller, then restores and checks the lock. Verify the new controller and reconcile the policy. Keep the app key confined to its branch-restricted environment. Do not give the app administration or workflow editing capability.

When changing `request.sh`, ship the helper and its test through each publisher’s normal release process. Tools uses the maintenance PR route for publisher changes. For an initial setup, `prepare.py` creates the locked branch and limits its environment to that branch. Install a private Town app on that repository alone with contents write and metadata read, record its app ID, and store the key only as `TOWN_PROMOTION_KEY` in that environment. Deploy the controller and run a read-only `probe` against the current production commit before enforcing the release route.

## When a check stops a release

Inspect the parent job and linked controller together. If the controller was queued when the parent stopped, the request is stale and must fail. Compare the branch tips, live publication and hold before retrying. A delayed status read never permits a second dispatch or a second branch write.

For a Pages rollout, verify the site revision and the publication marker together. Different servers may show different revisions briefly. If a Pages artifact is missing or duplicated, start a fresh build from the checked development revision after confirming the production state. Rerunning the failed upload within the same run can leave multiple artifacts with the same name.

## Recovery

Follow [Verification and recovery](../CI-CD-standard.md#verification-and-recovery) under the matching hold. A fresh authorized run may finish recording the verified live candidate using the existing branch checks. Never revive an expired controller request. Pages can restore the prior verified archive before the production branch changes if the current release is unhealthy. For MacMillan, an eligible recovery commit must descend directly from the failed release. The controller checks its tree against the prior source recorded during promotion. People recover PierKeeper with its own [procedure](https://github.com/Town-of-Provincetown/pierkeeper/blob/production/docs/process/rollback.md). Its locked controller branch remains but cannot advance a release. Never overwrite newer work. After recovery, review the incident, verify the live revision and remove only the matching hold using a lease. Reconcile recovered commits before the next push.
