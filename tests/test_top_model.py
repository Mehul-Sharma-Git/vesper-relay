"""P4-T12: every brain runs the top model of its AI unless it names a model.

The vendor's model name lives in the adapter (``top_model``), never in the core. A brain with no
model runs, is logged and is projected under that model; a brain that names one keeps it."""
import json
import re
import sys
import unittest
from pathlib import Path

import stand_in  # noqa: F401
import test_guard_estimates
import test_scheduling
import test_setup_doctor
import test_usage

from builder import usage
from builder.brains import ADAPTERS, CHOICE, Selection, brain, resolve

ROOT = Path(__file__).resolve().parents[1]
CLAUDE = ADAPTERS["claude-code"]
TOP = CLAUDE.top_model


class TopModelTests(unittest.TestCase):
    def test_every_adapter_that_accepts_a_model_declares_its_top_model(self):
        for adapter in ADAPTERS.values():
            if adapter.capabilities.model_select:
                self.assertTrue(isinstance(adapter.top_model, str) and CHOICE.fullmatch(adapter.top_model),
                                adapter.name)

    def test_a_brain_with_no_model_runs_its_adapters_top_model(self):
        self.assertEqual(resolve("claude-code", {}).model, TOP)
        self.assertEqual(resolve("strong", {"brains.strong.use": "codex"}).model, ADAPTERS["codex"].top_model)
        self.assertEqual(brain("strong", "gemini-cli").model, ADAPTERS["gemini-cli"].top_model)

    def test_codex_defaults_to_its_fast_everyday_model_and_says_so(self):
        # Owner, 5 Dec 2026: Codex runs a step below its top model (gpt-6.2-astra) by default.
        from builder.doctor import model_text
        from builder.sheets import brain_line
        from builder.wizard import model_comment
        codex = ADAPTERS["codex"]
        self.assertEqual(codex.top_model, "gpt-6.2-sol")
        self.assertEqual(resolve("codex", {}).model, "gpt-6.2-sol")
        chosen = resolve("reviewer", {"brains.reviewer.use": "codex"})
        self.assertEqual(model_text(chosen, {}), "gpt-6.2-sol (the fast everyday model, the default)")
        self.assertEqual(brain_line(chosen, "[roles] reviewer"),
                         "brain: reviewer (codex, gpt-6.2-sol, the fast everyday model)")
        self.assertIn("the default: the fast everyday model of codex", model_comment("codex"))
        self.assertEqual(CLAUDE.default_label, "the top model")

    def test_a_brain_that_names_a_model_keeps_it(self):
        settings = {"brains.strong.use": "claude-code", "brains.strong.model": "sonnet"}
        self.assertEqual(resolve("strong", settings).model, "sonnet")
        self.assertEqual(Selection(worker="strong", settings=settings).worker("backend").model, "sonnet")

    def test_no_vendor_model_name_in_the_core(self):
        names = [adapter.top_model for adapter in ADAPTERS.values() if adapter.top_model]
        adapters = {ROOT / "builder" / "brains" / name for name in ("claude_code.py", "codex.py", "gemini_cli.py")}
        core = [ROOT / "vesper.py", ROOT / "build_local.py",
                *(path for path in (ROOT / "builder").rglob("*.py") if path not in adapters)]
        for path in core:
            text = path.read_text(encoding="utf-8")
            for name in names:
                self.assertIsNone(re.search(rf"\b{re.escape(name)}\b", text), f"{name} in {path}")


class ProjectionTests(unittest.TestCase):
    def test_a_brain_with_no_model_is_projected_under_the_top_model_at_the_accounts_maximum(self):
        # Every sample on the account is Sonnet's or under the None key: the top model is uncalibrated.
        rows = test_guard_estimates.history((0.40, 0.42, 0.44, 0.46, 0.48), "claude-sonnet-5-5")
        rows += test_guard_estimates.history((0.5, 0.7), None, offset=1000)
        rows.append({"kind": "reading", "account": "claude", "session": 10, "week": 30,
                     "at": test_usage.at(2000)})
        chosen = resolve("claude-code", {})
        job = test_guard_estimates.CONTRACT["jobs"][0]
        projection, notes = usage.project_attempt({"team": {}, "planning": {"depth": "skip"}}, job, rows,
                                                  brains=lambda role: chosen)
        # A worker call and a review, 10k weighted tokens each, at the highest rate (0.7).
        self.assertAlmostEqual(projection["claude"]["session"], 2 * 10 * 0.7)
        self.assertTrue(any(TOP in note and "marked readings" in note for note in notes), notes)
        result = usage.estimate(test_guard_estimates.CONTRACT, {"team": {}, "planning": {"depth": "skip"}}, rows,
                                brains=lambda role: chosen)
        self.assertIn(TOP, result["accounts"]["claude"]["model_note"])

    def test_a_calibrated_top_model_uses_its_own_rates(self):
        rows = test_guard_estimates.history((0.40, 0.42, 0.44, 0.46, 0.48), TOP)
        rows += test_guard_estimates.history((2.0,), None, offset=1000)
        chosen = resolve("claude-code", {})
        projection, notes = usage.project_attempt({"team": {}, "planning": {"depth": "skip"}},
                                                  test_guard_estimates.CONTRACT["jobs"][0], rows,
                                                  brains=lambda role: chosen)
        self.assertLess(projection["claude"]["session"], 2 * 10 * 0.5)
        self.assertEqual(notes, [])


ARGV_WORKER = test_scheduling.WORKER + "\n(home / 'argv.json').write_text(json.dumps(sys.argv[1:]))\n"


class RunTests(unittest.TestCase):
    """A one-brain config ([brains.strong] use = "claude-code", no model) on the scheduling fixture."""
    setUp = test_scheduling.SchedulingTests.setUp
    control = test_scheduling.SchedulingTests.control
    calls = test_scheduling.SchedulingTests.calls

    def run_with(self, selection):
        (self.root / "bin" / "claude").write_text(f"#!{sys.executable}\n" + ARGV_WORKER)
        return self.runner.run(selection, trust_host=True)

    def model_flag(self):
        argv = json.loads((self.root / "argv.json").read_text())
        return argv[argv.index("--model") + 1] if "--model" in argv else None

    def test_a_one_brain_config_runs_the_top_model_and_records_it(self):
        result = self.run_with(Selection())
        self.assertEqual(result["status"], "complete")
        self.assertEqual(self.calls(), ["J1", "J2"])
        self.assertEqual(self.model_flag(), TOP)
        attempts = self.runner.state()["attempts"]
        self.assertEqual([(item["adapter"], item["model"]) for item in attempts], [("claude-code", TOP)] * 2)
        calls = [row for row in usage.entries() if row["kind"] == "call" and row.get("run")
                 and row["run"] == str(self.runner.root)]
        self.assertEqual({row["model"] for row in calls}, {TOP})

    def test_a_brain_that_names_a_model_runs_that_model(self):
        settings = {"brains.strong.use": "claude-code", "brains.strong.model": "sonnet"}
        result = self.run_with(Selection(worker="strong", settings=settings))
        self.assertEqual(result["status"], "complete")
        self.assertEqual(self.model_flag(), "sonnet")
        self.assertEqual({item["model"] for item in self.runner.state()["attempts"]}, {"sonnet"})

    def test_the_plan_sheet_shows_each_jobs_brain_and_model(self):
        sheet = self.runner.review_sheet()
        for job in ("J1", "J2"):
            block = sheet[sheet.index(f"  {job} ("):]
            self.assertIn(f"brain: strong (claude-code, {TOP}, the top model)", block.split("\n  J")[0])


class DoctorAndSetupTests(test_setup_doctor.Machine):
    vesper = test_setup_doctor.DoctorCommandTests.vesper
    wizard = test_setup_doctor.WizardTests.wizard
    output = test_setup_doctor.WizardTests.output

    def checks(self, *args, code):
        report = json.loads(self.vesper("doctor", "--json", *args, code=code).stdout)
        return {item["check"]: item for item in report["checks"]}

    def test_doctor_says_which_model_each_brain_runs_and_fails_when_the_cli_refuses_it(self):
        self.docker()
        self.secret_file(CLAUDE_CODE_OAUTH_TOKEN="sk-test")
        self.write_config(test_setup_doctor.ONE_BRAIN.replace(
            '[roles]', '[brains.fast]\nuse = "claude-code"\nmodel = "sonnet"\n\n[roles]'))
        self.cli("claude-code")
        checks = self.checks(code=0)
        self.assertEqual(checks["brain strong: dry call"]["status"], "ok")
        self.assertIn(f"{TOP} (the top model, the default)", checks["brain strong: dry call"]["detail"])
        self.assertIn("sonnet", checks["brain fast: dry call"]["detail"])
        self.assertNotIn("top model", checks["brain fast: dry call"]["detail"])
        self.assertIn(TOP, self.checks("--no-call", code=0)["brain strong: dry call"]["detail"])
        self.cli("claude-code", refuse=TOP)
        checks = self.checks(code=1)
        failed = checks["brain strong: dry call"]
        self.assertEqual(failed["status"], "fail")
        self.assertIn("unknown model", failed["detail"])
        self.assertIn(TOP, failed["fix"])
        self.assertEqual(checks["brain fast: dry call"]["status"], "ok")

    def test_setup_shows_the_top_model_as_each_brains_default(self):
        self.docker()
        self.cli("claude-code")
        self.assertEqual(self.wizard("", "", "", "sk-pasted", "30"), 0, self.output())
        self.assertIn(f"{TOP} (the top model of claude-code)", self.output())
        self.assertIn(f'# model = "{TOP}"', self.config.read_text())


if __name__ == "__main__":
    unittest.main()
