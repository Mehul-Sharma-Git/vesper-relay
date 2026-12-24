"""P5-T25 (finding 111): a plan critique traces each promise to the gate line that asserts it.

Four live critiques read a promise and the name of its gate and missed that no line checked it. Every
new critique now carries a trace; Vesper checks it against the packet's files and refuses one that
leaves out a requirement, cites a check, file or line the packet lacks, quotes text that is not there,
or says no gate checks a promise without a blocking finding on it. Recorded receipts are not held to it."""
import json
import re
import unittest
from unittest import mock

import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
import test_planning

from builder import planning
from builder.brains import ADAPTERS, Brain
from builder.contracts import BuilderError, review_bundle

GATE = """import sys

def main(path):
    first = read(path)
    assert first.status == 409, "a stale write is refused"
    assert first.body == "conflict"  # and says so

main(sys.argv[1])
"""
LINT = ["sh", "-c", "cd app && eslint \"src/**\" --max-warnings 0"]


class Base(unittest.TestCase):
    setUp = test_planning.PlanningTests.setUp
    full = test_planning.PlanningTests.full
    write = test_planning.PlanningTests.write
    report = test_planning.PlanningTests.report

    def plan(self):
        """R (stale writes, gate G, a script) and R2 (lint, a command), beside job J."""
        (self.root / "checks" / "gate.py").write_text(GATE)
        (self.root / "checks" / "test-strategy.md").write_text("G checks that a stale write is refused.\n")
        path = self.root / "plan" / "contract.json"
        contract = json.loads(path.read_text())
        contract["requirements"].append({"id": "R2", "description": "The code is lint clean", "checks": ["G_LINT"]})
        contract["checks"].append({"id": "G_LINT", "command": LINT, "timeout": 60})
        contract["jobs"][0]["checks"].append("G_LINT")
        path.write_text(json.dumps(contract, indent=2))
        self.full()

    def entry(self, **change):
        return {"promise": "A stale write is refused with 409", "of": "R", "gate": "G", "where": "checks/gate.py:5",
                "quote": 'assert first.status == 409, "a stale write is refused"', **change}

    def lint(self, **change):
        return {"promise": "The code is lint clean", "of": "R2", "gate": "G_LINT", "where": "plan/contract.json",
                "quote": "eslint \"src/**\" --max-warnings 0", **change}

    def none(self, **change):
        return self.entry(gate="none", where="", quote="", **change)

    def gap(self, **change):
        return {"severity": "blocking", "category": "correctness", "path": "checks/gate.py",
                "scenario": "Gate adequacy: R's refused write is never read back, so a server that stores it passes",
                "consequence": "A lost write", "evidence": "checks/gate.py:5", "recommendation": "Read it back.", **change}

    def critique(self, trace, findings=()):
        report = self.report("request_changes" if findings else "approve")
        return {**report, "trace": trace, "findings": list(findings)}

    def checked(self, trace, findings=()):
        contract, bundle = review_bundle(self.root, include_critique=False)
        planning.check_trace(self.critique(trace, findings), contract, bundle, self.root)

    def refused(self, message, trace, findings=()):
        with self.assertRaisesRegex(BuilderError, message):
            self.checked(trace, findings)


class TraceTests(Base):
    def setUp(self):
        test_planning.PlanningTests.setUp(self)
        self.plan()

    def test_a_trace_that_holds_is_accepted(self):
        self.checked([self.entry(), self.lint()])

    def test_the_match_is_lenient_about_space_a_line_either_way_ranges_and_cuts(self):
        for change in ({"where": "checks/gate.py:4"}, {"where": "checks/gate.py:6"}, {"where": "checks/gate.py:4-6"},
                       {"where": "gate.py:5"}, {"where": "./checks/gate.py:5"}, {"where": "checks/gate.py:L5"},
                       {"quote": "assert   first.status ==\n 409"}, {"quote": "assert first.status ... is refused"},
                       {"of": "R: reject stale writes"}, {"of": "R, J"}):
            with self.subTest(change=change):
                self.checked([self.entry(**change), self.lint()])
        for change in ({"where": "plan/contract.json:G_LINT"}, {"quote": "G_LINT"},
                       {"quote": '"command": ["sh","-c","cd app'}, {"quote": "sh -c cd app && eslint"}):
            with self.subTest(change=change):
                self.checked([self.entry(), self.lint(**change)])

    def test_a_missing_or_malformed_trace_is_refused(self):
        for trace in (None, [], {}, "R: G"):
            with self.subTest(trace=trace):
                self.refused("needs a trace", trace)
        for entry in ("R", {}, self.entry(promise=""), self.entry(of=None), self.entry(gate=5)):
            with self.subTest(entry=entry):
                self.refused("entry 3 needs promise, of and gate", [self.entry(), self.lint(), entry])

    def test_a_trace_that_leaves_out_a_requirement_is_refused(self):
        self.refused("no entry for R2", [self.entry()])
        self.refused("no entry for R$", [self.lint()])  # R2 does not name R

    def test_a_check_the_contract_lacks_is_refused(self):
        self.refused("G_OTHER, which is no check in the contract", [self.entry(gate="G_OTHER"), self.lint()])
        self.refused("G_OTHER, which is no check", [self.entry(gate="G, G_OTHER"), self.lint()])
        self.refused("entry 1 .*names no check", [self.entry(gate=" ; "), self.lint()])

    def test_a_file_or_line_the_packet_lacks_is_refused(self):
        for where, message in (("checks/other.py:5", "does not hold"), ("checks/gate.py:50", "which has 8 lines"),
                               ("checks/gate.py:0", "cites line 0"), ("checks/gate.py", "without a line"),
                               ("", "cites no file"), ("../../etc/passwd:1", "does not hold"),
                               ("checks/../plan/product.md:1", "does not hold"), ("seed/none.ts:1", "does not hold")):
            with self.subTest(where=where):
                self.refused(message, [self.entry(where=where), self.lint()])

    def test_a_quote_that_is_not_on_its_line_is_refused(self):
        for change in ({"where": "checks/gate.py:1"}, {"quote": "assert first.status == 200"}, {"quote": ""},
                       {"quote": "..."}, {"quote": None}):
            with self.subTest(change=change):
                self.refused("quotes text that is not on", [self.entry(**change), self.lint()])
        self.refused("not in the entry of G_LINT", [self.entry(), self.lint(quote="pnpm run lint")])

    def test_a_place_or_quote_that_is_not_text_is_refused(self):
        # Review round 1 on #146: a command is a list in the contract, so a list is a likely quote; it crashed.
        for change in ({"quote": LINT}, {"quote": 5}, {"quote": {}}, {"where": ["plan/contract.json"]}, {"where": 5}):
            with self.subTest(change=change):
                self.refused("entry 2 .* where and quote must be text", [self.entry(), self.lint(**change)])

    def test_a_quote_too_short_to_tell_its_line_is_refused(self):
        self.refused("entry 1 .*quotes too little", [self.entry(quote="a"), self.lint()])
        self.refused("entry 2 .*quotes too little", [self.entry(), self.lint(quote="e s")])
        self.checked([self.entry(quote="409,"), self.lint(quote="lint")])

    def test_an_entry_cites_one_place(self):
        for where in ("checks/gate.py:5, checks/gate.py:6", "checks/gate.py:5; gate.py:6", "checks/gate.py:5, 6"):
            with self.subTest(where=where):
                self.refused("more than one place", [self.entry(where=where), self.lint()])

    def test_an_absurd_line_number_is_refused(self):
        for where in ("checks/gate.py:" + "9" * 5000, "checks/gate.py:5-" + "9" * 5000):
            with self.subTest(where=where[:20]):
                with self.assertRaises(BuilderError) as caught:
                    self.checked([self.entry(where=where), self.lint()])
                self.assertLess(len(str(caught.exception)), 1000)

    def test_what_the_plan_says_of_a_gate_is_no_assertion(self):
        for change in ({"where": "checks/test-strategy.md:1", "quote": "a stale write is refused"},
                       {"where": "plan/product.md:1", "quote": "Restore the existing"},
                       {"where": "plan/contract.json", "quote": "G"}):
            with self.subTest(change=change):
                self.refused("describes the gates", [self.entry(**change), self.lint()])

    def test_accepted_needs_no_line(self):
        self.checked([self.entry(gate="accepted", where="", quote=""), self.lint()])

    def test_none_needs_a_blocking_gate_adequacy_finding_that_names_it(self):
        trace = [self.none(), self.lint()]
        self.checked(trace, [self.gap()])
        self.checked(trace, [self.gap(scenario="The GATE-ADEQUACY of R fails", category="other")])
        self.checked(trace, [self.gap(path="plan/contract.json:R", scenario="Gate adequacy: nothing reads it back")])
        self.checked([self.entry(), self.lint(), self.none(of="J")], [self.gap(path="plan/contract.json:J")])
        for of in ("plan/architecture.md:3", "plan/architecture.md"):  # a promise only a plan file makes
            self.checked([self.entry(), self.lint(), self.none(of=of)], [self.gap(path="plan/architecture.md:9")])
        for findings in ((), (self.gap(severity="advisory"), self.gap(scenario="R is hard to use")),
                         (self.gap(scenario="R is never read back"),),
                         (self.gap(scenario="Gate adequacy: R2 is never read back"),)):
            with self.subTest(findings=findings):
                self.refused("no blocking finding names it", trace, findings)

    def test_every_problem_is_named_up_to_ten(self):
        with self.assertRaises(BuilderError) as caught:
            self.checked([self.entry(gate="G_OTHER"), *[self.entry(quote="absent")] * 12])
        for words in ("no entry for R2", "entry 1 (R: A stale write", "entry 2 ", "and 4 more"):
            self.assertIn(words, str(caught.exception))


class CritiqueTests(Base):
    """`review-plan` itself: where the trace is asked for, checked and not checked."""

    def spent(self):
        path = self.runner.control / "plan-critique-attempts.json"
        return sum(json.loads(path.read_text()).values()) if path.exists() else 0

    def attest(self, report):
        return planning.review_plan(self.runner, report=report, external_attested=True)

    def test_an_attested_report_is_checked_before_the_confirmation_and_a_refused_one_spends_nothing(self):
        self.plan()
        good = self.critique([self.entry(), self.lint()])
        without = {key: value for key, value in good.items() if key != "trace"}
        for message, report in (("needs a trace", without), ("does not hold", {**good, "trace": [self.entry()]}),
                                ("exceeds the size limit", {**good, "summary": "x" * 256_001})):
            with self.subTest(message=message), mock.patch("builder.approvals.confirm") as confirm:
                with self.assertRaisesRegex(BuilderError, message):
                    self.attest(report)
                confirm.assert_not_called()
                self.assertEqual(self.spent(), 0)
        self.assertEqual(self.attest(good)["status"], "reviewed")
        self.assertEqual(self.spent(), 1)

    def test_a_recorded_receipt_without_a_trace_still_attaches(self):
        self.plan()
        self.attest(self.critique([self.entry(), self.lint()]))
        path = self.runner.control / "plan-critique.json"
        receipt = json.loads(path.read_text())
        del receipt["report"]["trace"]
        path.write_text(json.dumps(receipt))
        _, bundle = review_bundle(self.root)
        self.assertNotIn("trace", bundle["plan_critique"]["report"])

    def launched(self, trace):
        self.plan()
        template = self.critique(trace)
        seen = {}

        def fake_run(command, *, cwd, input_text, env, log, timeout, **_):
            seen["prompt"] = input_text
            seen["schema"] = json.loads((cwd / "review.schema.json").read_text())
            report = {**template, "reviewer": re.search(r'"reviewer": "(reviewer-[0-9a-f]+)"', input_text).group(1)}
            log.write_text(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "",
                                       "structured_output": report}))
            return 0

        with mock.patch("builder.brains.base.shutil.which", return_value="/usr/local/bin/claude"), \
                mock.patch("builder.process.run_process", fake_run):
            try:
                result = planning.review_plan(self.runner, brain=Brain("claude-code", ADAPTERS["claude-code"]),
                                              trust_host=True)
            except BuilderError as exc:
                result = str(exc)
        return result, seen

    def test_a_launched_critique_is_told_how_to_trace_and_its_trace_is_checked(self):
        result, seen = self.launched([self.entry(), self.lint()])
        self.assertEqual(result["status"], "reviewed")
        for words in ("Trace every promise to the gate code", "fails when the promise is broken", "never assertions",
                      "At most 56 entries", '"gate": "check id, accepted or none"', "gate adequacy"):
            self.assertIn(words, seen["prompt"])
        trace = seen["schema"]["properties"]["trace"]
        self.assertIn("trace", seen["schema"]["required"])
        self.assertEqual((trace["maxItems"], trace["items"]["properties"]["quote"]["maxLength"]), (56, 200))
        self.assertEqual(sorted(trace["items"]["required"]), ["gate", "of", "promise", "quote", "where"])

    def test_a_launched_critique_with_a_bad_trace_is_spent_and_its_reply_kept(self):
        result, _ = self.launched([self.entry(quote="absent"), self.lint()])
        self.assertIn("quotes text that is not on checks/gate.py:5", result)
        self.assertIn("The rejected reply is kept in", result)
        self.assertEqual(self.spent(), 1)
        self.assertFalse((self.runner.control / "plan-critique.json").exists())

    def test_a_launched_critique_with_a_list_as_its_quote_keeps_its_reply(self):
        result, _ = self.launched([self.entry(), self.lint(quote=LINT)])
        self.assertIn("where and quote must be text", result)
        self.assertIn("The rejected reply is kept in", result)

    def test_the_entry_cap_follows_the_requirements_and_never_falls_below_them(self):
        limits = [planning.trace_limit({"requirements": [{}] * count}) for count in (0, 1, 8, 40, 200)]
        self.assertEqual(limits, [40, 48, 104, 160, 200])

    def test_the_prompt_does_not_name_the_fixtures_gaps(self):
        note = planning.trace_note({"requirements": []}).casefold()
        for word in ("served app", "seed chrome", "layout", "sign up", "followcolorscheme", "busy", "in flight",
                     "double click", "pending"):
            self.assertNotIn(word, note)


if __name__ == "__main__":
    unittest.main()
