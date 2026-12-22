import unittest
from unittest.mock import patch
import controller
import policy


class Rules(unittest.TestCase):
    def test_release_inventory(self):
        self.assertEqual(set(policy.CONFIG), set(controller.WORKFLOWS) | {policy.CATALOG, "woodblock"})
        self.assertEqual(len({v["app_id"] for v in policy.CONFIG.values() if "app_id" in v}), 6)
        for repo in policy.CONFIG:
            self.assertEqual(set(policy.CONFIG[repo]["rulesets"]), {r["name"] for r in policy.policy(repo)})

    def test_woodblock_controller(self):
        code = policy.controller_files("woodblock")["controller.py"]
        self.assertIn('"woodblock": "alpha.yml"', code)
        self.assertIn('if repo in ("woodblock", "macmillan"):', code)
        self.assertNotIn('"design-system"', code)
        compile(code, "controller.py", "exec")

    def test_environment_and_controller_file_drift(self):
        repo = "tools"
        source = policy.controller_files(repo)
        ref = {"object": {"sha": policy.CONFIG[repo]["controller"]}}
        tree = {"truncated": False, "tree": [
            dict(path=key, mode="100644", type="blob", sha=policy.blob_id(code))
            for key, code in source.items()]}
        env = {"deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True}}
        allowed = dict(total_count=1, branch_policies=[{"type": "branch", "name": "town-promotion"}])
        with patch("builtins.print"):
            with patch.object(policy, "api", side_effect=[ref, tree, env, allowed]):
                self.assertTrue(policy.check_controller(repo, public=True))
            with patch.object(policy, "api", side_effect=[ref, tree, env, dict(allowed, total_count=2)]):
                self.assertFalse(policy.check_controller(repo, public=True))
            with patch.object(policy, "api", side_effect=[ref, tree, env, allowed, {"secrets": []}]):
                self.assertFalse(policy.check_controller(repo, public=False))
            tree["tree"][0]["sha"] = "wrong"
            with patch.object(policy, "api", side_effect=[ref, tree]):
                self.assertFalse(policy.check_controller(repo, public=True))

    def test_pierkeeper_recovery_can_change_only_release_mode(self):
        mode = "backend/cmd/migrate/release-mode"
        def tree(blob, data):
            return {"truncated": False, "tree": [
                dict(path=mode, mode="100644", type="blob", sha=blob),
                dict(path="backend/normal", mode="100644", type="blob", sha=data)]}
        with patch.object(controller, "tip", return_value="restore"), \
             patch.object(controller, "verified_base", return_value="previous"), \
             patch.object(controller, "api") as api:
            start = [{"parents": [{"sha": "failed"}], "tree": {"sha": "new"}},
                     {"tree": {"sha": "original"}}, tree("release", "kept")]
            rollback = {"content": "cm9sbGJhY2sK"}
            api.side_effect = start + [tree("rollback", "kept"), rollback]
            controller.verify_recovery("pierkeeper", "12", "failed", "restore")
            api.side_effect = start + [tree("rollback", "changed"), rollback]
            with self.assertRaisesRegex(SystemExit, "Unexpected recovery change"):
                controller.verify_recovery("pierkeeper", "12", "failed", "restore")
            api.side_effect = start + [tree("release", "kept"), {"content": "cmVsZWFzZQo="}]
            with self.assertRaisesRegex(SystemExit, "Wrong migration mode"):
                controller.verify_recovery("pierkeeper", "12", "failed", "restore")

    @patch("controller.time.sleep")
    def test_delayed_read_does_not_repeat_a_write(self, delay):
        with patch.object(controller, "tip", side_effect=["old", "old", "new"]):
            controller.confirm_update("production", "old", "new")
        self.assertEqual(delay.call_count, 2)
        with patch.object(controller, "tip", return_value="other"), self.assertRaises(SystemExit):
            controller.confirm_update("production", "old", "new")
        with patch.object(controller, "tip", return_value="old"), self.assertRaises(SystemExit):
            controller.confirm_update("production", "old", "new")

    def test_protections(self):
        for name in policy.CONFIG:
            rules = policy.policy(name)
            self.assertEqual(rules[0]["rules"], policy.integrity())
            self.assertEqual(rules[0]["bypass_actors"], [])
            self.assertIn("refs/heads/development", rules[0]["conditions"]["ref_name"]["include"])
            for rule in rules[1:]:
                self.assertNotIn("refs/heads/development", rule["conditions"]["ref_name"]["include"])
            if name == "data-catalog":
                self.assertFalse(any(r["bypass_actors"] for r in rules))
                self.assertEqual(len(rules[1]["rules"][1]["parameters"]["required_status_checks"]), 5)
            elif name in policy.HUMAN:
                self.assertFalse(any(r["bypass_actors"] for r in rules))
                route, staging, production = rules[-3:]
                rule, = route["rules"]
                self.assertEqual(route["conditions"]["ref_name"]["include"], ["refs/heads/staging", "refs/heads/production"])
                self.assertEqual((rule["type"], rule["parameters"]["allowed_merge_methods"]), ("pull_request", ["merge"]))
                for rule, target in ((staging, "staging"), (production, "production")):
                    self.assertEqual(rule["conditions"]["ref_name"]["include"], ["refs/heads/" + target])
                    required = rule["rules"][0]["parameters"]["required_status_checks"]
                    self.assertEqual([c["context"] for c in required], ["Release checks", target + " promotion"])
                    self.assertEqual({c["integration_id"] for c in required}, {15368})
            else:
                route, staging, production = rules[-3:]
                self.assertEqual(route["bypass_actors"], [
                    {"actor_id": policy.CONFIG[name]["app_id"], "actor_type": "Integration", "bypass_mode": "always"}])
                self.assertEqual(route["rules"][0]["type"], "pull_request" if name == "tools" else "update")
                for rule, target in ((staging, "staging"), (production, "production")):
                    self.assertEqual(rule["bypass_actors"], [])
                    self.assertEqual(rule["conditions"]["ref_name"]["include"], ["refs/heads/" + target])
                    if policy.CONFIG[name].get("direct_alpha") and target == "production":
                        self.assert_direct(name)
                        continue
                    check, = rule["rules"][0]["parameters"]["required_status_checks"]
                    self.assertTrue(check["context"].endswith(" verified " + target))
                    self.assertEqual(check["integration_id"], 15368)

    def assert_direct(self, repo):
        route, staging, prod = policy.policy(repo)[-3:]
        self.assertEqual(route["conditions"]["ref_name"]["include"], ["refs/heads/staging"])
        self.assertEqual(prod["bypass_actors"], [])
        self.assertEqual(prod["rules"][0], policy.pull_request())
        check = prod["rules"][1]["parameters"]
        self.assertTrue(check["strict_required_status_checks_policy"])
        self.assertEqual(check["required_status_checks"], [{"context":"Alpha production checks","integration_id":policy.ACTIONS}])

    def test_procedure_gate(self):
        rule = policy.ruleset("Town procedure production", ["production"], policy.integrity() + policy.direct_rules())
        rule["updated_at"] = "2026-12-21T20:44:36.769-05:00"
        with patch.object(policy, "api", return_value=rule), patch("builtins.print"):
            self.assertTrue(policy.procedure_ok())
            del rule["bypass_actors"]
            self.assertTrue(policy.procedure_ok(public=True))
            rule["updated_at"] = "2026-12-22T01:45:00Z"
            self.assertFalse(policy.procedure_ok(public=True))

    def test_direct_alpha(self):
        for repo in ("woodblock", "design-system", "lex", "macmillan"):
            with patch.dict(policy.CONFIG[repo], direct_alpha=True):
                self.assert_direct(repo)
        for repo in ("tools", "pierkeeper"):
            with patch.dict(policy.CONFIG[repo], direct_alpha=True), self.assertRaises(ValueError):
                policy.policy(repo)

    def test_bypass_change_detected(self):
        expected = policy.controller_rule()
        changed = dict(expected, bypass_actors=[dict(actor_type="RepositoryRole", actor_id=5)])
        self.assertFalse(policy.matches(changed, expected))
        self.assertTrue(policy.matches(dict(expected, rules=list(reversed(expected["rules"]))), expected))
        self.assertFalse(policy.matches(dict(expected, enforcement="disabled"), expected))

    @patch.dict("os.environ", GITHUB_RUN_ID="12")
    @patch("controller.time.sleep")
    def test_stale_site_and_replayed_marker_rejected(self, delay):
        for readings in (["wrong", "8-1-production"], ["head", "1-1-production"]):
            with patch.object(controller, "site", side_effect=readings * 12), self.assertRaises(SystemExit):
                controller.verify_site("design-system", "production", "head", {"id": 8, "run_attempt": 1})
        self.assertEqual(delay.call_count, 22)

    @patch.dict("os.environ", GITHUB_RUN_ID="12")
    @patch("controller.time.sleep")
    def test_pages_propagation_requires_both_current_readings(self, delay):
        readings = ["stale", "8-1-staging", "head", "8-1-development", "head", "8-1-staging"]
        with patch.object(controller, "site", side_effect=readings) as calls:
            controller.verify_site("macmillan", "staging", "head", {"id": 8, "run_attempt": 1})
        self.assertEqual(delay.call_count, 2)
        self.assertEqual(len({call.args[0] for call in calls.call_args_list}), 6)

    def test_installed_tools_controller_checks_public_code(self):
        import types
        installed = types.ModuleType("installed")
        exec(policy.controller_files("tools")["controller.py"], installed.__dict__)
        base = dict.fromkeys(["bid-manager", "bigboard", "lex-lean"], "old")
        source = dict(base, **{"public-code": "site"})
        with patch.object(installed, "tip", side_effect=lambda ref: "stage" if ref == "staging" else "change"), \
             patch.object(installed, "api", return_value={"parents": [{"sha": "base"}]}), \
             patch.object(installed, "verified_base", return_value="base"), \
             patch.object(installed, "entries") as entries:
            entries.side_effect = [base.copy(), source, source]
            installed.verify_tools("staging", "1", "dev", "base", "change")
            entries.side_effect = [base.copy(), source, dict(source, portal="changed")]
            with self.assertRaisesRegex(SystemExit, "Unexpected paths"):
                installed.verify_tools("staging", "1", "dev", "base", "change")
            entries.side_effect = [base.copy(), source, dict(source, **{"public-code": "other"})]
            with self.assertRaisesRegex(SystemExit, "Staging differs for public-code"):
                installed.verify_tools("production", "1", "dev", "base", "change")

    def test_tool_paths_are_scoped(self):
        tree = dict.fromkeys(["bid-manager", "bigboard", "lex-lean"], "new")
        with patch.object(controller, "tip", return_value="change"), \
             patch.object(controller, "api", return_value={"parents": [{"sha": "base"}]}), \
             patch.object(controller, "entries", side_effect=[{}, tree, dict(tree, portal="changed")]), \
             self.assertRaisesRegex(SystemExit, "Unexpected paths"):
            controller.verify_tools("staging", "1", "dev", "base", "change")

    def test_check_is_bound_to_its_issuer_run_stage_and_prior_tip(self):
        base = "b" * 40
        name = "Tools verified production"
        valid = dict(app={"id": 15368}, name=name, conclusion="success",
                     details_url="https://github.com/example/tools/runs/999", external_id="12:" + base)
        with patch.object(controller, "api", return_value={"check_runs": [valid]}):
            self.assertEqual(controller.verified_base("next", name, "12"), base)
        for change in [dict(app={"id": 1}), dict(name="Tools verified staging"), dict(conclusion="failure"),
                       dict(external_id="112:" + base), dict(external_id=None), dict(external_id="12:bad")]:
            with patch.object(controller, "api", return_value={"check_runs": [dict(valid, **change)]}), \
                 self.assertRaises(SystemExit):
                controller.verified_base("next", name, "12")
        conflict = dict(valid, external_id="12:" + "c" * 40)
        with patch.object(controller, "api", return_value={"check_runs": [valid, conflict]}), \
             self.assertRaises(SystemExit):
            controller.verified_base("next", name, "12")

    @patch("controller.time.sleep")
    def test_wait_for_published_check(self, delay):
        base = "a" * 40
        name = "Town verified staging"
        success = dict(app={"id": 15368}, name=name, conclusion="success", external_id="123:" + base)
        with patch.object(controller, "api", side_effect=[
                {"check_runs": []}, {"check_runs": [success]}]):
            self.assertEqual(controller.verified_base("next", name, "123", attempts=3), base)
        delay.assert_called_once_with(2)
        with patch.object(controller, "api", return_value={"check_runs": []}) as api, \
             self.assertRaises(SystemExit):
            controller.verified_base("next", name, "123", attempts=3)
        self.assertEqual(api.call_count, 3)

    def test_verified_recovery_requires_the_prior_tree(self):
        with patch.object(controller, "tip", return_value="restore"), \
             patch.object(controller, "verified_base", return_value="previous"), \
             patch.object(controller, "api") as api:
            commit = {"parents": [{"sha": "failed"}], "tree": {"sha": "original"}}
            api.side_effect = [commit, {"tree": {"sha": "original"}}]
            controller.verify_recovery("macmillan", "12", "failed", "restore")
            api.side_effect = [commit, {"tree": {"sha": "other"}}]
            with self.assertRaisesRegex(SystemExit, "tree"):
                controller.verify_recovery("macmillan", "12", "failed", "restore")

    def test_recovery_rejects_unrelated_parent(self):
        with patch.object(controller, "tip", return_value="restore"), \
             patch.object(controller, "api", return_value={"parents": [{"sha": "unrelated"}]}), \
             self.assertRaisesRegex(SystemExit, "parent"):
            controller.verify_recovery("macmillan", "12", "failed", "restore")

    def test_code_owner_approval_is_not_added(self):
        params = policy.pull_request()["parameters"]
        self.assertFalse(params["require_code_owner_review"])
        self.assertEqual(params["required_approving_review_count"], 0)
        self.assertTrue(params["required_review_thread_resolution"])
