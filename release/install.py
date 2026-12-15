"""Install the reviewed controller in a dedicated branch, using administrator access."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from policy import api, CONFIG, CONTROL, controller_files, controller_rule, existing, matches, ROOT, ORG


def install(repo, work):
    if "app_id" not in CONFIG[repo]:
        raise SystemExit("No release app configured for this repository")
    def git(*args, data=None, env=None):
        return subprocess.check_output(["git", "-C", work, *args], input=data, env=env).decode().strip()
    if git("remote", "get-url", "origin").removesuffix(".git") not in (
        "https://github.com/" + ORG + "/" + repo, "git@github.com:" + ORG + "/" + repo):
        raise SystemExit("Wrong checkout")
    ref = "refs/heads/town-promotion"
    prev = git("ls-remote", "origin", ref).split()
    old = prev[0] if prev else None
    if old:
        git("fetch", "-q", "--no-tags", "origin", ref)
        if old != CONFIG[repo].get("controller", git("rev-parse", "origin/production")):
            raise SystemExit("Unknown controller revision")
    elif CONFIG[repo].get("controller"):
        raise SystemExit("Missing controller branch")
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(tmp)/"index")}
        git("read-tree", "--empty", env=env)
        for name, code in controller_files(repo).items():
            blob = git("hash-object", "-w", "--stdin", data=code.encode())
            git("update-index", "--add", "--cacheinfo", "100644," + blob + "," + name, env=env)
        tree = git("write-tree", env=env)
    if old and tree == git("rev-parse", old + "^{tree}"):
        print(old)
        return
    commit = git("commit-tree", tree, *(["-p", old] if old else []), "-m", "Install the Town release controller")
    locked = controller_rule()
    rid = existing(repo).get(CONTROL)
    if not rid:
        rid = api(repo, "rulesets", locked, "POST")["id"]
    path = f"rulesets/{rid}"
    if not matches(api(repo, path), locked):
        raise SystemExit("Inspect controller protection before changing it")
    # During an upgrade only repository administrators can fast-forward the
    # controller. Restore the original lock even if the push fails.
    try:
        if old:
            editing = {**locked, "bypass_actors": [{"actor_type": "RepositoryRole", "actor_id": 5,
                                                    "bypass_mode": "always"}]}
            api(repo, path, editing, "PUT")
        git("push", "origin", commit + ":" + ref)
    finally:
        if old:
            api(repo, path, locked, "PUT")
        if not matches(api(repo, path), locked):
            raise SystemExit("Check the controller lock immediately")
    if git("ls-remote", "origin", ref).split()[0] != commit:
        raise SystemExit("Wrong controller tip")
    CONFIG[repo]["controller"] = commit
    (ROOT/"repositories.json").write_text(json.dumps(CONFIG, indent=2, sort_keys=True) + "\n")
    print(commit)


if __name__ == "__main__":
    install(*sys.argv[1:])
