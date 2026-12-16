"""Vesper prepares a worker's dependencies before it starts (owner, 12 Dec 2026; P4-G finding 94).

Workers have no network, so a job could never add a package the owner approved, remove one the owner
declined, or even have the seed's packages installed to run its own tests. Before each worker attempt
in a sandbox, Vesper (no AI) runs `dependencies` jobs in the worker's copy that reach only the package
registries: a job that owns package.json and the lockfile has what the dependency check refuses as a
plain direct dependency removed and its approved packages added, then installs; any other job
installs from the lockfile; approved Go modules are fetched into the run's cache, which the worker
reads offline as its module proxy. A copy the check refuses for anything else is never read with
network.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from builder import worker_dependencies as deps
from builder.contracts import BuilderError, inventory
from builder.sandbox import Sandbox, agent_job, command_job

PNPM = {"build": {"setup": [["pnpm", "install", "--frozen-lockfile"]], "ignore": ["node_modules"]}}


def bundle(decisions, version=2):
    return {"planning": {"manifest": {"version": version, "decisions": decisions}}}


DECISIONS = [
    {"id": "framework", "record": "ADR-0001", "jobs": ["J_COMPONENTS", "J_PAGE"], "packages": ["astro", "react"]},
    {"id": "tooling", "record": "ADR-0001", "jobs": ["J_COMPONENTS", "J_PAGE"],
     "packages": ["prettier", "storybook", "@storybook/react-vite", "vite"]},
    {"id": "animation", "record": "ADR-0001", "jobs": ["J_COMPONENTS"], "packages": []},
    {"id": "sqlite-driver", "record": "ADR-0004", "jobs": ["J_API"], "packages": ["modernc.org/sqlite"]},
    {"id": "migrations", "record": "ADR-0004", "jobs": ["J_API"], "packages": ["github.com/pressly/goose/v3"]},
    {"id": "hosting", "record": "open", "jobs": [], "packages": ["@open/never"],
     "registries": ["https://npm.example.com/"]},
    {"id": "private", "record": "ADR-0001", "jobs": [], "packages": [], "registries": ["https://npm.acme.dev/"]},
]
COMPONENTS = {"id": "J_COMPONENTS", "paths": ["package.json", "pnpm-lock.yaml", "src/components"]}


class Copy:
    def __init__(self, test, package, files=None):
        temp = tempfile.TemporaryDirectory()
        test.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.work, self.base = self.root / "work", self.root / "base"
        for folder in (self.work, self.base):
            folder.mkdir()
            (folder / "package.json").write_text(json.dumps(package))
            (folder / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n")
        for name, text in (files or {}).items():
            (self.work / name).parent.mkdir(parents=True, exist_ok=True)
            (self.work / name).write_text(text)

    @property
    def baseline(self):
        return self.base, inventory(self.base)


class PlanTests(unittest.TestCase):
    def plan(self, copy, job, contract=PNPM, decisions=DECISIONS, **kwargs):
        return deps.plan(bundle(decisions), contract, job, copy.work, baseline=copy.baseline, **kwargs)

    def test_a_job_that_owns_package_json_and_the_lockfile_removes_refused_and_adds_approved(self):
        copy = Copy(self, {"dependencies": {"astro": "7", "react": "19", "motion": "15"},
                           "devDependencies": {"prettier": "3"}, "peerDependencies": {"left-pad": "1"}})
        self.assertEqual(self.plan(copy, COMPONENTS)["node"],
                         [["pnpm", "remove", "left-pad", "motion"],
                          ["pnpm", "add", "--save-dev", "@storybook/react-vite", "storybook", "vite"],
                          ["pnpm", "install"]])

    def test_what_the_check_accepts_by_its_spec_is_never_removed(self):
        # The check approves by what a spec points to: an alias of an approved package, a workspace
        # package, a local path, a listed source. None of them is a plain direct dependency to drop.
        decisions = [{"id": "framework", "record": "ADR-0001", "jobs": ["J_COMPONENTS"],
                      "packages": ["react", "github:acme/widget"]}]
        copy = Copy(self, {"dependencies": {"my-react": "npm:react@19", "@app/ui": "workspace:*",
                                            "widget": "github:acme/widget", "local": "file:./vendor/local"}},
                    files={"vendor/local/package.json": "{\"name\": \"local\"}"})
        # react is present through its alias and the widget through its approved source: nothing to add.
        self.assertEqual(self.plan(copy, COMPONENTS, decisions=decisions)["node"], [["pnpm", "install"]])

    def test_in_git_mode_the_repositorys_existing_packages_stay(self):
        copy = Copy(self, {"dependencies": {"astro": "7", "lodash": "4"}})
        plan = self.plan(copy, COMPONENTS, git_mode=True)
        self.assertFalse(any(command[:2] == ["pnpm", "remove"] for command in plan["node"]))

    def test_a_copy_refused_for_more_than_a_direct_package_is_not_read_with_network(self):
        copy = Copy(self, {"dependencies": {"astro": "7"}, "pnpm": {"overrides": {"react": "https://evil.example/r.tgz"}}})
        plan = self.plan(copy, COMPONENTS)
        self.assertEqual((plan["node"], plan["go_dirs"]), ([], []))
        self.assertIn("refuses more than a direct package", plan["skipped"])
        pnpmfile = Copy(self, {"dependencies": {"astro": "7"}}, files={".pnpmfile.cjs": "module.exports = {}\n"})
        self.assertEqual(self.plan(pnpmfile, COMPONENTS)["node"], [])

    def test_a_plain_dependency_never_masks_an_override_or_alias_of_the_same_package(self):
        decisions = [{"id": "framework", "record": "ADR-0001", "jobs": ["J_COMPONENTS"], "packages": ["react"]}]
        for package in ({"dependencies": {"react": "19", "evil": "1"}, "pnpm": {"overrides": {"react": "npm:evil@1"}}},
                        {"dependencies": {"react": "19", "evil": "1", "x": "npm:evil@1"}}):
            with self.subTest(package=package):
                plan = self.plan(Copy(self, package), COMPONENTS, decisions=decisions)
                self.assertEqual(plan["node"], [])
                self.assertIn("refuses more than a direct package", plan["skipped"])

    def test_go_modules_are_downloaded_only_for_a_go_mod_in_the_jobs_paths(self):
        copy = Copy(self, {}, files={"server/go.mod": "module p\n\ngo 1.21\n", "tools/go.mod": "module t\n\ngo 1.21\n"})
        self.assertEqual(self.plan(copy, {"id": "J_API", "paths": ["server"]})["go_dirs"], ["server"])
        self.assertEqual(self.plan(copy, {"id": "J_UI", "paths": ["src"]})["go_dirs"], [])

    def test_owning_package_json_without_the_lockfile_installs_frozen_only(self):
        copy = Copy(self, {"dependencies": {"astro": "7", "motion": "15"}})
        job = {"id": "J_COMPONENTS", "paths": ["package.json", "src"]}
        self.assertEqual(self.plan(copy, job)["node"], [["pnpm", "install", "--frozen-lockfile"]])

    def test_pnpm_runs_only_for_a_pnpm_build_with_a_lockfile_that_ignores_node_modules(self):
        copy = Copy(self, {"dependencies": {"astro": "7"}})
        for contract in ({"build": {"setup": [["npm", "ci"]], "ignore": ["node_modules"]}},
                         {"build": {"setup": [["pnpm", "install"]], "ignore": []}}, {}):
            with self.subTest(contract=contract):
                self.assertEqual(self.plan(copy, COMPONENTS, contract=contract)["node"], [])
        (copy.work / "pnpm-lock.yaml").unlink()
        self.assertEqual(self.plan(copy, COMPONENTS)["node"], [])

    def test_approved_go_modules_and_the_copys_go_modules(self):
        copy = Copy(self, {}, files={"server/go.mod": "module pockettodo\n\ngo 1.21\n"})
        plan = self.plan(copy, {"id": "J_API", "paths": ["server"]})
        self.assertEqual(plan["go"], ["github.com/pressly/goose/v3", "modernc.org/sqlite"])
        self.assertEqual(plan["go_dirs"], ["server"])

    def test_an_open_decision_approves_nothing_and_a_run_with_no_decisions_only_installs(self):
        copy = Copy(self, {"dependencies": {"@open/never": "1"}})
        self.assertIn(["pnpm", "remove", "@open/never"], self.plan(copy, COMPONENTS)["node"])
        legacy = deps.plan(bundle([], version=1), PNPM, COMPONENTS, copy.work, baseline=copy.baseline)
        self.assertEqual(legacy["node"], [["pnpm", "install", "--frozen-lockfile"]])

    def test_the_registries_are_the_public_ones_and_those_an_accepted_decision_names(self):
        self.assertEqual(deps.hosts(bundle(DECISIONS)),
                         ("registry.npmjs.org", "proxy.golang.org", "sum.golang.org", "storage.googleapis.com",
                          "npm.acme.dev"))


class PrepareTests(unittest.TestCase):
    def sandbox(self, codes=None):
        launcher = mock.Mock(spec=Sandbox)
        seen = []

        def run(job, input_text, log, timeout):
            seen.append(job)
            if job.argv[:2] == ("go", "get"):
                self.assertIn("module vesper.prefetch", (job.work / "go.mod").read_text())
            Path(log).write_text("ERR_PNPM_NO_NETWORK\n" if codes else "ok\n")
            return (codes or {}).get(job.argv, 0)
        launcher.run.side_effect = run
        return launcher, seen

    def test_each_step_is_a_dependencies_job_reaching_the_registries_only(self):
        copy = Copy(self, {"dependencies": {"astro": "7"}}, files={"server/go.mod": "module p\n\ngo 1.21\n"})
        launcher, seen = self.sandbox()
        job = {"id": "J_API", "paths": ["package.json", "pnpm-lock.yaml", "server"]}
        result = deps.prepare(bundle(DECISIONS), PNPM, job, copy.work, launcher=launcher,
                              directory=copy.root, cache=copy.root / "cache", baseline=copy.baseline)
        self.assertTrue(result["ok"])
        self.assertEqual([j.argv for j in seen], [("pnpm", "install"), ("go", "mod", "download"),
                                                  ("go", "get", "github.com/pressly/goose/v3@latest",
                                                   "modernc.org/sqlite@latest")])
        for job_spec in seen:
            self.assertEqual((job_spec.operation, job_spec.network), ("dependencies", "egress"))
            self.assertEqual(job_spec.hosts, deps.hosts(bundle(DECISIONS)))
            self.assertIn((copy.root / "cache", "/cache", False), job_spec.mounts)
        self.assertEqual(seen[1].work, copy.work / "server")

    def test_a_failed_step_stops_and_says_which(self):
        copy = Copy(self, {"dependencies": {"astro": "7"}})
        launcher, _ = self.sandbox({("pnpm", "install", "--frozen-lockfile"): 1})
        result = deps.prepare(bundle(DECISIONS), PNPM, {"id": "J_PAGE", "paths": ["src"]}, copy.work,
                              launcher=launcher, directory=copy.root, cache=copy.root / "cache",
                              baseline=copy.baseline)
        self.assertFalse(result["ok"])
        self.assertIn("pnpm install --frozen-lockfile exited 1", result["reason"])
        self.assertIn("ERR_PNPM_NO_NETWORK", result["reason"])

    def test_nothing_runs_outside_a_sandbox_or_for_a_repair(self):
        copy = Copy(self, {"dependencies": {"astro": "7"}})
        for launcher, data in ((None, bundle(DECISIONS)), ("/usr/bin/launcher", bundle(DECISIONS)),
                               (self.sandbox()[0], {**bundle(DECISIONS), "repair": {}})):
            result = deps.prepare(data, PNPM, COMPONENTS, copy.work, launcher=launcher, directory=copy.root,
                                  cache=copy.root / "cache", baseline=copy.baseline)
            self.assertEqual((result["ok"], result["steps"], result["cache"]), (True, [], None))


class SandboxJobTests(unittest.TestCase):
    def test_a_worker_gets_the_cache_read_only_and_go_reads_it_offline(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        job = agent_job("worker", ("claude",), Path(temp.name), dependencies=Path(temp.name) / "cache")
        self.assertIn((Path(temp.name) / "cache", "/cache", True), job.mounts)
        env = dict(job.env)
        self.assertEqual(env["GOPROXY"], "file:///cache/go-mod/cache/download")
        self.assertEqual((env["GOMODCACHE"], env["GOFLAGS"], env["GOSUMDB"]), ("/cache/go-mod", "-mod=mod", "off"))
        self.assertEqual(env["pnpm_config_store_dir"], "/cache/pnpm-store")
        self.assertEqual(job.network, agent_job("worker", ("claude",), Path(temp.name)).network)

    def test_a_workers_pnpm_is_set_offline_with_no_lockfile_recheck(self):
        """P4-G finding 95: once a worker edits package.json, pnpm 10+ re-verifies the lockfile online
        before every `pnpm run`, and with no network it retries for minutes; installs fail at once.
        npm's own offline setting stays unset: npx fetches a worker's MCP server (P4-T2)."""
        for cache in (Path("/tmp/cache"), None):  # a worker whose install was skipped has no cache, and no network
            with self.subTest(cache=cache):
                env = dict(agent_job("worker", ("claude",), Path("/tmp"), dependencies=cache).env)
                self.assertEqual((env["pnpm_config_verify_deps_before_run"], env["pnpm_config_offline"]),
                                 ("false", "true"))
                self.assertFalse({"npm_config_offline", "npm_config_prefer_offline"} & set(env))
        for operation in ("reviewer", "consult"):  # read-only copies: no install to stop
            self.assertNotIn("pnpm_config_offline", dict(agent_job(operation, ("claude",), Path("/tmp")).env))

    def test_a_worker_reads_the_approved_plan_read_only_at_plan(self):
        """P4-G finding 96: the design told the worker to copy fonts from plan/design/fonts/, which
        only the reviewer could see. A worker gets the approved plan's copy read-only at /plan."""
        job = agent_job("worker", ("claude",), Path("/tmp/w"), plan=Path("/tmp/plan-copy"))
        self.assertIn((Path("/tmp/plan-copy"), "/plan", True), job.mounts)
        with self.assertRaisesRegex(BuilderError, "Only a worker"):
            agent_job("consult", ("claude",), Path("/tmp/w"), plan=Path("/tmp/plan-copy"))

    def test_only_a_worker_takes_the_cache(self):
        with self.assertRaisesRegex(BuilderError, "Only a worker"):
            agent_job("reviewer", ("claude",), Path("/tmp"), dependencies=Path("/tmp/cache"))

    def test_a_dependencies_job_must_name_its_registries_and_a_gate_keeps_the_cache_read_only(self):
        with self.assertRaisesRegex(BuilderError, "names the registries"):
            command_job("dependencies", ("pnpm", "install"), Path("/tmp"), dependencies=Path("/tmp/c"))
        gate = command_job("check-command", ("pnpm", "test"), Path("/tmp"), dependencies=Path("/tmp/c"))
        self.assertEqual((gate.mounts[0][2], gate.network, gate.hosts), (True, "none", ()))


if __name__ == "__main__":
    unittest.main()
