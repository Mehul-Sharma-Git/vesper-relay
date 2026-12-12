"""Vesper prepares a worker's dependencies before it starts (owner, 12 Dec 2026; P4-G finding 94).

Workers have no network, so a job could never add a package the owner approved, remove one the owner
declined, or even have the seed's packages installed to run its own tests. Before each worker
attempt Vesper (no AI) runs setup commands in the worker's copy, with network to the registries only:
for a job that owns package.json it removes packages no accepted decision approves and adds the
approved packages of the decisions the job depends on, then installs; for any other job it installs
from the lockfile. Approved Go modules are fetched into the run's module cache, which the worker reads
offline as its module proxy.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from builder import worker_dependencies as deps
from builder.contracts import BuilderError
from builder.sandbox import agent_job


def bundle(decisions):
    return {"planning": {"manifest": {"version": 2, "decisions": decisions}}}


DECISIONS = [
    {"id": "framework", "record": "ADR-0001", "jobs": ["J_COMPONENTS", "J_PAGE"], "packages": ["astro", "react"]},
    {"id": "tooling", "record": "ADR-0001", "jobs": ["J_COMPONENTS", "J_PAGE"],
     "packages": ["prettier", "storybook", "@storybook/react-vite", "vite"]},
    {"id": "animation", "record": "ADR-0001", "jobs": ["J_COMPONENTS"], "packages": []},
    {"id": "sqlite-driver", "record": "ADR-0004", "jobs": ["J_API"], "packages": ["modernc.org/sqlite"]},
    {"id": "migrations", "record": "ADR-0004", "jobs": ["J_API"], "packages": ["github.com/pressly/goose/v3"]},
    {"id": "hosting", "record": "open", "jobs": [], "packages": ["@open/never"]},
]


class PlanTests(unittest.TestCase):
    def workspace(self, package):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "package.json").write_text(json.dumps(package))
        return root

    def test_a_job_that_owns_package_json_removes_declined_and_adds_approved_packages(self):
        work = self.workspace({"dependencies": {"astro": "7", "react": "19", "motion": "15"},
                               "devDependencies": {"prettier": "3"}})
        job = {"id": "J_COMPONENTS", "paths": ["package.json", "pnpm-lock.yaml", "src/components"]}
        plan = deps.plan(bundle(DECISIONS), job, work)
        self.assertEqual(plan["node"], [["pnpm", "remove", "motion"],
                                        ["pnpm", "add", "--save-dev", "@storybook/react-vite", "storybook", "vite"],
                                        ["pnpm", "install"]])
        self.assertEqual(plan["go"], [])

    def test_a_job_without_package_json_installs_from_the_lockfile_only(self):
        work = self.workspace({"dependencies": {"astro": "7", "motion": "15"}})
        job = {"id": "J_PAGE", "paths": ["src/pages"]}
        self.assertEqual(deps.plan(bundle(DECISIONS), job, work)["node"],
                         [["pnpm", "install", "--frozen-lockfile"]])

    def test_an_open_decision_approves_nothing(self):
        work = self.workspace({"dependencies": {"@open/never": "1"}})
        job = {"id": "J_COMPONENTS", "paths": ["package.json"]}
        self.assertIn(["pnpm", "remove", "@open/never"], deps.plan(bundle(DECISIONS), job, work)["node"])

    def test_approved_go_modules_of_the_job_are_fetched(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        job = {"id": "J_API", "paths": ["server"]}
        plan = deps.plan(bundle(DECISIONS), job, Path(temp.name))
        self.assertEqual(plan["node"], [])
        self.assertEqual(plan["go"], ["github.com/pressly/goose/v3", "modernc.org/sqlite"])

    def test_a_run_with_no_decisions_prepares_nothing(self):
        work = self.workspace({"dependencies": {"left-pad": "1"}})
        job = {"id": "J1", "paths": ["package.json"]}
        self.assertEqual(deps.plan({"planning": {"manifest": {"version": 1}}}, job, work),
                         {"node": [["pnpm", "install", "--frozen-lockfile"]], "go": []})
        empty = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(empty, ignore_errors=True))
        self.assertEqual(deps.plan({}, job, empty), {"node": [], "go": []})


class PrepareTests(unittest.TestCase):
    def test_prepare_runs_each_command_as_setup_with_the_cache_and_fetches_go_in_a_scratch_module(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        work, cache, folder = root / "work", root / "cache", root / "attempt"
        work.mkdir()
        folder.mkdir()
        (work / "package.json").write_text(json.dumps({"dependencies": {"astro": "7"}}))
        calls = []

        def fake(operation, command, where, home, log, launcher, timeout, gate_env, dependencies=None, **kw):
            calls.append((operation, command, Path(where), dependencies))
            if command[:2] == ["go", "get"]:
                self.assertIn("module vesper.prefetch", (Path(where) / "go.mod").read_text())
            log.write_text("ok\n")
            return 0
        job = {"id": "J_API", "paths": ["package.json", "server"]}
        with mock.patch("builder.worker_dependencies.launch_command", side_effect=fake):
            result = deps.prepare(bundle(DECISIONS), {"gate_env": []}, job, work, launcher=None,
                                  directory=folder, cache=cache)
        self.assertEqual([c[0] for c in calls], ["setup"] * len(calls))
        self.assertTrue(all(c[3] == cache for c in calls))
        self.assertIn(["go", "get", "github.com/pressly/goose/v3@latest", "modernc.org/sqlite@latest"],
                      [c[1] for c in calls])
        self.assertEqual(calls[0][2], work)
        self.assertTrue(result["ok"])
        self.assertEqual(result["cache"], cache)
        self.assertEqual([step["exit_code"] for step in result["steps"]], [0] * len(calls))

    def test_a_failed_command_stops_and_says_which(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "work").mkdir()
        (root / "attempt").mkdir()
        (root / "work" / "package.json").write_text("{}")

        def fake(operation, command, where, home, log, *args, **kwargs):
            log.write_text("ERR_PNPM_NO_NETWORK\n")
            return 1
        with mock.patch("builder.worker_dependencies.launch_command", side_effect=fake):
            result = deps.prepare(bundle(DECISIONS), {}, {"id": "J_PAGE", "paths": ["src"]}, root / "work",
                                  launcher=None, directory=root / "attempt", cache=root / "cache")
        self.assertFalse(result["ok"])
        self.assertIn("pnpm install --frozen-lockfile exited 1", result["reason"])
        self.assertIn("ERR_PNPM_NO_NETWORK", result["reason"])


class WorkerJobTests(unittest.TestCase):
    def test_a_worker_gets_the_cache_read_only_and_go_reads_it_offline(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        job = agent_job("worker", ("claude",), Path(temp.name), dependencies=Path(temp.name) / "cache")
        self.assertIn((Path(temp.name) / "cache", "/cache", True), job.mounts)
        env = dict(job.env)
        self.assertEqual(env["GOPROXY"], "file:///cache/go-mod/cache/download")
        self.assertEqual(env["GOMODCACHE"], "/cache/go-mod")
        self.assertEqual(env["GOFLAGS"], "-mod=mod")
        self.assertEqual(env["GOSUMDB"], "off")
        self.assertEqual(job.network, agent_job("worker", ("claude",), Path(temp.name)).network)

    def test_only_a_worker_takes_the_cache(self):
        with self.assertRaisesRegex(BuilderError, "Only a worker"):
            agent_job("reviewer", ("claude",), Path("/tmp"), dependencies=Path("/tmp/cache"))


if __name__ == "__main__":
    unittest.main()
