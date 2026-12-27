# Town of Provincetown CI/CD standard

Updated December 27, 2026. The [production copy](https://github.com/Town-of-Provincetown/.github/blob/production/CI-CD-standard.md) is the Town's release procedure. Keep repository-specific commands in each project's runbook.

## Before making a change

1. Read this procedure and the repository's root `AGENTS.md`, README and release runbook. Identify every affected component, its approved level and the path to release. Record the procedure revision and intended route in the work record.
2. Fetch the current branches. Check for unpromoted work, pending releases, failed checks and production holds. Use an isolated checkout. Resolve conflicting or missing instructions with the maintainer before releasing.
3. Recheck the current procedure, candidate and target revisions before a push or merge. Report the actual revisions, checks and deployment results at handoff. A skipped job provides no release evidence.

Each repository keeps `development` for integrated work, `staging` for the next candidate and `production` for the version people use. Each branch corresponds to its own environment. The default release route is **development → staging → production**. Alpha projects may use the direct pull request route below. Keep credentials separate by environment. Follow the procedure even when GitHub allows a direct push.

## New repositories

When you create or discover a Town repository, mention it to the maintainer. At the start of each Town task, compare the active repositories you can see with the [release inventory](https://github.com/Town-of-Provincetown/.github/blob/production/release/repositories.json). The shared `.github` repository is tracked separately.

```sh
org=Town-of-Provincetown
enrolled=$(gh api -H 'Accept: application/vnd.github.raw+json' \
  "repos/$org/.github/contents/release/repositories.json?ref=production") &&
  gh api --paginate "orgs/$org/repos?type=all&per_page=100" |
  jq -r --argjson enrolled "$enrolled" '.[] | select(.archived == false and .name != ".github")
    | select(.name as $name | $enrolled | has($name) | not) | [.visibility, .html_url] | @tsv'
```

For each unlisted public project, give its name and GitHub link in your update, mention that CI/CD setup is pending and check [Bigboard](https://town-of-provincetown.github.io/tools/bigboard/) after its next refresh. Report a missing entry if it still does not appear. Bigboard discovers public repositories even before their release branches exist. A listing alone does not confirm release protection.

Keep private repository details in authorized private conversations. Leave onboarding manual. Discovery alone does not authorize adding files, changing settings, creating branches or installing apps. Continue unrelated work.

## Release levels

New repositories begin at Level 1. Classify an existing repository explicitly before adoption. Record the level and rationale in its README. Use the highest applicable level for changes shared across components.

| Level | When it applies | Development | Staging | Production |
| --- | --- | --- | --- | --- |
| 1 · Alpha | Experimental work with negligible impact if unavailable | Test the proposed change | Optional on the direct route, otherwise deploy and verify | Merge a checked production PR and deploy once, or promote automatically after staging |
| 2 · Beta | Public users could be inconvenienced, but Town operations can continue | Build and run fast checks | Promotion PR, unit tests, deployment and live smoke test of the main task | Agents may merge the checked promotion PR. Deploy automatically on merge |
| 3 · GA | People depend on it for consequential work, records or operations | Build and run fast checks | Promotion PR, full applicable suite, deployment and critical journeys end to end | Require human approval of the verified candidate before deployment, subject to the Catalog exception below |

Move to Beta when public use starts and GA before people rely on the service, including staff-only systems. A human must approve every level change. Agents may propose a change and give reasons. The current level governs until approval takes effect. A classification decision is separate from approval of a particular release and never delays eligible recovery.

### Approved scope

| Repository or tool | Level | Release scope and reason |
| --- | --- | --- |
| PierKeeper | Alpha | Pre-release harbor management application. People promote it, as described below |
| Lex | Alpha | Experimental reader and editorial server |
| Design System | Alpha | Experimental design reference with synthetic examples |
| MacMillan | Alpha | Experimental digital twin and telemetry relay |
| Data Catalog | GA | Operational datasets used by consequential applications |
| Tools · Bid Manager | Alpha | Experimental bid workflow in `bid-manager/` |
| Tools · Lex Lean | Alpha | Experimental reader in `lex-lean/` |
| Tools · Bigboard | Alpha | Read-only dashboard in `bigboard/`. Work remains available in GitHub |
| Woodblock | Alpha | Read-only pilot directory and initiative homepage. Linked tools operate independently |
| Tools · Public Code | Alpha | Static pilot directory and redirect in `public-code/`. The linked services remain independently available |
| Tools · Harbormaster Forecast | Alpha | Forecast pilot in `harbormaster-forecast/` and its `wind-and-tide/` redirect |
| Tools · Weather Station | Alpha | Read-only display of the harbor weather station in `weather-station/`. The Data Catalog keeps the readings |
| Tools · Agents | Alpha | Read-only page in `agents/` on connecting an AI assistant to the Data Catalog. The server runs independently |
| Tools · Water Level | GA | Operational readings in `water-level/` |
| .github | Alpha | Shared procedure and automated documentation checks |

## Promotion

**Direct Alpha.** A project classified entirely as Level 1 may merge a tested pull request directly into `production` once its repository has an audited direct route and production publisher. Start the change from production. Require the project’s GitHub Actions check on the up-to-date proposal and resolve review conversations. No extra approving review is required for a routine release. Keep force pushes, deletion and unreviewed direct writes blocked. Publish once on the production merge and check both the live revision and the application. Retain the previous verified artifact for recovery. A merge alone is insufficient evidence of deployment.

This route applies to WoodBlock, Design System, Lex, MacMillan and the shared procedure. PierKeeper has its own route below. For migration, verify the production PR checks before replacing a controller-only production rule. Leave staging locked. Development and staging can support testing independently. Use the existing route until the replacement publisher and checks are installed. For Railway verify the exact deployment and live health. Keep demo administrator access confined to development. Stop on a release hold and recover through a checked PR when a branch change is needed.

**Mixed Tools repository.** A production PR from current production may take the direct route only when every change is inside `bid-manager/`, `bigboard/`, `lex-lean/`, `public-code/`, `harbormaster-forecast/`, `wind-and-tide/`, `weather-station/` or `agents/`. Check both sides of renames. Exclude shared files, special file modes, protected tools and release infrastructure. Require the existing Tools production check, build the Alpha applications and preserve each environment’s protected content. Continue using scoped promotion and maintenance for all other changes.

**Alpha during migration.** Push completed changes to `development` only. Automation verifies each environment before advancing. No promotion PR or manual deployment is needed. On failure, follow Verification and recovery. Stop on a stale candidate or divergent target. Run advisory tests separately. Build once and reuse the artifact. Where environment settings must be compiled in, rebuild the same verified commit in each environment. Keep demo administrator access confined to development.

**Beta and GA.** Keep direct pushes out of staging and production. Require passing checks on scoped promotion PRs. Agents can open and merge staging PRs once pre-deployment checks pass. Fast checks include lint, applicable type checks and focused regressions. Run live staging tests after deployment and block production on failure. Promote the tested artifact or rebuild the same source with locked dependencies. Code changes invalidate prior verification.

**GA.** Include integration and migration checks where applicable. For persisted data, verify a recovery plan first. Give the approver the candidate revision, staging results and recovery steps. Approval covers only that candidate.

**PierKeeper exception.** Pushes to `development` deploy at once for rapid prototyping. Staging and production are human-managed, so the direct Alpha route does not apply. A person opens and merges a PR from `development` into `staging`, then a PR from `staging` into `production`. Agents stop at `development` and never open, approve or merge these PRs. Each PR requires the full CI suite and a healthy deployment of the same change on the preceding site. Use merge commits. Production recovery is also a human decision. Follow the [PierKeeper release procedure](https://github.com/Town-of-Provincetown/pierkeeper/blob/development/docs/process/git-and-release.md).

**Data Catalog exception.** The owner waived the routine GA production reviewer requirement for this repository. Follow the [Catalog contribution and review procedure](https://github.com/Town-of-Provincetown/data-catalog/blob/production/AGENTS.md) for scoped PRs based on production. Pass all five Catalog checks before merging. Verify Pages separately. Decisions on authority, rights, access and release policy still require a human. A merge does not authorize a dataset release or tag.

**Tools.** Classify each tool separately. Promote only the approved paths. Preserve the portal and all other tools at their approved versions. Use the [Tools release commands](https://github.com/Town-of-Provincetown/tools/blob/production/README.md) for separate Beta and GA staging and production PRs. An operator opens the PRs. Actions may neither open nor approve them. Water Level requires human review in `water-level-production` for the tested staging revision and PR. A changed source, target or head requires fresh checks and review. Cancel stale runs.

Use the Tools maintenance PR procedure only for release infrastructure and release instructions. Start from current production, keep application files out, pass the scope, recovery and review checks, and wait for pending releases to finish. Never use maintenance to publish a tool.

## Release notes

Every production PR for a tool listed in WoodBlock carries its own public note. This includes promotion PRs and every release level. Put each line at the start of a line in the PR body, using the tool ID in [tools.json](https://github.com/Town-of-Provincetown/woodblock/blob/production/tools.json).

```text
Release note (water-level): Compare observed water levels with the forecast made a day earlier.
No public impact: Only test coverage changed.
```

Write one plain sentence of 12 to 200 characters about what people can now do. WoodBlock publishes it under Recent updates within about an hour of a verified release, without another review. Review the sentence with the PR. If a merged PR has no line, add one to its description. In WoodBlock itself, append to `updates.json` instead.

## Verification and recovery

Verify the live revision and response after deployment. For Beta and GA, smoke-test a key production task. Record each environment’s result and revision. Allow bounded retries for delayed jobs and inconsistent cache responses. A timeout alone does not prove the software failed.

If production is interrupted, pause competing releases, notify the maintainer and check what is live. **Forward recovery is allowed in every Town repository at every level, including GA.** Resolve the existing release under its hold, without a new approval for an unchanged, already authorized release.

- **Intended release is healthy.** Confirm the exact candidate, artifact, deployment and target, including any data versions. Repeat the required live checks. If staging evidence, required approvals and branch protections still apply and nothing newer has intervened, finish any missing release records through the normal protected route. Do not rebuild, redeploy or roll back healthy software.
- **Previous release is healthy.** Verify it in place. Record the unsuccessful promotion.
- **Current release is unhealthy.** Except for PierKeeper, restore the last verified release automatically only if it remains compatible with the current schema, data, files, telemetry and dataset pointers, and the failed deployment is still current immediately before replacement. Use the verified archive for a static site. Never automatically reverse migrations or restore databases. Repeat production checks after restoration.

If evidence is missing or conflicting, a newer deployment exists, or recovery fails, keep the hold and escalate. Never overwrite newer work. Preserve the failed run, record the resolution and reconcile any recovery commits. Clear only the matching hold once live production and the release records agree. For GA, rehearse recovery before launch, including incompatible database changes.

See the recovery procedures for [Tools](https://github.com/Town-of-Provincetown/tools/blob/production/ROLLBACK.md), [MacMillan](https://github.com/Town-of-Provincetown/macmillan/blob/production/ROLLBACK.md), [PierKeeper](https://github.com/Town-of-Provincetown/pierkeeper/blob/production/docs/process/rollback.md) and [Design System](https://github.com/Town-of-Provincetown/design-system/blob/production/scripts/pages.sh).
