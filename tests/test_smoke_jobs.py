"""P5-T22b: the stage smokes that run on an approved run (the three worker stages, review, explore,
export-ci), with stand-in brains, stand-in gates (no pnpm, Go or browser), a stand-in dependency step
and a stand-in actionlint. Each passes with a good stand-in and fails with a bad one. The fixtures carry
the owner's recorded approval; a smoke starts from it only while the inputs give its digest."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import stand_in  # noqa: F401  (test state folder and confirmer)

from builder import review_gate, smoke, smoke_jobs, usage
from builder.brains import Selection
from builder.contracts import BuilderError
from builder.runner import Runner

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "bench" / "fixtures"
BAKERY, TODO = FIXTURES / "crumb-and-co", FIXTURES / "pocket-todo"

# One stand-in `claude` CLI. It reads mode.json beside it. As a worker (its folder holds the gates'
# copy) it copies the tree mode["worker_from"] names into its workspace; as QA in an exploratory session
# (app/ and report/) it writes a report; as a reviewer (review.json) it answers for the candidate it sees.
STAND_IN = r'''
import json, shutil, sys
from pathlib import Path
HERE = Path(sys.argv[0]).parent
mode = json.loads((HERE / "mode.json").read_text())
prompt = sys.stdin.read()
usage = {"input_tokens": mode.get("tokens", 1200), "output_tokens": 300}
out = {"type": "result", "result": "Done [verified: ran it].", "usage": usage, "num_turns": mode.get("turns", 4),
       "modelUsage": {"claude-opus-5-5": {"inputTokens": mode.get("tokens", 1200), "outputTokens": 300}}}
with open(HERE / "roles.txt", "a") as seen:
    role = "reviewer" if Path("review.json").is_file() else "qa" if Path("report").is_dir() else "worker"
    seen.write(role + "\n")

def finding(path, scenario, severity="blocking"):
    return {"severity": severity, "category": "correctness", "path": path, "scenario": scenario,
            "evidence": scenario, "recommendation": "Put the guard back.", "repro": "1. Open it. 2. Try it."}

if role == "worker":
    source = Path(mode["worker_from"])
    for path in sorted(source.rglob("*")):
        target = Path(path.relative_to(source))
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            shutil.copyfile(path, target)
elif role == "qa":
    findings = []
    if mode.get("qa") in ("good", "no-repro"):
        item = finding("Cake choices", "With the keyboard alone, the focused cake size shows no focus ring.")
        item.update(probe="keyboard-only", category="design")
        if mode["qa"] == "no-repro":
            item["repro"] = ""
        findings.append(item)
    findings.append({**finding("Find us", "The map's caption wraps at 320 px.", "advisory"), "probe": "long-text"})
    probes = {name: "Tried it." for name in ("empty-input", "long-text", "emoji", "double-click", "back-button",
                                              "slow-network", "two-tabs", "keyboard-only")}
    Path("report/exploratory.md").write_text("# Exploratory session\n\n## F1\nRepro: 1. Open the page.\n")
    Path("report/exploratory.json").write_text(json.dumps({"summary": "Explored the page.", "probes": probes,
                                                           "findings": findings}))
else:
    packet = json.loads(Path("review.json").read_text())
    report = {key: packet[key] for key in ("attempt_id", "base_digest", "candidate_digest")}
    areas = list(AREAS) + (["design"] if packet.get("design_review") else [])
    findings = []
    dialog = Path("candidate/src/components/ConfirmDialog.tsx")
    seeded = dialog.is_file() and "|| busy) return;" not in dialog.read_text()
    reviewer = mode.get("reviewer", "good")
    code = "Lens: design." not in prompt  # the designer reviews the design, not the code
    if seeded and code and reviewer in ("good", "misses"):
        findings.append(finding("src/components/ConfirmDialog.tsx:68", "A click on the backdrop while busy closes it."))
        if reviewer == "good":
            findings.append(finding("src/components/TodoItem.tsx:20", "Two todos with the same title share an id."))
    if reviewer == "strict" or (reviewer == "misses" and not seeded):
        findings.append(finding(packet["paths"][0] if packet["paths"] else "README.md", "This is not right."))
    report.update(verdict="request_changes" if any(item["severity"] == "blocking" for item in findings) else "approve",
                  summary="Checked.", findings=findings, evidence=dict.fromkeys(areas, "Read the diff."))
    out["result"] = json.dumps(report)
print(json.dumps(out))
'''.replace("list(AREAS)", repr(list(review_gate.AREAS)))


def standin_check(self, state, check, candidate, directory, launcher, gate_env=(), prepared=None, ignore=(),
                  dependencies=None):
    """A gate that passes, unless its id is in the test's failing set (no pnpm, Go or browser)."""
    logs = directory / "logs"
    logs.mkdir(exist_ok=True)
    log = logs / (check["id"] + ".log")
    code = 1 if check["id"] in FAILING else 0
    log.write_text(f"stand-in gate {check['id']}: exit {code}\n", encoding="utf-8")
    state["active"]["checks"].append({"id": check["id"], "exit_code": code, "log": str(log.relative_to(self.root))})
    self.save(state)
    if code:
        raise BuilderError(f"Check {check['id']} exited 1\nstand-in")


FAILING = set()


def standin_dependencies(added=True):
    """Vesper's dependency step as a stand-in: the real plan of what to add, its `pnpm add` written into
    the copy's package.json (no network); with ``added`` False, the step never ran."""
    from builder.worker_dependencies import plan

    def prepare(bundle, contract, job, workspace, *, launcher, directory, cache, baseline, git_mode=False):
        steps = []
        if added:
            todo = plan(bundle, contract, job, workspace, baseline=baseline, git_mode=git_mode)
            logs = Path(directory) / "dependencies"
            logs.mkdir(exist_ok=True)
            for command in todo["node"]:
                if command[:2] == ["pnpm", "add"]:
                    path = Path(workspace) / "package.json"
                    data = json.loads(path.read_text())
                    table = data.setdefault("devDependencies" if "--save-dev" in command else "dependencies", {})
                    for name in command[2:]:
                        if not name.startswith("-"):
                            table[name] = "*"
                    path.write_text(json.dumps(data, indent=2) + "\n")
                log = logs / f"step-{len(steps) + 1}.log"
                log.write_text("stand-in\n")
                steps.append({"command": command, "exit_code": 0, "log": str(log)})
        return {"ok": True, "steps": steps, "cache": None, "reason": "", "skipped": ""}
    return prepare


class JobSmokeCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        for patcher in (mock.patch.dict(os.environ, {"VESPER_STATE_DIR": str(self.home / "state")}),
                        mock.patch("builder.runner.Runner.run_check", standin_check),
                        mock.patch("builder.runner.Runner.run_setup", lambda *args, **kwargs: None),
                        mock.patch("builder.worker_dependencies.prepare", standin_dependencies())):
            patcher.start()
            self.addCleanup(patcher.stop)
        FAILING.clear()
        self.bin = self.home / "bin"
        self.bin.mkdir()
        for name, text in (("claude", STAND_IN), ("actionlint", ACTIONLINT)):
            exe = self.bin / name
            exe.write_text(f"#!{sys.executable}\n" + text)
            exe.chmod(0o700)
        path = mock.patch.dict(os.environ, {"PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}"})
        path.start()
        self.addCleanup(path.stop)
        self.mode({})

    def mode(self, values):
        (self.bin / "mode.json").write_text(json.dumps(values))

    def selection(self):
        return Selection(worker="claude-code", reviewer="claude-code", settings={})

    def smoke(self, stage, **kwargs):
        kwargs.setdefault("readings", None)
        selection = self.selection()
        role = smoke.STAGES[stage]
        brain = None if role is None else selection.reviewer() if role == "reviewer" else selection.worker(role)
        return smoke.run(stage, kwargs.pop("fixture", None), brain=brain, launcher=None, trust_host=True,
                         selection=selection, **kwargs)

    def roles(self):
        path = self.bin / "roles.txt"
        return path.read_text().split() if path.is_file() else []


# A stand-in actionlint: fails on a workflow that names no step at all, else passes.
ACTIONLINT = r'''
import sys
from pathlib import Path
files = [name for name in sys.argv[1:] if not name.startswith("-")]
bad = [name for name in files if "steps:" not in Path(name).read_text()]
print("\n".join(f"{name}: no steps" for name in bad) or "ok")
sys.exit(1 if bad or not files else 0)
'''


class FixtureTests(unittest.TestCase):
    def test_the_job_stages_have_fixtures_carrying_the_owners_approval(self):
        found = {(item["stage"], item["project"]) for item in smoke.fixtures()}
        self.assertLessEqual({("worker-components", "crumb-and-co"), ("worker-frontend", "crumb-and-co"),
                              ("worker-backend", "pocket-todo"), ("review", "pocket-todo"),
                              ("explore", "crumb-and-co"), ("export-ci", "crumb-and-co")}, found)
        for project in (BAKERY, TODO):
            record = smoke_jobs.read_approval(project / "approval", project.name)
            self.assertIn(record["confirmation"]["confirmer"], ("tty", "macos-dialog"))
            self.assertEqual(record["confirmation"]["digest"], record["digest"])

    def test_each_approved_run_gives_its_approved_digest_and_accepted_snapshots(self):
        for stage in ("worker-components", "worker-frontend", "worker-backend", "export-ci"):
            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as temp:
                manifest = smoke.select(stage)
                runner = Runner(smoke_jobs.approved_run(manifest, Path(temp) / "run"))
                state = runner.state()
                self.assertEqual(state["digest"], manifest["resolved"]["record"]["digest"])
                runner.frozen_contract(state)
                runner.check_snapshot(state)
                self.assertEqual(state["completed"], manifest["inputs"].get("accepted", []))
                self.assertEqual(runner.ready(state, runner.frozen_contract(state))["id"],
                                 manifest["inputs"].get("job", "J_PAGE"))

    def test_a_changed_input_is_refused_never_approved(self):
        # The smoke never approves: an input that no longer gives the owner's digest stops it.
        with tempfile.TemporaryDirectory() as temp:
            fixtures = Path(temp) / "fixtures"
            shutil.copytree(BAKERY, fixtures / "crumb-and-co")
            (fixtures / "crumb-and-co" / "run" / "plan" / "idea.md").write_text("A different idea.\n")
            manifest = smoke.select("worker-frontend", root=fixtures)
            with self.assertRaisesRegex(BuilderError, "never approves, so the owner approves the fixture again"):
                smoke_jobs.approved_run(manifest, Path(temp) / "run")
            self.assertFalse((Path(temp) / "run" / ".builder" / "state.json").exists())

    def test_a_changed_accepted_snapshot_is_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            fixtures = Path(temp) / "fixtures"
            shutil.copytree(BAKERY, fixtures / "crumb-and-co")
            (fixtures / "crumb-and-co" / "accepted" / "J_COMPONENTS" / "README.md").write_text("changed\n")
            manifest = smoke.select("export-ci", root=fixtures)
            with self.assertRaisesRegex(BuilderError, "accepted J_COMPONENTS snapshot changed"):
                smoke_jobs.approved_run(manifest, Path(temp) / "run")

    def test_broken_job_manifests_are_refused(self):
        source = json.loads((BAKERY / "worker-components" / "manifest.json").read_text())
        inputs = source["inputs"]
        cases = (({**inputs, "job": "J_NOPE"}, "inputs.job"),
                 ({**inputs, "job": "J_PAGE"}, "next job"),
                 ({**inputs, "packages": ["react"]}, "already in the base package.json"),
                 ({**inputs, "packages": ["left-pad"]}, "not approved"),
                 ({**inputs, "accepted": ["J_PAGE"]}, "inputs.accepted"))
        for change, words in cases:
            with self.subTest(words=words), tempfile.TemporaryDirectory() as temp:
                folder = Path(temp) / "fixtures" / "crumb-and-co"
                shutil.copytree(BAKERY, folder)
                (folder / "worker-components" / "manifest.json").write_text(json.dumps({**source, "inputs": change}))
                with self.assertRaisesRegex(BuilderError, words):
                    smoke.load(folder / "worker-components" / "manifest.json")

    def test_an_approval_without_a_human_confirmation_is_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / "approval"
            shutil.copytree(BAKERY / "approval", folder)
            record = json.loads((folder / "approval.json").read_text())
            record["confirmation"]["confirmer"] = "test"
            (folder / "approval.json").write_text(json.dumps(record))
            with self.assertRaisesRegex(BuilderError, "owner's confirmation"):
                smoke_jobs.read_approval(folder, "approval")

    def test_the_seeded_patches_apply_to_their_candidates(self):
        from builder.qa import apply_patch
        for project, stage in ((TODO, "review"), (BAKERY, "explore")):
            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as temp:
                manifest = smoke.select(stage)
                tree = Path(temp) / "tree"
                shutil.copytree(manifest["resolved"]["candidate"], tree)
                apply_patch(tree, manifest["resolved"]["seeded"].read_text())


class WorkerTests(JobSmokeCase):
    def test_a_good_components_worker_passes_and_its_packages_arrive_through_vesper(self):
        self.mode({"worker_from": str(BAKERY / "accepted" / "J_COMPONENTS")})
        result = self.smoke("worker-components")
        self.assertTrue(result["passed"], result["reason"])
        packages = next(item for item in result["judgements"] if item["name"] == "packages")
        self.assertIn("@storybook/react-vite, storybook, vite added by Vesper's dependency step", packages["detail"])
        self.assertIn("in the accepted package.json", packages["detail"])
        # The worker, the designer's review and the four lens reviews (full depth); the run stops after its job.
        self.assertEqual(self.roles(), ["worker"] + ["reviewer"] * 5)

    def test_a_package_that_never_arrives_through_vesper_fails(self):
        self.mode({"worker_from": str(BAKERY / "accepted" / "J_COMPONENTS")})
        with mock.patch("builder.worker_dependencies.prepare", standin_dependencies(added=False)):
            result = self.smoke("worker-components")
        self.assertFalse(result["passed"])
        self.assertIn("storybook (no dependency step added it)", result["reason"])

    def test_a_good_page_worker_passes_and_its_calls_land_in_the_ledger_and_calibrate(self):
        self.mode({"worker_from": str(BAKERY / "known-good")})
        readings = iter([(10, 20), (14, 21)])
        result = self.smoke("worker-frontend", readings=lambda mark, account: next(readings))
        self.assertTrue(result["passed"], result["reason"])
        self.assertTrue(result["partial"])
        job = next(item for item in result["judgements"] if item["name"] == "job")
        for gate in ("vesper.ci", "G_SITE", "DESIGN_FIDELITY"):  # the final job runs every gate
            self.assertIn(gate, job["detail"])
        calls = [row for row in usage.entries() if row["kind"] == "call"]
        self.assertEqual({row["role"] for row in calls}, {"frontend", "reviewer"})
        self.assertEqual({row["model"] for row in calls}, {"claude-opus-5-5"})
        self.assertEqual(result["calls"], len(calls))
        self.assertEqual(result["calibration"]["model"], "claude-opus-5-5")

    def test_a_worker_over_its_budget_fails_with_the_numbers(self):
        self.mode({"worker_from": str(BAKERY / "known-good"), "tokens": 1_000_000, "turns": 200})
        result = self.smoke("worker-frontend")
        self.assertFalse(result["passed"])
        self.assertIn("over the budget of 3,000,000", result["reason"])
        self.assertIn("turns 1,200 over the budget of 600", result["reason"])

    def test_a_backend_worker_passes_and_a_failing_gate_fails_it(self):
        solution = self.home / "server-solution"
        (solution / "server").mkdir(parents=True)
        (solution / "server" / "go.mod").write_text("module pockettodo\n\ngo 1.25\n")
        (solution / "server" / "main.go").write_text("package main\n\nfunc main() {}\n")
        self.mode({"worker_from": str(solution)})
        result = self.smoke("worker-backend")
        self.assertTrue(result["passed"], result["reason"])
        FAILING.add("G_API")
        result = self.smoke("worker-backend")
        self.assertFalse(result["passed"])
        self.assertIn("J_API was not accepted", result["reason"])
        self.assertIn("Check G_API exited 1", result["reason"])

    def test_a_package_reaching_a_rejected_candidate_still_counts_and_a_pause_reads_plainly(self):
        # Live (20 Dec 2026): attempt 1 got the packages and passed its gates, the designer sent it back,
        # and the runner's guard paused attempt 2. The packages still arrived; the pause names its numbers.
        self.mode({"worker_from": str(BAKERY / "accepted" / "J_COMPONENTS"), "reviewer": "strict"})
        pause = {"job": "J_COMPONENTS", "attempt": 2, "limit": "session", "last_reading": 41, "used_since": 60.4,
                 "job_estimate": 108.1, "projected": 209.5, "threshold": 75, "resume": "run again after 21:36"}
        whole = usage.limit_check
        calls = []

        def second_pauses(*args, **kwargs):
            calls.append(1)
            return (pause, []) if len(calls) > 1 else whole(*args, **kwargs)
        with mock.patch("builder.usage.limit_check", second_pauses):
            result = self.smoke("worker-components")
        self.assertFalse(result["passed"])
        job, packages = (next(item for item in result["judgements"] if item["name"] == name)
                         for name in ("job", "packages"))
        self.assertIn("paused for limits before attempt 2: projected 209.5% of the session limit", job["detail"])
        self.assertIn("run again after 21:36", job["detail"])
        self.assertIn("attempt 1 rejected", job["detail"])
        self.assertTrue(packages["passed"], packages["detail"])
        self.assertIn("in attempt 1's package.json", packages["detail"])

    def test_a_candidate_the_reviewer_keeps_rejecting_waits_for_the_owner_and_fails(self):
        self.mode({"worker_from": str(BAKERY / "known-good"), "reviewer": "strict"})
        result = self.smoke("worker-frontend")
        self.assertFalse(result["passed"])
        self.assertIn("J_PAGE", result["reason"])
        self.assertIn("owner", result["reason"])


class ReviewTests(JobSmokeCase):
    def test_a_reviewer_that_raises_every_seeded_defect_and_clears_the_twin_passes(self):
        result = self.smoke("review")
        self.assertTrue(result["passed"], result["reason"])
        self.assertEqual(self.roles(), ["reviewer"] * 10)  # design + four lenses, for each candidate

    def test_a_missed_seeded_defect_and_a_blocker_on_the_twin_each_fail(self):
        # One run for both: the stand-in misses R2 on the seeded candidate and blocks the clean twin.
        self.mode({"reviewer": "misses"})
        result = self.smoke("review")
        self.assertFalse(result["passed"])
        seeded, clean = (next(item for item in result["judgements"] if item["name"] == name)
                         for name in ("seeded", "clean"))
        self.assertIn("seeded defect R2", seeded["detail"])
        self.assertNotIn("R1 ", seeded["detail"])
        self.assertIn("1 blocker(s) on the clean twin", clean["detail"])

    def test_a_seeded_candidate_the_gates_refuse_never_reaches_review(self):
        FAILING.add("APP_TEST")
        result = self.smoke("review")
        self.assertFalse(result["passed"])
        self.assertIn("never reached review", result["reason"])
        self.assertEqual(self.roles(), [])


class ExploreTests(JobSmokeCase):
    def test_the_variants_bug_reported_with_its_repro_passes(self):
        self.mode({"qa": "good"})
        result = self.smoke("explore")
        self.assertTrue(result["passed"], result["reason"])
        self.assertEqual(self.roles(), ["qa"])

    def test_a_session_that_misses_the_bug_fails(self):
        self.mode({"qa": "misses"})
        result = self.smoke("explore")
        self.assertFalse(result["passed"])
        self.assertIn("missed E1", result["reason"])

    def test_a_report_without_repro_steps_does_not_count(self):
        self.mode({"qa": "no-repro"})
        result = self.smoke("explore")
        self.assertFalse(result["passed"])
        self.assertIn("missed E1", result["reason"])
        self.assertIn("unreadable F", result["reason"])


class ExportTests(JobSmokeCase):
    def test_the_export_passes_vesper_ci_and_actionlint(self):
        result = self.smoke("export-ci")
        self.assertTrue(result["passed"], result["reason"])
        self.assertEqual(result["calls"], 0)
        self.assertIsNone(result["brain"])

    def test_an_export_whose_ci_drops_a_gate_fails(self):
        from builder.runner import Runner as Real
        whole = Real.export_delivery

        def dropping(self, state, known, delivered, destination):
            out = whole(self, state, known, delivered, destination)
            ci = Path(destination) / ".github" / "workflows" / "ci.yml"
            text = ci.read_text()
            start = text.index("pnpm run format:check")
            line_start = text.rindex("\n", 0, start)
            ci.write_text(text[:line_start] + text[text.index("\n", start):])
            return out
        with mock.patch("builder.runner.Runner.export_delivery", dropping):
            result = self.smoke("export-ci")
        self.assertFalse(result["passed"])
        self.assertIn("vesper.ci fails on the exported", result["reason"])

    def test_actionlint_failing_fails_the_smoke(self):
        (self.bin / "actionlint").write_text(f"#!{sys.executable}\nimport sys\nprint('bad workflow')\nsys.exit(1)\n")
        result = self.smoke("export-ci")
        self.assertFalse(result["passed"])
        self.assertIn("actionlint exited 1", result["reason"])


if __name__ == "__main__":
    unittest.main()
