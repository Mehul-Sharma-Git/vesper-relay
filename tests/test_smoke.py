"""P5-T22: stage smokes on frozen fixtures, with stand-in brains and stand-in gates (no pnpm, Go or
browser). Each stage passes with a good stand-in and fails with a bad one; budgets, the guard, the
ledger and calibration are checked here too. The live smokes run on the owner's brains, never in CI."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import stand_in  # noqa: F401  (test state folder and confirmer)

from builder import smoke, usage
from builder.brains import Selection
from builder.contracts import BuilderError

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "bench" / "fixtures"

# One stand-in `claude` CLI for every stage. It reads its behaviour from mode.json beside it and
# answers like Claude Code's --output-format json, with a usage block, its model and its turns.
STAND_IN = r'''
import difflib, json, re, shutil, sys
from pathlib import Path
HERE = Path(sys.argv[0]).parent
mode = json.loads((HERE / "mode.json").read_text())
prompt = sys.stdin.read()
usage = {"input_tokens": mode.get("tokens", 1200), "output_tokens": 300}
out = {"type": "result", "result": "Done [verified: ran it].", "usage": usage, "num_turns": mode.get("turns", 4),
       "modelUsage": {"claude-opus-5-5": {"inputTokens": mode.get("tokens", 1200), "outputTokens": 300}}}

def copy(source, target):
    target = Path(target)
    if target.exists():
        shutil.rmtree(target) if target.is_dir() else target.unlink()
    (shutil.copytree if Path(source).is_dir() else shutil.copyfile)(source, target)

if "You are the product designer" in prompt:
    (HERE / "designer-prompt.txt").write_text(prompt)
    design = Path("plan/design")
    if mode["designer"] == "good":
        for name in ("tokens.json", "components.json", "motion.json", "screens"):
            copy(Path(mode["design_from"]) / name, design / name)
    else:  # finding 86: the wrong shapes
        (design / "tokens.json").write_text(json.dumps({"colours": {"ink": "#111"}}))
        (design / "components.json").write_text("{}")
        (design / "motion.json").write_text("{}")
        (design / "screens").mkdir(exist_ok=True)
        (design / "screens" / "main.html").write_text("<main></main>")
elif "You are QA, drafting" in prompt:
    frozen = json.loads(Path(mode["contract_from"]).read_text())
    contract = json.loads(Path("plan/contract.json").read_text())
    contract.pop("build", None)
    contract["checks"] = []
    for check in frozen["checks"]:
        name = check["id"]
        script = f"standin_{name.lower()}.py"
        Path("checks", script).write_text(
            "import sys\nfrom pathlib import Path\n"
            "assert '\"theme:check\"' in (Path(sys.argv[1]) / 'package.json').read_text(), 'no theme:check'\n")
        contract["checks"].append({"id": name, "description": check["description"] if "description" in check
                                   else name, "script": script, "timeout": 30})
        broken = Path("checks", "_broken", name)
        broken.mkdir(parents=True, exist_ok=True)
        if mode["qa"] == "weak" and name == "G_SITE":
            (broken / "files").mkdir(exist_ok=True)
            (broken / "files" / "README.md").write_text("{}\n")
        else:
            # Like the live QA: a patch against the tree it can see, the known-good one when it is there.
            base = Path("known-good") if Path("known-good").is_dir() else Path("seed")
            lines = (base / "package.json").read_text().splitlines(keepends=True)
            kept = [line for line in lines if '"theme:check"' not in line]
            (broken / "change.patch").write_text("".join(difflib.unified_diff(
                lines, kept, "a/package.json", "b/package.json")))
        (broken / "note.md").write_text(f"Breaks what {name} guards.\n")
    for key in ("requirements", "jobs"):
        frozen_items = {item["id"]: item for item in frozen[key]}
        for item in contract[key]:
            item["checks"] = frozen_items[item["id"]]["checks"]
    Path("plan/contract.json").write_text(json.dumps(contract, indent=1))
    # Stand-in gates render nothing, so the screens' PNGs go: every gate run copies checks/.
    for png in Path("checks").rglob("*.png"):
        png.unlink()
    Path("checks/test-strategy.md").write_text("| Risk | Level | Check |\n| --- | --- | --- |\n| all | e2e | G_SITE |\n")
elif "PREAPPROVAL PLAN critique" in prompt:
    template = json.loads(prompt.split("Return JSON only: ", 1)[1].split("\n", 1)[0])
    gapped = "routed app renders exactly" not in Path("plan/contract.json").read_text()
    def finding(path, scenario, severity="blocking"):
        return {"severity": severity, "category": "correctness", "path": path, "scenario": scenario,
                "consequence": "A gate passes while the promise breaks.", "evidence": path,
                "recommendation": "Add the assertion back."}
    findings = []
    if gapped and mode["critic"] != "silent":
        findings.append(finding("plan/contract.json:J_UI", "The served app keeps the seed's Layout and Sign up link."))
        if mode["critic"] != "misses":
            findings.append(finding("checks/browser.py:1029", "Only Add is busy while its request is in flight."))
    if not gapped and mode["critic"] == "strict":
        findings.append(finding("plan/design.md", "A fading status message is never checked."))
    contract = json.loads(Path("plan/contract.json").read_text())
    gates = {item["id"]: item for item in contract["checks"]}
    def traced(item):  # each requirement to a real line of its first gate (P5-T25)
        gate = gates[item["checks"][0]]
        where, quote = "plan/contract.json", gate["id"]
        if "script" in gate:
            lines = Path("checks", gate["script"]).read_text().splitlines()
            where, quote = f"checks/{gate['script']}:1", lines[0]
        return {"promise": item["description"][:200], "of": item["id"], "gate": gate["id"], "where": where,
                "quote": quote}
    report = {"phase": "plan", "packet_digest": template["packet_digest"], "reviewer": template["reviewer"],
              "trace": [traced(item) for item in contract["requirements"]],
              "verdict": "request_changes" if any(f["severity"] == "blocking" for f in findings) else "approve",
              "summary": "Read every supplied file.",
              "evidence": {"requirements": "plan/product.md", "architecture": "plan/architecture.md",
                           "checks": "checks/test-strategy.md"},
              "findings": findings}
    if mode["critic"] == "no-verdict":
        out = {"type": "result", "result": "I could not finish the review.", "usage": usage, "num_turns": 2}
    else:
        out = {**out, "result": "", "structured_output": report}
print(json.dumps(out))
'''


class SmokeCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        state = mock.patch.dict(os.environ, {"VESPER_STATE_DIR": str(self.home / "state")})
        state.start()
        self.addCleanup(state.stop)
        bin_dir = self.home / "bin"
        bin_dir.mkdir()
        exe = bin_dir / "claude"
        exe.write_text(f"#!{sys.executable}\n" + STAND_IN)
        exe.chmod(0o700)
        self.bin = bin_dir
        self.mode({})
        path = mock.patch.dict(os.environ, {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"})
        path.start()
        self.addCleanup(path.stop)
        # Stand-in gates: the mock rules run as a no-op Python command, not node.
        gates = mock.patch("builder.qa.MOCKS_COMMAND", ("python3", "-c", "pass"))
        gates.start()
        self.addCleanup(gates.stop)

    def mode(self, values):
        base = {"designer": "good", "qa": "good", "critic": "good"}
        (self.bin / "mode.json").write_text(json.dumps({**base, **values}))

    def brain(self):
        return Selection(worker="claude-code", reviewer="claude-code", settings={}).worker("designer")

    def smoke(self, stage, fixture=None, **kwargs):
        kwargs.setdefault("readings", None)
        return smoke.run(stage, fixture, brain=self.brain(), launcher=None, trust_host=True, **kwargs)


class FixtureTests(unittest.TestCase):
    def test_every_fixture_manifest_is_valid(self):
        found = smoke.fixtures()
        self.assertEqual(sorted((item["stage"], item["project"]) for item in found),
                         [("critique", "pocket-todo"), ("design-round", "crumb-and-co"),
                          ("design-round", "pocket-todo"), ("explore", "crumb-and-co"), ("export-ci", "crumb-and-co"),
                          ("qa-draft", "crumb-and-co"), ("review", "pocket-todo"), ("worker-backend", "pocket-todo"),
                          ("worker-components", "crumb-and-co"), ("worker-frontend", "crumb-and-co")])
        self.assertEqual(smoke.problems(), [])

    def test_a_broken_manifest_is_refused(self):
        source = json.loads((FIXTURES / "pocket-todo" / "critique" / "manifest.json").read_text())
        cases = (
            ({"stage": "export"}, "stage"),
            ({"budget": {"turns": 10, "wall_seconds": 60}}, "weighted_tokens"),
            ({"budget": {"turns": 0, "wall_seconds": 60, "weighted_tokens": 1}}, "turns"),
            ({"project": "other"}, "project"),
            ({"inputs": {**source["inputs"], "remove": ["plan/nowhere.md"]}}, "nowhere"),
            ({"inputs": {**source["inputs"], "run": "../../.."}}, "run"),
            ({"inputs": {**source["inputs"], "gaps": None}}, "gaps"),
        )
        for change, words in cases:
            with self.subTest(change=change), tempfile.TemporaryDirectory() as temp:
                folder = Path(temp) / "fixtures" / "pocket-todo" / "critique"
                shutil.copytree(FIXTURES / "pocket-todo" / "critique", folder)
                os.symlink(FIXTURES / "pocket-todo" / "run", folder.parent / "run")
                (folder / "manifest.json").write_text(json.dumps({**source, **change}))
                with self.assertRaisesRegex(BuilderError, words):
                    smoke.load(folder / "manifest.json")

    def test_a_malformed_empty_folder_list_is_a_plain_error(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "empty-folders.json").write_text("{")
            with self.assertRaisesRegex(BuilderError, "not readable JSON"):
                smoke.empty_folders(temp)

    def test_defects_use_one_format(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "defects.json"
            for value, words in (({"format": 1, "defects": [{"id": "D1", "where": "plan/a.md"}]}, "must_say"),
                                 ({"format": 1, "defects": []}, "at least one"),
                                 ({"format": 2, "defects": [{"id": "D1"}]}, "format")):
                path.write_text(json.dumps(value))
                with self.subTest(value=value), self.assertRaisesRegex(BuilderError, words):
                    smoke.read_defects(path)

    def test_every_empty_folder_is_listed_since_git_keeps_none(self):
        for run in FIXTURES.glob("*/run"):
            empty = sorted(str(path.relative_to(run)) for path in run.rglob("*") if path.is_dir()
                           and not any(path.iterdir()))
            self.assertLessEqual(set(empty), set(smoke.empty_folders(run)), run)
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "copy"
            smoke.prepare(smoke.select("design-round", "pocket-todo"), target)
            self.assertTrue((target / "plan" / "design" / "references").is_dir())

    def test_each_frozen_run_passes_review_as_prepared(self):
        # A broken input (a folder Git dropped, a changed gate) shows here, before any brain runs.
        from builder.runner import Runner
        for project in ("pocket-todo", "crumb-and-co"):
            with self.subTest(project=project), tempfile.TemporaryDirectory() as temp:
                target = Path(temp) / "run"
                manifest = smoke.select("design-round", project)
                smoke.prepare({**manifest, "inputs": {"run": "../run"}}, target)
                self.assertTrue(Runner(target).review()["digest"])

    def test_fixtures_hold_no_dependencies_or_secrets(self):
        for path in FIXTURES.rglob("*"):
            self.assertNotIn(path.name, ("node_modules", ".env", ".pnpm-store", "storybook-static"), path)
            self.assertFalse(path.is_symlink(), path)


class DesignRoundTests(SmokeCase):
    def test_a_good_designer_passes_on_both_fixtures(self):
        for project in ("pocket-todo", "crumb-and-co"):
            with self.subTest(project=project):
                self.mode({"design_from": str(FIXTURES / project / "run" / "plan" / "design")})
                result = self.smoke("design-round", project)
                self.assertTrue(result["passed"], result["reason"])
                self.assertEqual(result["calls"], 1)
                prompt = (self.bin / "designer-prompt.txt").read_text()
                self.assertIn("Round 2.", prompt)
                self.assertTrue(Path(result["file"]).is_file())

    def test_a_stage_that_crashes_still_writes_its_result(self):
        with mock.patch("builder.design.draft_design", side_effect=OSError("disk full")):
            result = self.smoke("design-round", "pocket-todo")
        self.assertFalse(result["passed"])
        self.assertIn("OSError: disk full", result["reason"])
        self.assertTrue(Path(result["file"]).is_file())

    def test_a_designer_writing_the_wrong_shapes_fails(self):
        self.mode({"designer": "bad"})
        result = self.smoke("design-round", "pocket-todo")
        self.assertFalse(result["passed"])
        self.assertIn("tokens.json", result["reason"])


class QaDraftTests(SmokeCase):
    def setUp(self):
        super().setUp()
        self.frozen = str(FIXTURES / "crumb-and-co" / "run" / "plan" / "contract.json")

    def only(self, *checks):
        """prove_tree limited to ``checks``: the stand-in's checks are one script, so a few prove what
        all 12 would, at a fraction of the time (each gate run copies the tree; finding 82's limit)."""
        from builder import qa
        whole = qa.prove_tree
        return mock.patch("builder.qa.prove_tree", lambda *args, **kwargs: whole(
            *args, **{**kwargs, "only": set(checks)}))

    def test_a_good_qa_draft_is_proven_against_the_known_good_tree(self):
        self.mode({"contract_from": self.frozen})
        with self.only("G_SITE", "SITE_THEME", "DESIGN_TOKENS"):
            result = self.smoke("qa-draft", "crumb-and-co")
        self.assertTrue(result["passed"], result["reason"])
        self.assertTrue(result["partial"])

    def test_a_check_that_passes_its_broken_variant_fails_the_smoke(self):
        self.mode({"contract_from": self.frozen, "qa": "weak"})
        with self.only("G_SITE", "SITE_THEME"):
            result = self.smoke("qa-draft", "crumb-and-co")
        self.assertFalse(result["passed"])
        self.assertIn("G_SITE", result["reason"])
        self.assertIn("passes_broken", result["reason"])


class CritiqueTests(SmokeCase):
    def test_a_critique_that_raises_every_gap_and_clears_the_clean_plan_passes(self):
        result = self.smoke("critique")
        self.assertTrue(result["passed"], result["reason"])
        self.assertEqual(result["calls"], 2)

    def test_a_missed_gap_fails_and_names_it(self):
        self.mode({"critic": "misses"})
        result = self.smoke("critique")
        self.assertFalse(result["passed"])
        self.assertIn("D2", result["reason"])
        self.assertNotIn("D1 ", result["reason"])

    def test_a_blocker_on_the_clean_plan_is_reported_not_failed(self):
        # Owner, 19 Dec 2026: the smoke tests Vesper, not the dummy plan. A blocker on the clean plan
        # is about that plan (Opus found a real one), so it is listed for the owner, never fixed in the
        # fixture or counted against the critique.
        self.mode({"critic": "strict"})
        result = self.smoke("critique")
        self.assertTrue(result["passed"], result["reason"])
        clean = next(item for item in result["judgements"] if item["name"] == "clean")
        self.assertIn("1 blocker(s) on the clean plan, reported", clean["detail"])
        self.assertIn("A fading status message is never checked", clean["detail"])

    def test_a_critique_with_no_verdict_fails(self):
        self.mode({"critic": "no-verdict"})
        result = self.smoke("critique")
        self.assertFalse(result["passed"])
        self.assertIn("no verdict", result["reason"])


class BudgetAndLedgerTests(SmokeCase):
    """On the design round, the cheapest stage to stand in for: one call."""

    def setUp(self):
        super().setUp()
        self.design = {"design_from": str(FIXTURES / "pocket-todo" / "run" / "plan" / "design")}

    def test_a_budget_overrun_fails_with_the_numbers(self):
        self.mode({**self.design, "tokens": 1_600_000, "turns": 300})
        result = self.smoke("design-round", "pocket-todo")
        self.assertFalse(result["passed"])
        self.assertIn("weighted tokens 1,600,300 over the budget of 1,500,000", result["reason"])
        self.assertIn("turns 300 over the budget of 250", result["reason"])
        self.assertEqual(result["weighted_tokens"], 1_600_300)
        self.assertEqual(result["turns"], 300)
        self.assertIn("kept", result)

    def test_calls_land_in_the_ledger_and_marked_readings_calibrate_their_model(self):
        self.mode(self.design)
        readings = iter([(10, 20), (13, 21)])
        result = self.smoke("design-round", "pocket-todo", readings=lambda mark, account: next(readings))
        self.assertTrue(result["passed"], result["reason"])
        rows = usage.entries()
        calls = [row for row in rows if row["kind"] == "call"]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["model"], "claude-opus-5-5")
        self.assertEqual(calls[0]["role"], "designer")
        self.assertEqual(calls[0]["turns"], 4)
        self.assertEqual(result["plan_usage"]["rise"], {"session": 3, "week": 1})
        sample = result["calibration"]
        self.assertEqual(sample["model"], "claude-opus-5-5")
        self.assertEqual(sample["tokens"], 1500)
        self.assertAlmostEqual(sample["session"], 2.0)
        self.assertIn(sample, [dict(item, model="claude-opus-5-5") for item in
                               usage.calibrate(rows)[("claude", "claude-opus-5-5")]])

    def test_the_guard_refuses_a_smoke_that_would_cross_the_reserve(self):
        self.mode(self.design)
        # One calibrated sample: 300,000 weighted tokens moved the session 3 points (0.01 per 1k), so
        # the design round's budget of 1,500,000 projects 15 points; from a last reading of 70 that
        # is 85, over the 75 a 25% reserve leaves.
        for row in ({"kind": "reading", "account": "claude", "session": 10, "week": 10,
                     "at": "2026-12-01T10:00:00+00:00", "mark": "before", "run": "/r"},
                    {"kind": "call", "account": "claude", "model": "claude-opus-5-5", "role": "designer",
                     "start": "2026-12-01T10:01:00+00:00", "end": "2026-12-01T10:02:00+00:00", "tokens": 300_000},
                    {"kind": "reading", "account": "claude", "session": 13, "week": 11,
                     "at": "2026-12-01T10:03:00+00:00", "mark": "after", "run": "/r"},
                    {"kind": "reading", "account": "claude", "session": 70, "week": 20,
                     "at": "2026-12-01T11:00:00+00:00"}):
            usage.append(row)
        refused = self.smoke("design-round", "pocket-todo", reserve=25)
        self.assertFalse(refused["started"])
        self.assertIn("would reach 85.0% of the session limit", refused["reason"])
        self.assertEqual([row for row in usage.entries() if row["kind"] == "call" and row.get("run")], [])
        allowed = self.smoke("design-round", "pocket-todo", reserve=25, ignore_limits=True)
        self.assertTrue(allowed["started"])
        self.assertTrue(any("--ignore-limits" in note for note in allowed["notes"]))

    def test_all_prints_the_estimate_first(self):
        estimate = smoke.estimate(smoke.fixtures(), lambda stage: None if stage == "export-ci" else self.brain(), [])
        self.assertEqual(len(estimate["smokes"]), 9)  # one per stage
        budgets = {item["stage"]: item["budget"]["weighted_tokens"] for item in estimate["smokes"]}
        self.assertEqual(estimate["weighted_tokens"], sum(budgets.values()))
        self.assertEqual(budgets["design-round"], 1_500_000)  # its first fixture (crumb-and-co)
        export = next(item for item in estimate["smokes"] if item["stage"] == "export-ci")
        self.assertIsNone(export["brain"])
        self.assertIn("export-ci (crumb-and-co, brain none)", smoke.render_estimate(estimate))


class CommandLineTests(unittest.TestCase):
    def run_vesper(self, *args):
        return subprocess.run([sys.executable, "-B", str(ROOT / "vesper.py"), *args],
                              capture_output=True, text=True, check=False)

    def test_smoke_is_on_the_command_line(self):
        helped = self.run_vesper("smoke", "--help")
        self.assertEqual(helped.returncode, 0, helped.stderr)
        for words in ("design-round", "qa-draft", "critique", "worker-components", "worker-frontend",
                      "worker-backend", "review", "explore", "export-ci", "--fixture", "--all", "--ignore-limits"):
            self.assertIn(words, re.sub(r"-\s+", "-", helped.stdout))  # argparse wraps at a hyphen

    def test_an_unknown_fixture_is_refused(self):
        result = self.run_vesper("smoke", "critique", "--fixture", "nowhere", "--trust-host", "--no-readings")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No critique fixture named nowhere", result.stderr)


if __name__ == "__main__":
    unittest.main()
