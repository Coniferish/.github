"""Initialize a new, empty controller environment once, before app enrollment."""
import sys
from policy import ORG, CONTROL, api, controller_rule, existing, matches


def prepare(repo):
    if repo not in ("design-system", "macmillan", "pierkeeper", "lex", "tools", "woodblock"):
        raise SystemExit("Only Alpha publishers need this environment")
    name = "town-promotion"
    environments = api(repo, "environments?per_page=100")["environments"]
    if any(e["name"] == name for e in environments) or CONTROL in existing(repo):
        raise SystemExit("Inspect the existing release controller")
    base = api(repo, "git/ref/heads/production")["object"]["sha"]
    lock = api(repo, "rulesets", controller_rule(), "POST")
    if not matches(api(repo, "rulesets/" + str(lock["id"])), controller_rule()):
        raise SystemExit("Controller rule mismatch")
    api(repo, "git/refs", {"ref": "refs/heads/" + name, "sha": base}, "POST")
    if api(repo, "git/ref/heads/" + name)["object"]["sha"] != base:
        raise SystemExit("Unexpected controller seed")
    path = "environments/" + name
    settings = {"deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True}}
    api(repo, path, settings, "PUT")
    api(repo, path + "/deployment-branch-policies", {"name": name, "type": "branch"}, "POST")
    policies = api(repo, path + "/deployment-branch-policies")["branch_policies"]
    if [(p["type"], p["name"]) for p in policies] != [("branch", name)]:
        raise SystemExit("Inspect branch policy before adding a key")
    print(f"Prepared {ORG}/{repo} with a locked controller and no secrets")


if __name__ == "__main__":
    prepare(sys.argv[1])
