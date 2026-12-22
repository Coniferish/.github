"""Manage only named Town rulesets. Audit is read-only unless explicitly applied."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ORG = "Town-of-Provincetown"
BRANCHES = ("development", "staging", "production")
ACTIONS = 15368
CONTROL = "Town release controller"
CATALOG = "data-catalog"
# People promote these through pull requests. The release app has no exception.
HUMAN = ("pierkeeper",)
CONFIG = json.loads((ROOT / "repositories.json").read_text())


def api(repo, path, body=None, method="GET"):
    cmd = ["gh", "api", "-X", method, f"repos/{ORG}/{repo}/{path}"]
    if body is not None:
        cmd += ["--input", "-"]
    return json.loads(subprocess.check_output(cmd, input=json.dumps(body).encode() if body else None))


def ruleset(name, branches, rules, bypass=None):
    return dict(name=name, target="branch", enforcement="active", bypass_actors=bypass or [],
                conditions={"ref_name": {"include": ["refs/heads/" + b for b in branches], "exclude": []}},
                rules=rules)


def integrity():
    return [{"type": "deletion"}, {"type": "non_fast_forward"}]


def controller_rule():
    return ruleset(CONTROL, ["town-promotion"], integrity() + [{"type": "update"}])


def controller_files(repo):
    workflow = "alpha-build.yml" if repo == "macmillan" else "alpha.yml"
    template = (ROOT / "controller.yml.in").read_text()
    code = (ROOT / "controller.py").read_text()
    # Woodblock follows the Design System static Pages protocol. Specialize
    # the locked copy without modifying any existing project's controller.
    if repo == "woodblock":
        if code.count('"design-system"') != 2:
            raise SystemExit("Review the static Pages controller")
        code = code.replace('"design-system"', '"woodblock"')
    # Only Tools needs a controller upgrade for the new Alpha directory.
    # Keep the other locked controllers byte-identical until their next upgrade.
    if repo == "tools":
        original = '("bid-manager", "lex-lean", "bigboard")'
        if code.count(original) != 1:
            raise SystemExit("Review the Tools promotion paths")
        code = code.replace(original, '("bid-manager", "lex-lean", "bigboard", "public-code")')
    return {
        ".github/workflows/" + workflow: template.replace("APP_ID_HERE", str(CONFIG[repo]["app_id"])),
        "controller.py": code,
    }


def blob_id(code):
    data = code.encode()
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def check_controller(repo, public):
    ref = api(repo, "git/ref/heads/town-promotion")["object"]["sha"]
    if ref != CONFIG[repo].get("controller"):
        print(f"::error::{repo} controller revision differs")
        return False
    tree = api(repo, "git/trees/" + ref + "?recursive=1")
    actual = {e["path"]: (e["mode"], e["sha"]) for e in tree["tree"] if e["type"] != "tree"}
    expected = {k: ("100644", blob_id(v)) for k, v in controller_files(repo).items()}
    if tree["truncated"] or actual != expected:
        print(f"::error::{repo} controller files differ from the Town source")
        return False
    path = "environments/town-promotion"
    policy = api(repo, path)["deployment_branch_policy"]
    branches = api(repo, path + "/deployment-branch-policies")
    allowed = [(p["type"], p["name"]) for p in branches["branch_policies"]]
    if (policy != {"protected_branches": False, "custom_branch_policies": True}
            or branches["total_count"] != 1 or allowed != [("branch", "town-promotion")]):
        print(f"::error::{repo} release environment must allow only the controller branch")
        return False
    if not public:
        names = api(repo, path + "/secrets")["secrets"]
        if [s["name"] for s in names] != ["TOWN_PROMOTION_KEY"]:
            print(f"::error::{repo} inspect the controller environment secrets")
            return False
    print(f"OK {repo} release controller source and branch restriction")
    return True


def pull_request(methods=("merge", "squash", "rebase")):
    return {"type": "pull_request", "parameters": {
        "dismiss_stale_reviews_on_push": False, "require_code_owner_review": False,
        "required_approving_review_count": 0, "require_last_push_approval": False,
        "dismissal_restriction": {"enabled": False, "allowed_actors": []},
        "require_extra_approval_for_unattributed_changes": False,
        "required_review_thread_resolution": True, "allowed_merge_methods": list(methods)}}


def checks(names):
    return {"type": "required_status_checks", "parameters": {
        "strict_required_status_checks_policy": False, "do_not_enforce_on_create": False,
        "required_status_checks": [{"context": name, "integration_id": ACTIONS} for name in names]}}


def direct_rules():
    required = checks(["Alpha production checks"])
    required["parameters"]["strict_required_status_checks_policy"] = True
    return [pull_request(), required]


def procedure_ok(public=False):
    # The procedure is itself served from production. Audit its independently
    # managed gate alongside the seven application repositories.
    actual = api(".github", "rulesets/30175146")
    expected = ruleset("Town procedure production", ["production"], integrity() + direct_rules())
    stamp = datetime.fromisoformat(actual["updated_at"].replace("Z", "+00:00"))
    if matches(actual, expected, public) and stamp.astimezone(timezone.utc).isoformat() == "2026-12-22T01:44:36.769000+00:00":
        print("OK .github Town procedure production")
        return True
    print("::error::Check Town procedure production protection and bypass actors")
    return False


def policy(repo):
    config = CONFIG[repo]
    rules = [ruleset("Town branch integrity", BRANCHES, integrity())]
    if repo == CATALOG:
        required = ["catalog-" + n for n in ("schema", "integrity", "geospatial", "publication", "build")]
        rules.append(ruleset("Town Catalog review", BRANCHES[1:], [pull_request(), checks(required)]))
    else:
        rules.append(controller_rule())
        # No exception for the app on integrity or required verification.
        bypass = [dict(actor_id=config["app_id"], actor_type="Integration", bypass_mode="always")]
        route = pull_request() if repo == "tools" else {"type": "update"}
        if repo in HUMAN:
            # Merge commits keep each source branch an ancestor of the next one.
            bypass, route = [], pull_request(["merge"])
        direct = config.get("direct_alpha", False)
        if direct and repo not in ("woodblock", "design-system", "lex", "macmillan"):
            raise ValueError("Review the release level and publisher before migration")
        rules.append(ruleset("Town release route", ["staging"] if direct else BRANCHES[1:], [route], bypass))
        for stage in BRANCHES[1:]:
            name = ("Tools" if repo == "tools" else "Town") + " verified " + stage
            if direct and stage == "production":
                rules.append(ruleset("Town verify production", [stage], direct_rules()))
            else:
                names = ["Release checks", stage + " promotion"] if repo in HUMAN else [name]
                rules.append(ruleset("Town verify " + stage, [stage], [checks(names)]))

    return rules


def normalized(value):
    if isinstance(value, list):
        return sorted([normalized(v) for v in value], key=lambda v: json.dumps(v, sort_keys=True))
    if isinstance(value, dict):
        return {k: normalized(v) for k, v in value.items() if v not in (None, [], {})}
    return value


def matches(actual, expected, public=False):
    # GitHub hides bypass identities from read-only clients.
    fields = [k for k in expected if not (public and k == "bypass_actors" and k not in actual)]
    return normalized({k: actual.get(k) for k in fields}) == normalized({k: expected[k] for k in fields})


def existing(repo):
    items = api(repo, "rulesets?includes_parents=false&per_page=100")
    if len(items) >= 100 or len({item["name"] for item in items}) != len(items):
        raise SystemExit("Inspect ambiguous rulesets before applying")
    return {item["name"]: item["id"] for item in items}


def sync(repo, apply=False, public=False):
    current = existing(repo)
    ok = True
    versions = {}
    if repo != CATALOG and not check_controller(repo, public):
        return False
    definitions = policy(repo)
    if CONFIG[repo].get("direct_alpha"):
        # Install the PR gate before narrowing the controller-only rule.
        definitions.insert(0, definitions.pop())
    for expected in definitions:
        name = expected["name"]
        identity = current.get(name)
        path = f"rulesets/{identity}" if identity else "rulesets"
        actual = api(repo, path) if identity else {}
        if not matches(actual, expected, public) and apply:
            api(repo, path, expected, "PUT" if identity else "POST")
            actual = api(repo, "rulesets/" + str(existing(repo)[name]))
        if matches(actual, expected, public):
            updated = datetime.fromisoformat(actual["updated_at"].replace("Z", "+00:00"))
            versions[name] = [actual["id"], updated.astimezone(timezone.utc).isoformat()]
            print(f"OK {repo} {name}")
        else:
            if apply: raise SystemExit("Stop on an unconfirmed ruleset update")
            ok = False
            print(f"::error::{repo} {name} missing or changed")
            print({k: actual.get(k) for k in expected})
    # A reader cannot see the exemptions. Pin each ruleset ID and update time
    # after an administrator verifies the complete rules, including exemptions.
    if apply and ok:
        CONFIG[repo]["rulesets"] = versions
        (ROOT/"repositories.json").write_text(json.dumps(CONFIG, indent=2, sort_keys=True) + "\n")
    elif versions != CONFIG[repo].get("rulesets"):
        print(f"::error::{repo} ruleset identity or edit time changed. Recheck with an administrator.")
        return False
    return ok


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", choices=CONFIG.keys())
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--apply", action="store_true")
    group.add_argument("--public", action="store_true")
    args = parser.parse_args()
    if args.apply and not args.repo:
        parser.error("Apply one named repository at a time")
    results = [sync(r, args.apply, args.public) for r in ([args.repo] if args.repo else CONFIG)]
    if not args.repo:
        results.append(procedure_ok(args.public))
    sys.exit(0 if results and all(results) else 1)
