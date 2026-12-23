"""P5-T11: `vesper continue` does the run's next safe step, or names whose step is next and stops."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
import test_design
import test_exploratory
import test_limit_pause
import test_planning
import test_planning_writers

from builder import design, planning, qa, steps
from builder.brains import Selection
from builder.contracts import BuilderError, fingerprint, inventory
from builder.pause import LimitReached, inputs_of, round_folder

LIMIT = {"reason": "limit_hit", "account": "claude", "limit": "session", "at": "2026-12-23T08:00:00+00:00",
         "resets_at": "2026-12-23T11:00:00+00:00", "message": "It stopped on the claude session limit"}


class Steps:
    """`continue` on ``self.runner``, with the AI calls replaced by recorders."""

    def advance(self, **options):
        with self.runner.lock():
            return steps.advance(self.runner, Selection(worker="claude-code", settings={}), lambda: (None, True),
                                 **options)

    def next(self, **options):
        return steps.next_step(self.runner, **options)

    def whose(self, whose, step, **options):
        found = self.next(**options)
        self.assertEqual((found["whose"], found["step"]), (whose, step), found)
        return found

    def stops(self, whose, step, **options):
        """Nothing is done, however often it runs, and nothing in the run changes."""
        before = self.files()
        for _ in range(2):
            result = self.advance(**options)
            self.assertIsNone(result["did"])
            self.assertEqual((result["next"]["whose"], result["next"]["step"]), (whose, step), result)
        self.assertEqual(self.files(), before)
        return result["next"]

    def files(self):
        return {name: inventory(self.root / name) for name in ("plan", "checks", "seed")}

    def fake(self, module, name, effect):
        calls = []

        def stand_in_call(*args, **kwargs):
            calls.append(kwargs)
            return effect(*args, **kwargs)
        patcher = mock.patch.object(module, name, stand_in_call)
        patcher.start()
        self.addCleanup(patcher.stop)
        return calls

    def critique(self, verdict="approve"):
        """A `review-plan` stand-in: a real receipt, from a report supplied as an operator would."""
        real = planning.review_plan

        def effect(runner, **_):
            return real(runner, report=self.report(verdict), external_attested=True)
        return self.fake(planning, "review_plan", effect)

    def text(self, found):
        return "\n".join([found["say"], *found["commands"]])


class PlanStepTests(unittest.TestCase, Steps):
    setUp = test_planning.PlanningTests.setUp
    full = test_planning.PlanningTests.full
    focused = test_planning.PlanningTests.focused
    write = test_planning.PlanningTests.write
    report = test_planning.PlanningTests.report

    def contract(self, change):
        path = self.root / "plan/contract.json"
        data = json.loads(path.read_text())
        change(data)
        path.write_text(json.dumps(data))

    def test_a_missing_plan_file_is_the_planners_step(self):
        (self.root / "plan/architecture.md").unlink()
        found = self.stops("planner", "write-plan")
        self.assertIn("plan/architecture.md", found["say"])
        self.assertIn("plan/planning.json", found["say"])

    def test_a_plan_review_refuses_goes_back_to_the_planner_with_the_reason(self):
        data = self.focused()
        data.pop("risks")
        self.write(data)
        self.assertIn("risks", self.stops("planner", "revise-plan")["say"])

    def test_a_missing_estimate_names_the_command_that_gives_it(self):
        data = self.focused()
        data.pop("estimate")
        self.write(data)
        self.assertTrue(any(" estimate" in line for line in self.stops("planner", "revise-plan")["commands"]))

    def open_decision(self, **changes):
        data = self.focused()
        data["decisions"] = [{"id": "database", "record": "open", "jobs": ["J"], "recommended": "SQLite",
                              "alternatives": ["Postgres: a server to run"], "packages": [], **changes}]
        self.write(data)

    def test_a_malformed_decision_is_the_planners_before_the_owner_is_asked(self):
        # Review round 6 of PR #142: an id of 1 ended in a TypeError, and another bad field was put to the owner.
        for changes, reason in (({"id": 1}, "needs an id"), ({"id": None}, "needs an id"), ({"record": 7}, "record is"),
                                ({"alternatives": 3}, "alternatives"), ({"jobs": ["NOPE"]}, "NOPE")):
            with self.subTest(changes=changes):
                self.open_decision(**changes)
                self.assertIn(reason, self.stops("planner", "revise-plan")["say"])

    def test_an_open_decision_a_job_waits_for_is_the_owners(self):
        self.open_decision()
        found = self.stops("owner", "decisions")
        for words in ("database", "SQLite", "Postgres"):
            self.assertIn(words, found["say"])

    def test_no_checks_yet_is_a_qa_round_done_once(self):
        test_planning.narrow(self.root)
        (self.root / "checks/gate.py").unlink()
        calls = self.fake(qa, "draft_checks", lambda *a, **k: {"changed": [], "next": "QA changed nothing"})
        self.whose("vesper", "draft-checks")
        result = self.advance()
        self.assertIn("draft-checks", result["did"])
        self.assertEqual((result["next"]["whose"], result["next"]["step"]), ("planner", "checks"))
        self.stops("planner", "checks")
        self.assertEqual(len(calls), 1)

    def test_a_requirement_or_job_without_a_check_is_named(self):
        test_planning.narrow(self.root)
        self.contract(lambda data: data["jobs"][0].update(checks=[]))
        self.assertIn("J", self.whose("vesper", "draft-checks")["say"])
        self.contract(lambda data: (data["jobs"][0].update(checks=["G"]), data["requirements"][0].update(checks=["X"])))
        self.assertIn("X", self.whose("vesper", "draft-checks")["say"])

    def test_a_malformed_check_list_is_the_planners_with_reviews_reason(self):
        # Review round 3 of PR #142: `review` refuses these files with a reason; `continue` ended in a TypeError.
        test_planning.narrow(self.root)
        path = self.root / "plan/contract.json"
        good = path.read_text()
        for change in (lambda data: data["requirements"][0].update(checks=[{"id": "G"}]),
                       lambda data: data["jobs"][0].update(checks=[["G"]]),
                       lambda data: data["checks"][0].update(id=["G"])):
            path.write_text(good)
            self.contract(change)
            with self.subTest(contract=path.read_text()):
                self.assertIn("Invalid", self.stops("planner", "revise-plan")["say"])

    def test_no_malformed_value_in_the_contract_or_the_decisions_ends_in_a_traceback(self):
        self.open_decision()
        with self.subTest(file="planning.json"):
            self.sweep("planning.json", ("version", "impact", "decisions"))
        test_planning.narrow(self.root)
        self.sweep("contract.json")

    def sweep(self, name, tops=None):
        """`continue` still names a step with any one value of the plan's file replaced by one of another shape."""
        def spots(value, path=()):
            yield path
            for key, item in (value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list)
                              else ()):
                yield from spots(item, (*path, key))
        path = self.root / "plan" / name
        good = path.read_text()
        for spot in spots(json.loads(good)):
            if tops and spot and spot[0] not in tops:
                continue
            for bad in (None, "x", [{}], {"x": []}):
                data = {"value": json.loads(good)}
                *above, last = ("value", *spot)
                parent = data
                for key in above:
                    parent = parent[key]
                parent[last] = bad
                path.write_text(json.dumps(data["value"]))
                with self.subTest(spot=spot, bad=bad):
                    self.assertIn(self.next()["whose"], ("vesper", "planner", "owner"))
        path.write_text(good)

    def test_skip_depth_is_reviewed_once_then_waits_for_the_approval(self):
        test_planning.narrow(self.root)
        self.whose("vesper", "review")
        result = self.advance()
        self.assertIn("Reviewed the plan", result["did"])
        found = self.stops("owner", "approve")
        self.assertIn(f"approve --digest {self.runner.review()['digest']}", self.text(found))
        self.assertFalse(self.runner.state_file.exists())
        # A changed plan is reviewed again.
        (self.root / "plan/design.md").write_text("Another design.")
        self.whose("vesper", "review")

    def test_focused_depth_proves_the_checks_then_has_the_plan_critiqued_then_waits(self):
        self.focused()
        calls = self.critique()
        self.assertIn("Reviewed", self.advance()["did"])
        result = self.advance()
        self.assertIn("prove-checks", result["did"])
        self.assertTrue((self.root / ".builder" / qa.RECORD).is_file())
        self.assertEqual(result["next"]["step"], "review-plan")
        self.assertIn("review-plan", self.advance(ignore_limits=True)["did"])
        self.assertTrue(calls[0]["ignore_limits"])
        self.stops("owner", "approve")
        self.assertEqual(len(calls), 1)

    def test_a_check_that_passes_against_its_broken_variant_is_the_planners(self):
        self.focused()
        broken = self.root / "checks" / qa.BROKEN / "G" / "files"
        broken.mkdir(parents=True)
        (broken / "server.py").write_text("BROKEN = 1\n")
        self.critique()
        self.advance()
        self.advance()
        self.assertIn("G", self.stops("planner", "revise-checks")["say"])

    def test_a_broken_variant_of_no_check_is_the_planners(self):
        # Review round 4 of PR #142: `review` passes it and prove-checks refuses it, at every continue.
        self.focused()
        stray = self.root / "checks" / qa.BROKEN / "NOPE"
        stray.mkdir(parents=True)
        (stray / "note.md").write_text("What it breaks")
        self.advance()
        self.assertIn("NOPE", self.stops("planner", "revise-checks")["say"])

    # Notes of the reserve guard ----------------------------------------------------------------------

    def test_each_rounds_and_the_critiques_limit_notes_are_in_the_result(self):
        # Review round 4 of PR #142: the owner's override notes each limit it would cross (00-context.md).
        self.focused()
        script = self.root / "checks/gate.py"
        text = script.read_text()
        script.unlink()

        def draft(*args, **kwargs):
            script.write_text(text)
            return {"changed": ["checks/gate.py"], "next": "", "limit_notes": ["over the 75% your reserve leaves"]}
        self.fake(qa, "draft_checks", draft)
        self.assertEqual(self.advance(ignore_limits=True)["limit_notes"], ["over the 75% your reserve leaves"])
        self.assertNotIn("limit_notes", self.advance())  # review has none
        self.advance()
        real = planning.review_plan
        self.fake(planning, "review_plan", lambda runner, **_: {
            **real(runner, report=self.report(), external_attested=True), "limit_notes": ["may reach the limit"]})
        result = self.advance()
        self.assertIn("review-plan", result["did"])
        self.assertEqual(result["limit_notes"], ["may reach the limit"])

    def test_a_critiques_blockers_name_both_ways_on(self):
        self.focused()
        self.critique("request_changes")
        for _ in range(3):
            self.advance()
        found = self.stops("planner", "revise-for-critique")
        text = self.text(found)
        for words in ("F1", "plan/architecture.md", "Specify the stable request identity", "revise", "owner",
                      "decide F1 --fix", "decide F1 --accept-risk --reason"):
            self.assertIn(words, text)
        with self.runner.lock():
            self.runner.decide("F1", fix=True)
        self.assertNotIn("--accept-risk", self.text(self.stops("planner", "revise-for-critique")))

    def test_a_blocker_the_owner_accepted_leads_to_the_approval(self):
        self.focused()
        self.critique("request_changes")
        for _ in range(3):
            self.advance()
        with self.runner.lock():
            self.runner.decide("F1", accept=True, reason="One device only")
        self.stops("owner", "approve")

    def test_three_spent_critiques_need_a_changed_plan(self):
        self.focused()
        self.critique()
        self.advance()
        self.advance()
        packet = self.runner.review()["packet_digest"]
        (self.root / ".builder/plan-critique-attempts.json").write_text(json.dumps({packet: 3}))
        # Review round 6 of PR #142: a supplied report is refused here too, so it is never offered as a way on.
        found = self.stops("planner", "critique-spent")
        self.assertIn("Revise the plan", found["say"])
        self.assertNotIn("--report", self.text(found))
        with self.assertRaisesRegex(BuilderError, "limit reached"), self.runner.lock():
            planning.review_plan(self.runner, report=self.report(), external_attested=True)
        (self.root / "plan/design.md").write_text("Another design.")
        self.whose("vesper", "review")

    def test_a_receipt_that_cannot_be_used_is_critiqued_again(self):
        self.focused()
        self.critique()
        for _ in range(3):
            self.advance()
        path = self.root / ".builder/plan-critique.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "reviewer_revision": "older"}))
        self.whose("vesper", "review-plan")
        # Without a proof the checks are proven first, and the receipt does not stop that (round 7 of PR #142).
        (self.root / ".builder" / qa.RECORD).unlink()
        self.assertIn("prove-checks: passed", self.advance()["did"])
        self.whose("vesper", "review-plan")

    def test_a_repair_is_the_owners_repair_run(self):
        test_planning.narrow(self.root)
        self.advance()
        real = steps.review_bundle

        def with_repair(*args, **kwargs):
            contract, bundle = real(*args, **kwargs)
            return contract, {**bundle, "repair": {}}
        with mock.patch.object(steps, "review_bundle", with_repair):
            steps.remember(self.runner, reviewed=qa.packet_digest(with_repair(self.root)[1]))
            self.assertIn("repair-run --digest", self.text(self.next()))

    # Limits and kept rounds -------------------------------------------------------------------------

    def test_a_plan_limit_pauses_and_the_same_step_is_next(self):
        test_planning.narrow(self.root)
        (self.root / "checks/gate.py").unlink()

        def stop(*args, **kwargs):
            raise LimitReached(LIMIT)
        self.fake(qa, "draft_checks", stop)
        result = self.advance()
        self.assertEqual(result["paused"], LIMIT)
        self.assertIn("limit", result["did"])
        self.assertEqual(result["next"]["step"], "draft-checks")

    def kept(self, role, inputs):
        folder = round_folder(self.runner, role)
        (folder / "workspace").mkdir(parents=True)
        (folder / "round.json").write_text(json.dumps({"role": role, "inputs": inputs, "reason": "limit"}))

    def test_a_kept_qa_round_resumes_with_the_note_it_started_with(self):
        good = Path(self.temp.name).resolve() / "good"
        good.mkdir()
        (good / "server.py").write_text("VERSION = 2\n")
        test_planning.narrow(self.root)
        self.runner.control.mkdir()
        self.kept("qa", inputs_of(self.runner, ("plan", "checks", "seed")) + ":" + fingerprint(inventory(good))
                  + ":" + sha256(b"Cover retries").hexdigest())
        # A round whose note this run does not know is never dropped by guessing: the planner repeats it.
        self.assertIn("draft-checks", self.text(self.stops("planner", "resume-round")))
        steps.remember_round(self.runner, "qa", task=" Cover retries ", timeout=700, known_good=good)
        calls = self.fake(qa, "draft_checks", lambda *a, **k: {"changed": ["checks/gate.py"], "next": ""})
        self.assertIn("kept", self.whose("vesper", "draft-checks")["say"])
        self.advance()
        self.assertEqual((calls[0]["task"].strip(), calls[0]["timeout"], Path(calls[0]["known_good"])),
                         ("Cover retries", 700, good))

    def test_a_round_whose_files_vespers_checks_keep_refusing_is_resumed_once_then_the_planners(self):
        test_planning.narrow(self.root)
        self.runner.control.mkdir()
        self.kept("qa", inputs_of(self.runner, ("plan", "checks", "seed")))
        path = round_folder(self.runner, "qa") / "round.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "reason": "checks", "problems": "G has no script"}))
        stops = [LimitReached({**LIMIT, "reason": "reserve"}), BuilderError("the brain is not installed"),
                 BuilderError("the files were refused again")]

        def stop(*args, **kwargs):
            if len(stops) == 1:  # the call ran, so the round is kept anew
                path.write_text(json.dumps({**json.loads(path.read_text()), "at": "later"}))
            raise stops.pop(0)
        self.fake(qa, "draft_checks", stop)
        self.assertIn("paused", self.advance())
        for _ in range(2):  # neither the guard's pause nor a brain that never started was the one resume
            self.whose("vesper", "draft-checks")
            with self.assertRaises(BuilderError):
                self.advance()
        found = self.stops("planner", "round-refused")
        self.assertIn("G has no script", found["say"])
        self.assertIn("draft-checks", self.text(found))
        path.write_text(json.dumps({**json.loads(path.read_text()), "reason": "limit"}))
        self.whose("vesper", "draft-checks")  # a limit is no refusal

    def test_the_kept_round_inputs_are_the_ones_the_writers_use(self):
        # The formulas live in draft_design and draft_checks; `continue` must compute the same ones.
        test_planning_writers.own_state(self)
        test_planning.narrow(self.root)
        seen = {}

        class Stop(Exception):
            pass

        def look(runner, role, inputs):
            seen[role] = inputs
            raise Stop
        brain = Selection(worker="claude-code", settings={}).worker("qa")
        good = Path(self.temp.name) / "good"
        good.mkdir()
        for task in (None, "", "  a note "):
            for known_good in (None, good):
                with mock.patch("builder.pause.kept_round", look):
                    for call, options in ((qa.draft_checks, {"known_good": known_good}), (design.draft_design, {})):
                        with self.assertRaises(Stop):
                            call(self.runner, brain, None, True, task=task, guard=False, **options)
                self.assertEqual(steps.round_inputs(self.runner, "qa", {"task": task, "known_good": known_good}),
                                 seen["qa"])
                self.assertEqual(steps.round_inputs(self.runner, "designer", {"task": task}), seen["designer"])

    def test_a_round_the_guard_did_not_start_keeps_the_kept_rounds_options(self):
        self.runner.control.mkdir()
        steps.remember_round(self.runner, "qa", task="First note", timeout=700)
        for reason, task in (("reserve", "First note"), ("limit_hit", "Second note")):
            with self.assertRaises(LimitReached), steps.round_started(self.runner, "qa", task="Second note"):
                if reason == "limit_hit":
                    self.kept("qa", "its inputs")
                raise LimitReached({**LIMIT, "reason": reason})
            self.assertEqual(steps.round_options(self.runner, "qa")["task"], task)

    def test_options_vesper_refuses_are_never_remembered(self):
        # Review round 5 of PR #142: a refused --timeout stayed, so every continue failed on it, and a kept
        # round's note was lost.
        test_planning_writers.own_state(self)
        test_planning.narrow(self.root)
        brain = Selection(worker="claude-code", settings={}).worker("qa")

        def refused():
            for call, role, options in ((qa.draft_checks, "qa", {"timeout": 3600}),
                                        (qa.draft_checks, "qa", {"known_good": self.root / "seed"}),
                                        (design.draft_design, "designer", {"timeout": 3600})):
                with self.subTest(role=role, options=options):
                    before = steps.memory(self.runner).get("rounds")
                    with self.assertRaises(BuilderError), steps.round_started(self.runner, role, **options):
                        call(self.runner, brain, None, True, guard=False, **options)
                    self.assertEqual(steps.memory(self.runner).get("rounds"), before)
        refused()
        steps.remember_round(self.runner, "qa", task="Cover retries", timeout=700)
        self.kept("qa", inputs_of(self.runner, ("plan", "checks", "seed")) + ":" + sha256(b"Cover retries").hexdigest())
        refused()
        self.whose("vesper", "draft-checks")

    def test_a_round_kept_over_an_older_plan_is_not_resumed(self):
        test_planning.narrow(self.root)
        self.runner.control.mkdir()
        self.kept("qa", "another-plan:note")
        self.whose("vesper", "review")

    def test_a_torn_memory_file_is_read_as_empty(self):
        test_planning.narrow(self.root)
        self.advance()
        (self.root / ".builder" / steps.FILE).write_text("{torn")
        self.whose("vesper", "review")


class DesignStepTests(test_design.Base, Steps):
    """A build with a frontend job: sketches, the owner's pick, the planner's note, then QA."""

    def sketches(self, chosen=False):
        test_design.write_design(self.root, skip=() if chosen else ("design/screens",))
        if not chosen:
            path = self.root / "plan/design.json"
            path.write_text(json.dumps({key: value for key, value in test_design.DESIGN.items()
                                        if key not in ("chosen", "reason")}))

    def test_the_first_design_round_is_vespers_and_runs_once_on_a_plan(self):
        calls = self.fake(design, "draft_design", lambda *a, **k: {"changed": [], "next": ""})
        self.whose("vesper", "draft-design")
        self.assertIn("draft-design", self.advance()["did"])
        self.stops("planner", "design-note")
        self.assertEqual(len(calls), 1)

    def test_drawn_sketches_wait_for_the_owners_pick(self):
        def draw(*args, **kwargs):
            self.sketches()
            return {"changed": ["plan/design.json"], "next": ""}
        self.fake(design, "draft_design", draw)
        found = self.advance()["next"]
        self.assertEqual((found["whose"], found["step"]), ("owner", "pick-design"))
        text = self.text(self.stops("owner", "pick-design"))
        for words in ("Ledger", "Timeline", "draft-design --task"):
            self.assertIn(words, text)

    def test_directions_without_folders_are_still_named_for_the_pick(self):
        self.sketches()
        shutil.rmtree(self.root / "plan/design/directions")
        with mock.patch.object(design, "sketch_round", return_value=False):
            say = self.whose("owner", "pick-design")["say"]
        for item in test_design.DESIGN["directions"]:
            self.assertIn(item["name"], say)
        # A list that names none is the planner's, never an empty question to the owner (round 8 of PR #142).
        for text in ("{", "{}", '{"directions": [{}]}', '{"directions": [{"name": 3}]}'):
            (self.root / "plan/design.json").write_text(text)
            with self.subTest(text=text), mock.patch.object(design, "sketch_round", return_value=False):
                self.assertIn("names no direction", self.whose("planner", "design-note")["say"])

    def test_a_pick_with_the_design_unfinished_is_the_planners_note(self):
        self.sketches(chosen=True)
        (self.root / "plan/design/motion.json").unlink()
        found = self.stops("planner", "design-note")
        self.assertIn("motion.json", found["say"])
        self.assertIn("draft-design --task", self.text(found))

    def test_a_finished_design_without_its_gates_goes_to_qa(self):
        self.sketches(chosen=True)
        self.assertIn("DESIGN_", self.whose("vesper", "draft-checks")["say"])


class RunStepTests(test_exploratory.Base, Steps):
    def test_an_approved_run_goes_on_with_run_and_explores_frontend_candidates(self):
        self.approve()
        calls = self.fake(type(self.runner), "run", lambda runner, *a, **k: runner.status())
        self.whose("vesper", "run")
        self.assertIn("run", self.advance(ignore_limits=True)["did"])
        self.assertTrue(calls[0]["explore"])
        self.assertTrue(calls[0]["ignore_limits"])

    def test_a_run_the_guard_paused_says_so(self):
        self.approve()
        pause = {**LIMIT, "resume": "run again after 11:00", "projected": 80, "threshold": 75}
        pause.pop("message")
        self.fake(type(self.runner), "run", lambda runner, *a, **k: {**runner.status(), "status": "paused_for_limits",
                                                                     "pause": pause})
        result = self.advance()
        self.assertEqual(result["paused"], pause)
        self.assertIn("run again after 11:00", result["did"])

    def test_the_limit_notes_of_run_and_explore_are_in_the_result(self):
        self.approve()
        pause = {**LIMIT}
        for more in ({}, {"status": "paused_for_limits", "pause": pause}):
            with mock.patch.object(type(self.runner), "run", lambda runner, *a, _more=more, **k: {
                    **runner.status(), "limit_notes": ["J may reach the limit"], **_more}):
                self.assertEqual(self.advance(ignore_limits=True)["limit_notes"], ["J may reach the limit"])
        self.submit()
        self.stand_in(test_exploratory.spec([]))
        with mock.patch("builder.pause.guard", return_value=["explore may reach the limit"]):
            result = self.advance()
        self.assertIn("explore", result["did"])
        self.assertEqual(result["limit_notes"], ["explore may reach the limit"])

    def test_a_manual_attempt_is_the_assistants_to_submit(self):
        self.approve()
        attempt = self.runner.prepare()
        found = self.stops("assistant", "submit")
        self.assertIn(f"submit {attempt['id']}", self.text(found))
        self.assertIn(attempt["workspace"], found["say"])

    def test_a_candidate_is_explored_once_then_reviewed(self):
        self.approve()
        self.submit()
        self.stand_in(test_exploratory.spec([]))
        self.whose("vesper", "explore")
        self.assertIn("explor", self.advance()["did"])
        self.whose("vesper", "review-candidate")
        result = self.advance()
        self.assertIn("accepted", result["did"])
        self.assertEqual(self.runner.status()["status"], "complete")
        self.assertEqual(result["next"]["step"], "export")

    def test_an_exploratory_session_that_failed_does_not_run_again(self):
        self.approve()
        self.submit()
        self.stand_in({}, script="import sys\nsys.exit(1)\n")
        self.advance()
        self.whose("vesper", "review-candidate")
        steps.remember(self.runner, explored=None)  # a session `run` started and lost counts too
        self.whose("vesper", "review-candidate")

    def test_a_finding_that_waits_is_the_owners_decision(self):
        self.approve()
        self.submit()
        self.review([{"severity": "advisory", "category": "security", "path": "server.py", "line": 1,
                      "scenario": "s", "consequence": "c", "evidence": "e", "recommendation": "Check the token",
                      "repro": "1. Send it."}])
        found = self.stops("owner", "decide")
        text = self.text(found)
        for words in ("F1", "Check the token", "decide F1 --fix", "decide F1 --accept-risk --reason"):
            self.assertIn(words, text)

    def test_a_blocked_job_is_the_owners_retry(self):
        self.approve()
        with mock.patch.object(type(self.runner), "status", return_value={"status": "blocked", "next_job": "J"}):
            self.assertIn("retry --reason", self.text(self.whose("owner", "retry")))

    def complete(self):
        self.approve()
        self.submit()
        self.review()
        self.assertEqual(self.runner.status()["status"], "complete")

    def test_a_finished_build_is_exported_only_where_the_owner_said_and_once(self):
        self.complete()
        found = self.stops("owner", "export")
        self.assertIn("--to DIR", self.text(found))
        target = Path(self.temp.name) / "delivered"
        result = self.advance(to=target)
        self.assertIn(str(target), result["did"])
        self.assertTrue((target / "server.py").is_file())
        self.assertEqual(result["next"]["whose"], "nobody")
        self.stops("nobody", "done", to=target)
        self.stops("nobody", "done")
        shutil.rmtree(target)
        self.stops("owner", "export")


class PausedRunTests(test_limit_pause.LimitRunBase, Steps):
    def setUp(self):
        super().setUp()
        self.stand_ins()

    def test_a_paused_run_resumes_its_kept_call_and_a_git_run_ends_at_the_owners_apply(self):
        self.runner = self.approved()
        self.switch("limit-worker")
        first = self.advance()
        self.assertEqual(first["paused"]["reason"], "limit_hit")
        self.assertEqual(first["next"]["step"], "run")
        attempt = self.runner.state()["active"]["id"]
        # Still ahead of the reset (set here: the stand-in's "3:45pm" depends on the clock): nothing is launched.
        state = self.runner.state()
        state["active"]["paused"]["pause"]["resets_at"] = (datetime.now(UTC) + timedelta(hours=1)).isoformat()
        self.runner.save(state)
        calls = len(self.calls())
        self.assertIn("paused", self.advance())
        self.assertEqual(len(self.calls()), calls)
        (self.root / "limit-worker").unlink(missing_ok=True)
        with mock.patch("builder.pause.not_yet", return_value=False):
            result = self.advance(ignore_limits=True)
        while result["next"]["whose"] == "vesper":
            result = self.advance(ignore_limits=True)
        self.assertEqual(self.runner.state()["attempts"][0]["id"], attempt)
        found = result["next"]
        self.assertEqual((found["whose"], found["step"]), ("owner", "apply"), result)
        self.assertIn("--to is for a new app", self.next(to=self.root / "out")["say"])
        with mock.patch("builder.git_bridge.change", side_effect=BuilderError("Verified snapshot has no Git file changes")):
            self.whose("nobody", "done")
        digest = found["commands"][-1].split()[-1]
        command = lambda *args, **more: self.cli("--project", self.runner.root, *args, **more)
        command("apply", "--digest", digest)
        self.assertEqual(self.next()["whose"], "nobody")


class CommandTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        config = self.root / "config.toml"
        config.write_text('[sandbox]\nbackend = "none"\n')
        self.env = {**os.environ, "HOME": str(self.root), "VESPER_STATE_DIR": str(self.root / "state"),
                    "VESPER_CONFIG": str(config)}

    def vesper(self, *args, code=0):
        done = subprocess.run([sys.executable, "-B", str(ROOT / "vesper.py"), *map(str, args)], env=self.env,
                              capture_output=True, text=True, check=False, cwd=self.root)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout

    def test_a_run_just_started_is_the_planners_and_says_what_to_write(self):
        project = json.loads(self.vesper("start", "--mode", "build", "--idea", "A list"))["project"]
        for _ in range(2):
            said = self.vesper("--project", project, "continue")
            self.assertNotIn("Did:", said)
            self.assertIn("Next (the planner's", said)
            for name in ("product.md", "architecture.md", "planning.json", "contract.json"):
                self.assertIn(name, said)
        found = json.loads(self.vesper("--project", project, "continue", "--json"))
        self.assertEqual((found["did"], found["next"]["whose"]), ([], "planner"))
        self.vesper("continue", code=2)  # it needs --project

    def test_a_seeded_run_just_started_is_the_planners_too(self):
        started = self.vesper("start", "--mode", "build", "--seed", "vite-app", "--idea", "A list")
        self.assertIn("Next (the planner's", self.vesper("--project", json.loads(started)["project"], "continue"))


class WaitTests(unittest.TestCase, Steps):
    setUp = test_planning.PlanningTests.setUp

    def test_wait_sleeps_out_the_limit_and_resumes_the_same_step_then_tells_the_owner(self):
        import vesper
        test_planning.narrow(self.root)
        (self.root / "checks/gate.py").unlink()
        turns = []

        def draft(*args, **kwargs):
            turns.append(kwargs)
            if len(turns) == 1:
                raise LimitReached(LIMIT)
            (self.root / "checks/gate.py").write_text("assert True")
            return {"changed": ["checks/gate.py"], "next": "", "limit_notes": ["draft-checks may reach the limit"]}
        self.fake(qa, "draft_checks", draft)
        waited, told = [], []
        argv = ["vesper", "--project", str(self.root), "continue", "--wait", "--brain", "claude-code", "--trust-host"]
        config = Path(self.temp.name) / "config.toml"
        config.write_text("")
        with mock.patch.dict(os.environ, {"VESPER_CONFIG": str(config)}), mock.patch.object(sys, "argv", argv), \
                mock.patch("builder.pause.wait_for", waited.append), mock.patch("builder.pause.notify", told.append), \
                mock.patch("builtins.print") as printed:
            self.assertEqual(vesper.main(), 0)
            self.assertEqual((waited, len(turns), told), ([LIMIT], 2, []))  # the next step is Vesper's own
            self.assertEqual(vesper.main(), 0)
        self.assertEqual(len(told), 1)  # reviewed: the approval is the owner's
        said = "\n".join(str(call.args[0]) for call in printed.call_args_list if call.args)
        self.assertIn("Next (the owner's)", said)
        self.assertIn("Limit: draft-checks may reach the limit", said)

    def test_a_step_that_fails_after_others_still_says_what_was_done(self):
        import vesper
        test_planning.narrow(self.root)
        done = [{"did": "run paused: limit", "limit_notes": ["J may reach the limit"], "paused": LIMIT, "next": {}}]

        def advance(*args, **kwargs):
            if done:
                return done.pop()
            raise BuilderError("the brain is gone")
        config = Path(self.temp.name) / "config.toml"
        config.write_text("")
        argv = ["vesper", "--project", str(self.root), "continue", "--wait", "--brain", "claude-code", "--trust-host"]
        with mock.patch.dict(os.environ, {"VESPER_CONFIG": str(config)}), mock.patch.object(sys, "argv", argv), \
                mock.patch.object(steps, "advance", advance), mock.patch("builder.pause.wait_for"), \
                mock.patch("builtins.print") as printed:
            self.assertEqual(vesper.main(), 2)
        said = "\n".join(str(call.args[0]) for call in printed.call_args_list if call.args)
        self.assertIn("Did: run paused: limit\nLimit: J may reach the limit", said)

    def test_json_output_has_the_limit_notes_too(self):
        import vesper
        test_planning.narrow(self.root)
        (self.root / "checks/gate.py").unlink()
        self.fake(qa, "draft_checks", lambda *a, **k: {"changed": [], "next": "", "limit_notes": ["may reach the limit"]})
        config = Path(self.temp.name) / "config.toml"
        config.write_text("")
        argv = ["vesper", "--project", str(self.root), "continue", "--json", "--brain", "claude-code", "--trust-host"]
        for notes in (["may reach the limit"], []):  # the second call's next step is the planner's: nothing ran
            with mock.patch.dict(os.environ, {"VESPER_CONFIG": str(config)}), mock.patch.object(sys, "argv", argv), \
                    mock.patch("builtins.print") as printed:
                self.assertEqual(vesper.main(), 0)
            self.assertEqual(json.loads(printed.call_args.args[0])["limit_notes"], notes)


if __name__ == "__main__":
    unittest.main()
