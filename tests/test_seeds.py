"""Starter seeds: `vesper start --mode build --seed NAME` (P4-T8).

A seed is a small working project in seeds/<name>/ plus its manifest, seeds/<name>.json: the
build step (ignored directories and setup commands) and the command gates it passes out of the
box. `start` copies the files into the run's seed/ and pre-fills the draft contract with that
build step and those gates; the planner assigns them to jobs. Each seed's CI workflow runs the
same gate commands word for word (team/knowledge/technical-lead/ci.md).

The fast tests below check the catalogue, the copy and the CI parity. SeedGateTests runs every
seed's build setup and gates through the real runner in the Docker sandbox; it needs the image
and the network for setup, so it runs only with VESPER_SEED_GATES=1 (the task's acceptance).
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
import test_builder

from builder import qa, seeds
from builder.contracts import BuilderError, inventory, validate
from builder.design import validate_tokens

VESPER = [sys.executable, "-B", str(ROOT / "vesper.py")]
NAMES = ("astro-site", "go-api", "vite-app")
NODE_SEEDS = ("astro-site", "vite-app")
SHA = re.compile(r"uses: [\w.-]+/[\w./-]+@([0-9a-f]{40}) # v\d")


def dockerfile_arg(name):
    return re.search(rf"^ARG {name}=(\S+)$", (ROOT / "sandbox" / "Dockerfile").read_text(), re.MULTILINE).group(1)


def with_job(contract):
    """The seed's draft contract once the planner has given it a title and one job with every gate."""
    ids = [check["id"] for check in contract["checks"]]
    return {**contract, "title": "Seeded", "delivery": "local patch",
            "requirements": [{"id": "R1", "description": "The seed's gates pass", "checks": ids}],
            "jobs": [{"id": "J1", "role": "frontend", "goal": "Change the seed", "paths": ["README.md"],
                      "depends_on": [], "checks": ids}]}


class CatalogueTests(unittest.TestCase):
    def test_the_three_seeds_are_offered(self):
        self.assertEqual(seeds.names(), NAMES)

    def test_each_manifest_is_a_valid_build_step_and_set_of_command_gates(self):
        for name in NAMES:
            with self.subTest(seed=name):
                manifest = seeds.manifest(name)
                self.assertTrue(manifest["description"].strip())
                self.assertTrue(manifest["checks"])
                self.assertTrue(all("command" in check and "script" not in check for check in manifest["checks"]))
                self.assertTrue(manifest["build"]["setup"])
                validate(with_job({"checks": manifest["checks"], "build": manifest["build"]}), {})

    def test_a_bad_manifest_is_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "demo").mkdir()
            (folder / "demo" / "README.md").write_text("# Demo\n")
            for broken in ({"description": "d", "build": {"setup": [["/bin/sh"]]}, "checks": []},
                           {"description": "d", "build": {}, "checks": [{"id": "G", "script": "g.py"}]},
                           {"description": "", "build": {}, "checks": [{"id": "G", "command": ["true"]}]},
                           {"description": "d", "build": {}, "checks": [{"id": "G", "command": ["true"]}],
                            "extra": 1}):
                (folder / "demo.json").write_text(json.dumps(broken))
                with self.subTest(manifest=broken), mock.patch.object(seeds, "SEEDS", folder):
                    with self.assertRaises(BuilderError):
                        seeds.manifest("demo")

    def test_seeds_hold_only_plain_files_and_no_build_output(self):
        for name in NAMES:
            with self.subTest(seed=name):
                files = inventory(seeds.SEEDS / name)  # refuses symlinks and special files
                ignored = seeds.manifest(name)["build"].get("ignore", [])
                self.assertFalse({path.split("/")[0] for path in files} & set(ignored))
                self.assertFalse([path for path in files if "__pycache__" in path or path.endswith(".DS_Store")])

    def test_node_seeds_pin_exact_versions_commit_a_lockfile_and_match_the_image(self):
        pnpm, playwright = dockerfile_arg("PNPM_VERSION"), dockerfile_arg("PLAYWRIGHT_VERSION")
        for name in NODE_SEEDS:
            with self.subTest(seed=name):
                folder = seeds.SEEDS / name
                self.assertTrue((folder / "pnpm-lock.yaml").is_file())
                package = json.loads((folder / "package.json").read_text())
                self.assertEqual(package["packageManager"], f"pnpm@{pnpm}")
                versions = {**package.get("dependencies", {}), **package.get("devDependencies", {})}
                loose = {key: value for key, value in versions.items() if not re.fullmatch(r"\d+\.\d+\.\d+", value)}
                self.assertEqual(loose, {})
                if "@playwright/test" in versions:
                    self.assertEqual(versions["@playwright/test"], playwright)
                self.assertEqual(seeds.manifest(name)["build"]["setup"][0], ["pnpm", "install", "--frozen-lockfile"])
                # The gates call the project's own scripts, so CI and a developer run the same thing.
                for check in seeds.manifest(name)["checks"]:
                    self.assertEqual(check["command"][:2], ["pnpm", "run"])
                    self.assertIn(check["command"][2], package["scripts"])

    def test_node_seeds_share_one_re_theme_hook_and_a_valid_tokens_file(self):
        hooks = {name: (seeds.SEEDS / name / "scripts" / "theme.mjs").read_text() for name in NODE_SEEDS}
        self.assertEqual(len(set(hooks.values())), 1, "the seeds' theme.mjs copies differ")
        for name in NODE_SEEDS:
            with self.subTest(seed=name):
                validate_tokens(json.loads((seeds.SEEDS / name / "tokens.json").read_text()))
                self.assertIn("theme:check", [" ".join(check["command"][2:]) for check in seeds.manifest(name)["checks"]])

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_the_generated_theme_matches_tokens_json_and_the_check_catches_a_stale_one(self):
        for name in NODE_SEEDS:
            with self.subTest(seed=name), tempfile.TemporaryDirectory() as temp:
                work = Path(temp) / name
                shutil.copytree(seeds.SEEDS / name, work)
                check = subprocess.run(["node", "scripts/theme.mjs", "--check"], cwd=work, capture_output=True,
                                       text=True, check=False)
                self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
                tokens = json.loads((work / "tokens.json").read_text())
                tokens["color"]["primary"]["$value"] = "#123456"
                (work / "tokens.json").write_text(json.dumps(tokens))
                stale = subprocess.run(["node", "scripts/theme.mjs", "--check"], cwd=work, capture_output=True,
                                       text=True, check=False)
                self.assertEqual(stale.returncode, 1, stale.stdout + stale.stderr)
                subprocess.run(["node", "scripts/theme.mjs"], cwd=work, check=True, capture_output=True)
                self.assertIn("#123456", (work / "src" / "styles" / "theme.css").read_text())

    def test_the_vite_app_has_the_shape_its_skill_describes(self):
        folder = seeds.SEEDS / "vite-app"
        for path in ("src/main.tsx", "src/app/store.ts", "src/app/router.tsx", "src/api/base.ts",
                     "src/components/ui/button.tsx", "src/components/ui/button.stories.tsx", "src/pages",
                     "src/styles/index.css", "src/styles/theme.css", "components.json", "vercel.json",
                     ".storybook/main.ts", "playwright.config.ts", "e2e"):
            with self.subTest(path=path):
                self.assertTrue((folder / path).exists())
        scripts = json.loads((folder / "package.json").read_text())["scripts"]
        for script in ("dev", "build", "preview", "typecheck", "lint", "format", "test", "e2e", "build-storybook"):
            self.assertIn(script, scripts)
        options = json.loads((folder / "tsconfig.app.json").read_text())["compilerOptions"]
        self.assertTrue(options["strict"] and options["noUncheckedIndexedAccess"])
        dependencies = json.loads((folder / "package.json").read_text())["dependencies"]
        for package in ("react", "react-router", "@reduxjs/toolkit", "react-redux", "react-hook-form", "zod",
                        "@hookform/resolvers", "class-variance-authority", "tailwind-merge"):
            self.assertIn(package, dependencies)

    def test_the_astro_site_has_react_islands_tailwind_shadcn_and_motion(self):
        folder = seeds.SEEDS / "astro-site"
        package = json.loads((folder / "package.json").read_text())
        for name in ("astro", "@astrojs/react", "react", "motion", "tailwindcss", "class-variance-authority"):
            self.assertIn(name, {**package["dependencies"], **package.get("devDependencies", {})})
        self.assertIn("client:", "".join(path.read_text() for path in (folder / "src" / "pages").glob("*.astro")))
        self.assertTrue((folder / "components.json").is_file())

    def test_the_go_api_offers_the_six_go_gates_and_their_build_setup(self):
        manifest = seeds.manifest("go-api")
        self.assertEqual(manifest["checks"],
                         [{key: gate[key] for key in ("id", "command", "timeout")} for gate in qa.GO_GATES])
        self.assertEqual(manifest["build"], qa.GO_BUILD)
        folder = seeds.SEEDS / "go-api"
        for path in ("go.mod", "cmd/api/main.go", "api/openapi.yaml", "migrations", ".golangci.yml", "Makefile"):
            with self.subTest(path=path):
                self.assertTrue((folder / path).exists())
        spec = (folder / "api" / "openapi.yaml").read_text()
        for route in ("/healthz:", "/readyz:"):
            self.assertIn(route, spec)
        makefile = (folder / "Makefile").read_text()
        for gate in qa.GO_GATES:
            with self.subTest(gate=gate["id"]):
                # A Makefile recipe line runs the gate's command word for word ($ doubled for make).
                self.assertIn("\t" + shlex.join(gate["command"]).replace("$", "$$") + "\n", makefile)


class WorkflowTests(unittest.TestCase):
    """Each seed's .github/workflows/ci.yml follows the CI rule set and runs its gates."""

    def test_ci_runs_the_seed_s_setup_and_gates_word_for_word(self):
        for name in NAMES:
            with self.subTest(seed=name):
                manifest = seeds.manifest(name)
                text = (seeds.SEEDS / name / ".github" / "workflows" / "ci.yml").read_text()
                for command in manifest["build"]["setup"]:
                    self.assertIn("run: " + shlex.join(command) + "\n", text)
                for check in manifest["checks"]:
                    self.assertIn("run: " + shlex.join(check["command"]) + "\n", text)

    def test_ci_follows_the_rule_set(self):
        for name in NAMES:
            with self.subTest(seed=name):
                text = (seeds.SEEDS / name / ".github" / "workflows" / "ci.yml").read_text()
                uses = re.findall(r"^\s*(?:- )?uses: .*$", text, re.MULTILINE)
                self.assertTrue(uses)
                for line in uses:
                    self.assertRegex(line.strip().removeprefix("- "), SHA)   # rule 12
                self.assertIn("permissions:\n  contents: read\n", text)           # rule 11
                self.assertIn("cancel-in-progress: ${{ github.event_name == 'pull_request' }}", text)  # rule 8
                self.assertIn("pull_request:", text)                              # rule 9
                self.assertIn("branches: [main]", text)
                jobs = re.findall(r"^  (\w[\w-]*):\n", text.split("\njobs:\n", 1)[1], re.MULTILINE)
                self.assertEqual(text.count("timeout-minutes:"), len(jobs))       # rule 10
                self.assertEqual(text.count("persist-credentials: false"), text.count("actions/checkout@"))  # rule 6
                self.assertIn("aquasecurity/trivy-action@", text)                 # rule 14
                self.assertIn("scan-type: fs", text)

    def test_dependabot_proposes_updates_to_the_pins(self):
        for name, ecosystem in (("vite-app", "npm"), ("astro-site", "npm"), ("go-api", "gomod")):
            with self.subTest(seed=name):
                text = (seeds.SEEDS / name / ".github" / "dependabot.yml").read_text()
                self.assertIn("package-ecosystem: github-actions\n", text)            # rule 12
                self.assertIn(f"package-ecosystem: {ecosystem}\n", text)

    def test_ci_uses_the_toolchain_the_sandbox_image_pins(self):
        go = (seeds.SEEDS / "go-api" / ".github" / "workflows" / "ci.yml").read_text()
        for name in ("STATICCHECK_VERSION", "GOLANGCI_LINT_VERSION", "GOVULNCHECK_VERSION"):
            with self.subTest(tool=name):
                self.assertIn(f"  {name}: {dockerfile_arg(name)}\n", go)
        self.assertIn("go-version-file: go.mod", go)
        self.assertIn(f"\ngo {dockerfile_arg('GO_VERSION')}\n", (seeds.SEEDS / "go-api" / "go.mod").read_text())
        for name in NODE_SEEDS:
            with self.subTest(seed=name):
                text = (seeds.SEEDS / name / ".github" / "workflows" / "ci.yml").read_text()
                self.assertEqual(set(re.findall(r"node-version: (\S+)", text)), {dockerfile_arg("NODE_VERSION")})


class StartTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.env = {**os.environ, "VESPER_CONFIG": test_builder.host_config(temp.name),
                    "XDG_STATE_HOME": str(self.temp / "state")}

    def start(self, project, *args, code=0):
        result = subprocess.run([*VESPER, "--project", str(project), "start", *args], capture_output=True, text=True,
                                env=self.env, check=False)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout) if code == 0 else result.stderr

    def test_start_copies_the_seed_and_drafts_its_build_step_and_gates(self):
        for name in NAMES:
            with self.subTest(seed=name):
                project = self.temp / name
                result = self.start(project, "--mode", "build", "--seed", name, "--idea", "A starter")
                self.assertEqual(result["seed"], name)
                self.assertEqual(inventory(project / "seed"), inventory(seeds.SEEDS / name))
                contract = json.loads((project / "plan" / "contract.json").read_text())
                manifest = seeds.manifest(name)
                self.assertEqual(contract["checks"], manifest["checks"])
                self.assertEqual(contract["build"], manifest["build"])
                self.assertEqual(contract["jobs"], [])
                intake = json.loads((project / "plan" / "intake.json").read_text())
                self.assertEqual(intake["seed"], name)
                managed = json.loads((project / ".vesper.json").read_text())
                self.assertEqual(managed["intake"], intake)
                validate(with_job(contract), {})

    def test_start_without_a_seed_is_unchanged(self):
        project = self.temp / "plain"
        result = self.start(project, "--mode", "build", "--idea", "A starter")
        self.assertNotIn("seed", result)
        self.assertEqual(list((project / "seed").iterdir()), [])
        self.assertNotIn("build", json.loads((project / "plan" / "contract.json").read_text()))

    def test_a_seed_only_starts_a_build_and_must_exist(self):
        said = self.start(self.temp / "a", "--mode", "build", "--seed", "rails-app", "--idea", "x", code=2)
        self.assertIn("rails-app", said)
        repo = self.temp / "repo"
        repo.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        said = self.start(self.temp / "b", "--mode", "feature", "--repo", str(repo), "--seed", "go-api",
                          "--idea", "x", code=2)
        self.assertIn("--seed", said)
        self.assertFalse((self.temp / "b").exists())


class BrokenSeedTests(unittest.TestCase):
    def test_a_broken_seed_is_refused_before_any_folder_is_made(self):
        import argparse

        import vesper
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / "seeds"
            (folder / "demo").mkdir(parents=True)
            (folder / "demo" / "README.md").write_text("# Demo\n")
            (folder / "demo.json").write_text(json.dumps({"description": "d", "build": {}, "checks": []}))
            project = Path(temp) / "run"
            args = argparse.Namespace(command="start", mode="build", idea="x", project=project, repo=Path(temp),
                                      seed="demo")
            with mock.patch.object(seeds, "SEEDS", folder), self.assertRaises(BuilderError):
                vesper.start(args)
            self.assertFalse(project.exists())


def engine_ready():
    from test_sandbox import engine_ready as ready
    return ready()


@unittest.skipUnless(os.environ.get("VESPER_SEED_GATES") == "1",
                     "set VESPER_SEED_GATES=1 to run every seed's setup and gates in the sandbox (network)")
class SeedGateTests(unittest.TestCase):
    """The acceptance: each seed, as `start` drafts it, passes its own gates in the Docker sandbox."""
    setUp = test_builder.BuilderTests.setUp
    write_plan = test_builder.BuilderTests.write_plan
    args = test_builder.BuilderTests.args
    command = test_builder.BuilderTests.command
    approve = test_builder.BuilderTests.approve
    candidate = test_builder.BuilderTests.candidate

    def passes(self, name):
        self.assertTrue(engine_ready(), "Docker and the sandbox image are needed (vesper sandbox build)")
        manifest = seeds.manifest(name)
        shutil.rmtree(self.project / "seed")
        (self.project / "seed").mkdir()
        seeds.place(name, self.project / "seed")
        contract = with_job({"checks": manifest["checks"], "build": manifest["build"]})
        contract["jobs"][0]["role"] = "backend" if name == "go-api" else "frontend"
        self.plan = contract
        self.write_plan()
        self.approve()
        attempt, workspace = self.candidate("J1")
        (workspace / "README.md").write_text((workspace / "README.md").read_text() + "\nSeeded by Vesper.\n")
        result = subprocess.run(self.args("submit", attempt["id"], "--sandbox", "docker"), capture_output=True,
                                text=True, check=False)
        done = self.command("status")["attempts"][-1]
        logs = {item["id"]: (self.project / item["log"]).read_text()[-3000:] for item in done["checks"]}
        self.assertEqual([item["exit_code"] for item in done.get("setup", [])],
                         [0] * len(manifest["build"]["setup"]), done.get("reason"))
        # P4-T11: the runner's own gates check the seed's ci.yml against its gates, and run actionlint.
        expected = {"vesper.ci": 0, "vesper.actionlint": 0, **{check["id"]: 0 for check in manifest["checks"]}}
        self.assertEqual({item["id"]: item["exit_code"] for item in done["checks"]},
                         expected, (result.stdout[-2000:], result.stderr[-2000:], done.get("reason"), logs))
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])

    def test_go_api(self):
        self.passes("go-api")

    def test_vite_app(self):
        self.passes("vite-app")

    def test_astro_site(self):
        self.passes("astro-site")


if __name__ == "__main__":
    unittest.main()
