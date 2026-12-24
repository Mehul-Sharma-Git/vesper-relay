"""P3-T5: the exploratory QA session.

After a frontend job's candidate passes its gates (focused and full depth), QA explores a
throwaway copy of it: empty input, very long text, emoji, double clicks, the back button, a slow
network, two tabs and keyboard only (with Playwright inside the sandbox). QA writes
exploratory.md with each bug's repro steps; its findings enter the backlog (P2-T7) with category
and severity, under P2-T7's rule (a blocker, or a security or data finding, waits for the owner once
the candidate's review finishes); a bug that matters comes with a proposed check the owner adds with
add-check (P2-T6), never automatically. `run --explore` counts the session against the reserve."""
import json
import os
import subprocess
import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
import test_agent_foundation
import test_planning

from builder import decisions, exploratory, review_gate, usage, worker_dependencies
from builder.brains import Selection
from builder.contracts import BuilderError, fingerprint
from builder.planning import review_plan
from builder.process import run_process
from builder.sandbox import Sandbox

FIXTURE = ROOT / "docs" / "plan" / "fixtures" / "pocket-todo"
SOLUTION = ("server.py", "index.html", "app.js", "styles.css")


def probes(text="Tried it; nothing wrong."):
    return dict.fromkeys(exploratory.PROBES, text)


def finding(**changes):
    item = {"severity": "advisory", "category": "correctness", "probe": "emoji", "path": "Add todo form",
            "scenario": "A todo titled with a family emoji", "consequence": "The title is cut in the list",
            "evidence": "The list shows a broken glyph after reload",
            "recommendation": "Count user-perceived characters, not code points",
            "repro": "1. Open the app. 2. Type the family emoji as a todo title. 3. Press Enter. 4. Reload."}
    item.update(changes)
    return item


def spec(findings=(), proposed=None, markdown="# Exploratory session\n\n## F1\nRepro: 1. Open the app.\n",
         touch_app=False, bad_bytes=False, raw_json=None, **report):
    data = {"summary": "Explored the add-todo journey.", "probes": probes(), "findings": list(findings)}
    data.update(report)
    return {"report": data, "markdown": markdown, "proposed": proposed or {}, "touch_app": touch_app,
            "bad_bytes": bad_bytes, "raw_json": raw_json}


# A stand-in `claude` CLI that plays the three roles it is launched as: the worker ships
# server.py with a note-shaped section (kept from the reviewer, P3-T1b); QA (its folder has report/) writes the report spec.json asks
# for; the reviewer approves. It logs each role it played.
STAND_IN = r'''
import json, sys
from pathlib import Path
HERE = Path(sys.argv[0]).parent
prompt = sys.stdin.read()
role = 'reviewer' if Path('review.json').is_file() else 'qa' if Path('report').is_dir() else 'worker'
with open(HERE / 'roles.txt', 'a') as seen:
    seen.write(role + '\n')
if role == 'worker':
    Path('server.py').write_text('VERSION = 2\n')
    print(json.dumps({'type': 'result', 'result': %(note)r + '\n## Summary\nShipped [verified: wrote it].'}))
elif role == 'qa':
    spec = json.loads((HERE / 'spec.json').read_text())
    (HERE / 'brief.md').write_text(prompt)
    (HERE / 'layout.txt').write_text(' '.join(sorted(path.name for path in Path('.').iterdir())))
    Path('report/exploratory.md').write_text(spec['markdown'])
    raw = spec.get('raw_json')
    Path('report/exploratory.json').write_text(json.dumps(spec['report']) if raw is None else raw)
    for name, text in spec['proposed'].items():
        Path('report/proposed-checks').mkdir(exist_ok=True)
        Path('report/proposed-checks', name).write_text(text)
    if spec.get('bad_bytes'):
        Path('report/exploratory.md').write_bytes(b'# Report\n\xff\n')
    if spec['touch_app']:
        Path('app/server.py').write_text('changed by QA')
    print(json.dumps({'type': 'result', 'result': 'Explored [verified: ran the journeys].'}))
else:
    packet = json.loads(Path('review.json').read_text())
    report = {key: packet[key] for key in ('attempt_id', 'base_digest', 'candidate_digest')}
    report.update(verdict='approve', summary='Checked.', findings=[],
                  evidence=dict.fromkeys(%(areas)r, 'Read the diff.'))
    print(json.dumps({'type': 'result', 'result': json.dumps(report)}))
''' % {"note": test_agent_foundation.NOTE, "areas": review_gate.AREAS}


class Base(unittest.TestCase):
    setUp = test_planning.PlanningTests.setUp
    full = test_planning.PlanningTests.full
    focused = test_planning.PlanningTests.focused
    write = test_planning.PlanningTests.write
    report = test_planning.PlanningTests.report

    def stand_in(self, data, script=STAND_IN):
        bin_dir = Path(self.temp.name) / "bin"
        bin_dir.mkdir(exist_ok=True)
        exe = bin_dir / "claude"
        exe.write_text(f"#!{sys.executable}\n" + script)
        exe.chmod(0o700)
        (bin_dir / "spec.json").write_text(json.dumps(data))
        patcher = mock.patch.dict(os.environ, {"PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]})
        patcher.start()
        self.addCleanup(patcher.stop)
        return bin_dir

    def approve(self, depth="focused", role="frontend", paths=("server.py",)):
        (self.root / "seed" / "server.py").write_text("VERSION = 1\n")
        contract = json.loads((self.root / "plan/contract.json").read_text())
        contract["jobs"][0].update(role=role, paths=list(paths))
        (self.root / "plan/contract.json").write_text(json.dumps(contract))
        if depth == "skip":
            test_planning.narrow(self.root)
        else:
            data = self.full() if depth == "full" else self.focused()
            data["architecture"]["consumers"] = [role, "qa"]
            data["handoff"]["acknowledged_by"] = [role, "qa"]
            self.write(data)
            review_plan(self.runner, report=self.report(), external_attested=True)
            self.runner.prove_checks()
        self.runner.approve(self.runner.review()["digest"])

    def submit(self, files=None):
        attempt = self.runner.prepare()
        for name, text in (files or {"server.py": "VERSION = 2\n"}).items():
            (Path(attempt["workspace"]) / name).write_text(text)
        result = self.runner.submit(attempt["id"])
        self.assertEqual(result["outcome"], "awaiting_review", result)
        return self.runner.state()["active"]

    def brain(self):
        return Selection(worker="claude-code", settings={}).worker("qa")

    def explore(self):
        with self.runner.lock():
            return exploratory.explore(self.runner, self.brain(), None, True, timeout=60)

    def review(self, findings=()):
        packet = self.runner.state()["active"]["review"]
        data = {**{key: packet[key] for key in review_gate.BINDING}, "summary": "Checked.",
                "verdict": "request_changes" if any(item["severity"] == "blocking" for item in findings) else "approve",
                "evidence": dict.fromkeys(review_gate.AREAS, "Read it."), "findings": list(findings)}
        with self.runner.lock():
            return self.runner.review_candidate(data, external_attested=True)

    def decide(self, finding_id, **choice):
        with self.runner.lock():
            return self.runner.decide(finding_id, **choice)

    def backlog(self):
        return [item for item in decisions.load(self.root)["items"] if item["source"] == "exploratory"]


class SessionTests(Base):
    def test_findings_land_in_the_backlog_with_category_and_severity(self):
        self.approve()
        attempt = self.submit()
        bin_dir = self.stand_in(spec([finding(), finding(severity="blocking", category="data", probe="two-tabs",
                                                         path="List rename")]))
        result = self.explore()
        items = self.backlog()
        self.assertEqual([(item["severity"], item["category"], item["probe"]) for item in items],
                         [("advisory", "correctness", "emoji"), ("blocking", "data", "two-tabs")])
        # P2-T7's rule: the advisory is noted; the data finding waits for the owner.
        self.assertEqual([item["status"] for item in items], ["noted", "awaiting_decision"])
        self.assertEqual(result["awaiting_decision"], [items[1]["id"]])
        for item in items:
            self.assertEqual((item["job"], item["attempt"]), ("J", attempt["id"]))
            self.assertIn("1. Open the app.", item["repro"])
        self.assertEqual([item["id"] for item in result["findings"]], [item["id"] for item in items])
        # The report is kept beside the attempt and recorded on it in the run's state.
        report = self.root / result["report"]
        self.assertTrue(report.is_file())
        self.assertIn("Repro", report.read_text())
        [session] = self.runner.state()["active"]["exploratory"]
        self.assertEqual(session["findings"], [item["id"] for item in items])
        self.assertEqual(session["awaiting"], [items[1]["id"]])
        self.assertEqual(session["report"], result["report"])
        self.assertEqual(set(session["probes"]), set(exploratory.PROBES))
        # The waiting finding joins the candidate's decisions only when its review finishes.
        status = self.runner.status()
        self.assertEqual((status["status"], status["awaiting_decision"]), ("awaiting_review", []))
        self.assertEqual(decisions.describe(items[0]), "the exploratory QA session on job J")
        # QA explored a copy of the candidate beside the approved plan, and was told what to try.
        self.assertEqual((bin_dir / "layout.txt").read_text(), "app plan report")
        brief = (bin_dir / "brief.md").read_text()
        for words in ("# QA engineer", "exploratory.md", "exploratory.json", "Playwright", *exploratory.PROBES):
            self.assertIn(words, brief)

    def test_a_security_finding_makes_an_approved_candidate_wait_for_the_owner(self):
        self.approve()
        self.submit()
        self.stand_in(spec([finding(severity="advisory", category="security", probe="long-text",
                                    path="Todo list")]))
        [found] = self.explore()["findings"]
        with self.assertRaisesRegex(BuilderError, "run review-candidate first"):
            self.decide(found["id"], accept=True, reason="Local app only")
        self.assertEqual(self.review()["outcome"], "awaiting_decision")
        status = self.runner.status()
        self.assertEqual((status["status"], status["awaiting_decision"]), ("awaiting_decision", [found["id"]]))
        with self.assertRaisesRegex(BuilderError, "awaits the owner's decision"):
            self.review()
        self.decide(found["id"], accept=True, reason="Only the owner uses this app")
        state = self.runner.state()
        self.assertEqual((state["completed"], state["attempts"][-1]["outcome"]), (["J"], "accepted"))
        self.assertEqual(self.backlog()[0]["status"], "accepted")

    def test_the_owner_can_send_an_exploratory_blocker_back_and_it_never_goes_back_alone(self):
        self.approve()
        self.submit()
        self.stand_in(spec([finding(severity="blocking", probe="double-click", path="Add todo form",
                                    recommendation="Ignore a second submit while the first is pending")]))
        [found] = self.explore()["findings"]
        # The reviewer approves; QA's blocker still waits for the owner instead of returning the job.
        self.assertEqual(self.review()["outcome"], "awaiting_decision")
        self.decide(found["id"], fix=True)
        attempt = self.runner.state()["attempts"][-1]
        self.assertEqual(attempt["outcome"], "rejected")
        self.assertIn("Ignore a second submit while the first is pending", attempt["reason"])
        self.assertEqual(self.backlog()[0]["status"], "fix")

    def test_a_rejected_candidate_keeps_its_exploratory_decisions(self):
        self.approve()
        self.submit()
        self.stand_in(spec([finding(category="data", probe="two-tabs")]))
        [found] = self.explore()["findings"]
        blocker = {"severity": "blocking", "category": "correctness", "path": "server.py", "scenario": "Save",
                   "consequence": "Lost", "evidence": "Read it", "recommendation": "Keep the version",
                   "repro": "POST twice -> 200"}
        result = self.review([blocker])
        self.assertEqual(result["outcome"], "rejected")
        self.assertIn(found["id"], result["awaiting_decision"])
        self.assertEqual(self.runner.status()["status"], "awaiting_decision")
        self.decide(found["id"], dismiss=True, reason="Two tabs are not a supported use")
        self.assertEqual(self.backlog()[0]["status"], "dismissed")

    def test_a_candidate_whose_findings_wait_cannot_be_abandoned_before_its_review(self):
        self.approve()
        attempt = self.submit()
        self.stand_in(spec([finding(category="security", probe="long-text")]))
        [found] = self.explore()["findings"]
        with self.runner.lock(), self.assertRaisesRegex(BuilderError, f"{found['id']} wait for the owner"):
            self.runner.abandon(attempt["id"])
        self.assertEqual(self.review()["outcome"], "awaiting_decision")
        self.decide(found["id"], fix=True)
        self.assertEqual(self.runner.status()["status"], "ready")
        self.assertEqual(self.backlog()[0]["status"], "fix")

    def test_a_candidate_with_only_noted_findings_can_be_abandoned(self):
        self.approve()
        attempt = self.submit()
        self.stand_in(spec([finding()]))
        self.explore()
        with self.runner.lock():
            self.assertEqual(self.runner.abandon(attempt["id"])["outcome"], "interrupted")

    def test_a_bug_that_matters_comes_with_a_proposed_check_the_owner_adds(self):
        self.approve()
        self.submit()
        script = "import sys\nraise SystemExit(0)\n"
        self.stand_in(spec([finding(severity="blocking", proposed_check="G_EMOJI")],
                           proposed={"G_EMOJI.py": script, "unused.py": "pass\n"}))
        result = self.explore()
        [item] = self.backlog()
        self.assertEqual(item["proposed_check"], "G_EMOJI")
        [proposal] = result["proposed_checks"]
        kept = self.root / proposal["script"]
        self.assertEqual(kept.read_text(), script)
        self.assertEqual(proposal["finding"], item["id"])
        self.assertIn(f"add-check --id G_EMOJI --script {kept}", proposal["command"])
        # P3-T5b: every script QA wrote is kept, but only a finding's own check is proposed.
        self.assertTrue((kept.parent / "unused.py").exists())
        self.assertEqual(list(self.runner.state()["active"]["exploratory"][0]["proposed_checks"]), ["G_EMOJI"])
        # Proposed, never applied: the contract and its amendments are unchanged.
        state = self.runner.state()
        self.assertEqual(state.get("amendments", []), [])
        self.assertEqual([check["id"] for check in self.runner.frozen_contract(state)["checks"]], ["G"])

    def test_the_tested_candidate_is_untouched_and_review_still_runs(self):
        self.approve()
        attempt = self.submit()
        self.stand_in(spec(touch_app=True))
        self.explore()
        candidate, manifest = self.runner.reviewed_candidate(self.runner.state(), self.runner.state()["active"])
        self.assertEqual(fingerprint(manifest), attempt["review"]["candidate_digest"])
        self.assertEqual((candidate / "server.py").read_text(), "VERSION = 2\n")
        packet = self.runner.state()["active"]["review"]
        data = {**{key: packet[key] for key in review_gate.BINDING}, "summary": "Checked.", "verdict": "approve",
                "evidence": dict.fromkeys(review_gate.AREAS, "Read it."), "findings": []}
        with self.runner.lock():
            self.assertEqual(self.runner.review_candidate(data, external_attested=True)["outcome"], "accepted")

    def test_a_limit_stop_is_dated_by_the_runs_clock(self):
        # Review note on #138: inside `run` an exploratory session's limit stop is dated by the run's
        # clock (Runner.run_clock), as the worker's and the review's are, not by the wall clock.
        from builder import pause
        self.approve()
        self.submit()
        self.stand_in(spec([finding()]))
        when = datetime(2026, 12, 21, 12, tzinfo=UTC)
        seen = []
        real = pause.hit

        def hit(brain, code, log, what, now=None, **rest):
            seen.append(now)
            return real(brain, code, log, what, now, **rest)

        self.runner.run_clock = lambda: when
        self.addCleanup(setattr, self.runner, "run_clock", None)
        with mock.patch("builder.pause.hit", side_effect=hit):
            self.explore()
        self.assertEqual(seen, [when])
        self.runner.run_clock = None
        with mock.patch("builder.pause.hit", side_effect=hit):
            self.explore()
        self.assertNotEqual(seen[-1], when)  # outside `run`, the wall clock

    def sessions(self):
        attempt = self.runner.state()["active"]
        return sorted((self.runner.attempt_dir(attempt) / "exploratory").iterdir(), key=lambda path: path.stat().st_mtime)

    def test_a_report_that_cannot_be_read_ends_the_session_and_keeps_its_files(self):
        # P3-T5b, Change 4: the report is copied before anything is validated (finding 68).
        self.approve()
        self.submit()
        partial = probes()
        partial.pop("two-tabs")
        cases = {"not valid JSON": spec(raw_json='{"summary": "Found three bugs", "findings": [{'),
                 "two-tabs": spec(probes=partial),
                 "exploratory.md": spec(markdown=""),
                 "UTF-8": spec(bad_bytes=True)}
        for words, data in cases.items():
            with self.subTest(words):
                self.stand_in(data)
                with self.assertRaisesRegex(BuilderError, words) as raised:
                    self.explore()
                kept = self.sessions()[-1]
                self.assertIn(f"kept in {kept.relative_to(self.root)}", str(raised.exception))
                self.assertTrue((kept / "exploratory.json").is_file())
                self.assertTrue((kept / "exploratory.md").is_file())
                self.assertEqual(self.backlog(), [])
                self.assertNotIn("exploratory", self.runner.state()["active"])
        self.assertIn('"Found three bugs"', (self.sessions()[0] / "exploratory.json").read_text())

    def test_a_probe_of_qas_own_is_kept_beside_the_named_ones(self):
        # P5-T27's explore smoke: QA also tried 12 clock times, and the extra name lost its whole report.
        self.approve()
        self.submit()
        self.stand_in(spec([finding()], probes={**probes(), "clock (other)": "Tried 12 instants. " + "x" * 5000,
                                                "empty": " ", "a list": ["tried"]}))
        self.assertEqual(self.explore()["malformed"], [])
        self.assertEqual(len(self.backlog()), 1)
        [session] = self.runner.state()["active"]["exploratory"]
        self.assertEqual(set(session["probes"]), {*exploratory.PROBES, "clock (other)"})
        self.assertTrue(session["probes"]["clock (other)"].startswith("Tried 12 instants."))
        self.assertEqual(len(session["probes"]["clock (other)"]), exploratory.TEXT_LIMIT)

    def test_half_an_emoji_never_loses_the_report(self):
        # Review of #144: JSON may hold half of a surrogate pair (QA types emoji for a living), which no file can store.
        self.approve()
        self.submit()
        broken = json.dumps({"summary": "Cut \ud83d here", "probes": {**probes("Typed \ud83d."), "mine \ud83d": "x\ud83d"},
                             "findings": [finding(evidence="Shows \ud83d, not \U0001f600")]})
        self.stand_in(spec(raw_json=broken))
        self.assertEqual(self.explore()["malformed"], [])
        [item] = self.backlog()
        self.assertEqual(item["evidence"], "Shows ?, not \U0001f600")
        [session] = self.runner.state()["active"]["exploratory"]
        self.assertEqual((session["probes"]["emoji"], session["probes"]["mine ?"]), ("Typed ?.", "x?"))

    def test_repro_steps_may_be_a_list(self):
        # P3-T5b, Change 1: the brief asked for "the numbered steps", which reads as a list.
        self.approve()
        self.submit()
        bin_dir = self.stand_in(spec([finding(repro=["Open the app.", "Type the family emoji.", "Press Enter."])]))
        result = self.explore()
        [item] = self.backlog()
        self.assertEqual(item["repro"], "1. Open the app.\n2. Type the family emoji.\n3. Press Enter.")
        self.assertEqual((item["status"], result["malformed"]), ("noted", []))
        self.assertIn("a list with one step per item", (bin_dir / "brief.md").read_text())

    def test_one_bad_finding_never_discards_the_others(self):
        # P3-T5b, Change 3: at P3-G one empty repro lost every finding QA made (finding 68).
        self.approve()
        attempt = self.submit()
        script = "import sys\nsys.exit(0)\n"
        self.stand_in(spec([finding(),
                            finding(repro="", path="Rename field"),
                            finding(category="ux", probe="two-tabs", path="List rename"),
                            finding(repro=[]),
                            finding(proposed_check="G_MISSING", path="Delete list")],
                           proposed={"G_UNUSED.py": script}))
        result = self.explore()
        items = self.backlog()
        self.assertEqual(len(items), 5)
        self.assertEqual((items[0]["severity"], items[0]["status"], items[0]["path"]),
                         ("advisory", "noted", "Add todo form"))
        reasons = ("finding 2 repro must be non-empty text", "finding 3 category must be one of",
                   "finding 4 repro must be", "proposes G_MISSING")
        for item, reason in zip(items[1:], reasons):
            with self.subTest(reason):
                # A malformed finding still reaches the owner: it waits as a blocker does (P2-T7).
                self.assertEqual((item["severity"], item["status"]), ("blocking", "awaiting_decision"))
                self.assertIn(reason, item["evidence"])
                self.assertIn("As QA wrote it", item["evidence"])
                self.assertIn(item["category"], review_gate.CATEGORIES)
        self.assertIn('"path": "Rename field"', items[1]["evidence"])
        self.assertEqual(items[1]["path"], "Rename field")
        self.assertEqual(items[2]["probe"], "two-tabs")
        self.assertEqual(result["awaiting_decision"], [item["id"] for item in items[1:]])
        self.assertEqual([entry["finding"] for entry in result["malformed"]], [item["id"] for item in items[1:]])
        self.assertEqual(result["proposed_checks"], [])  # a malformed finding proposes nothing
        [session] = self.runner.state()["active"]["exploratory"]
        self.assertEqual(session["malformed"], result["malformed"])
        warnings = self.runner.state()["active"]["warnings"]
        self.assertEqual(len(warnings), 1)
        self.assertIn("4 findings could not be read", warnings[0])
        # Every file QA wrote is kept beside the attempt, the unused proposal too.
        kept = self.sessions()[-1]
        self.assertEqual(json.loads((kept / "exploratory.json").read_text())["findings"][1]["repro"], "")
        self.assertTrue((kept / "proposed-checks" / "G_UNUSED.py").is_file())
        # The candidate's review still runs, and the owner decides each one.
        self.review()
        self.assertEqual(self.runner.status()["awaiting_decision"], [item["id"] for item in items[1:]])
        self.assertEqual(attempt["job"], "J")
        self.decide(items[1]["id"], accept=True, reason="Read it in the kept report: a cosmetic rename quirk")
        self.assertEqual(self.runner.status()["awaiting_decision"], [item["id"] for item in items[2:]])

    def test_a_used_script_is_kept_however_many_others_qa_wrote(self):
        # Review round 1 on PR #70: a script a finding proposes must never be lost.
        self.approve()
        self.submit()
        scratch = {f"A_scratch{n:02}.py": "pass\n" for n in range(60)}
        scratch.update({f"note{n:02}.txt": "x" for n in range(60)})
        self.stand_in(spec([finding(severity="blocking", proposed_check="Z_REAL")],
                           proposed={**scratch, "Z_REAL.py": "import sys\nsys.exit(0)\n"}))
        result = self.explore()
        [proposal] = result["proposed_checks"]
        self.assertEqual((self.root / proposal["script"]).read_text(), "import sys\nsys.exit(0)\n")
        kept = self.sessions()[-1] / "proposed-checks"
        self.assertLessEqual(len([path for path in kept.iterdir() if path.name.startswith("A_")]),
                             exploratory.FINDING_LIMIT)
        self.assertFalse(list(kept.glob("*.txt")))

    def test_a_finding_that_is_not_an_object_keeps_what_qa_wrote(self):
        # Review round 1 on PR #70: the owner sees QA's raw text, not null.
        self.approve()
        self.submit()
        self.stand_in(spec([finding(), "Login crashes when the emoji is typed"]))
        self.explore()
        item = self.backlog()[1]
        self.assertIn("finding 2 must be an object", item["evidence"])
        self.assertIn('As QA wrote it: "Login crashes when the emoji is typed"', item["evidence"])
        self.assertEqual(item["status"], "awaiting_decision")

    def test_kept_files_are_regular_files_within_their_limits(self):
        self.approve()
        self.submit()
        script = r'''
import json, os, sys
from pathlib import Path
prompt = sys.stdin.read()
if Path('report').is_dir():
    data = {"summary": "s", "probes": dict.fromkeys(%r, "Tried it."), "findings": []}
    Path('report/exploratory.json').write_text(json.dumps(data))
    Path('report/exploratory.md').write_text("# Report\n")
    Path('report/proposed-checks').mkdir()
    Path('report/proposed-checks/BIG.py').write_text("x" * (%d + 1))
    os.symlink('/etc/hosts', 'report/proposed-checks/LINK.py')
    print(json.dumps({'type': 'result', 'result': 'Explored.'}))
''' % (exploratory.PROBES, exploratory.SCRIPT_LIMIT)
        self.stand_in(spec(), script=script)
        with self.assertRaisesRegex(BuilderError, "Linked") as raised:
            self.explore()
        kept = self.sessions()[-1]
        self.assertIn("kept in", str(raised.exception))
        self.assertTrue((kept / "exploratory.json").is_file())
        self.assertFalse((kept / "proposed-checks" / "BIG.py").exists())
        self.assertFalse((kept / "proposed-checks" / "LINK.py").exists())

    def test_the_session_is_refused_outside_its_scope(self):
        self.stand_in(spec())
        with self.subTest("before a tested candidate"):
            self.approve()
            with self.assertRaisesRegex(BuilderError, "passes its gates"):
                self.explore()
        with self.subTest("after the review"):
            self.submit()
            self.review()
            self.setUp()
            self.stand_in(spec())
            self.approve()
            self.submit()
            self.review([{"severity": "advisory", "category": "security", "path": "server.py", "scenario": "s",
                          "consequence": "c", "evidence": "e", "recommendation": "r"}])
            with self.assertRaisesRegex(BuilderError, "already reviewed"):
                self.explore()
        for depth, role, words in (("skip", "frontend", "focused and full depth"),
                                   ("focused", "backend", "frontend job")):
            with self.subTest(depth=depth, role=role):
                self.setUp()
                self.stand_in(spec())
                self.approve(depth, role)
                self.submit()
                with self.assertRaisesRegex(BuilderError, words):
                    self.explore()


class RunTests(Base):
    def run_at(self, explore, depth="focused", role="frontend"):
        bin_dir = self.stand_in(spec([finding()]))
        self.approve(depth, role)
        self.runner.run(Selection(worker="claude-code", settings={}), trust_host=True, reserve=0, explore=explore)
        return bin_dir, self.runner.state()["attempts"][-1]

    def test_run_explore_launches_qa_between_the_gates_and_the_review(self):
        bin_dir, attempt = self.run_at(True)
        self.assertEqual((bin_dir / "roles.txt").read_text().split(), ["worker", "qa", "reviewer"])
        self.assertEqual(attempt["outcome"], "accepted")
        self.assertEqual(len(attempt["exploratory"]), 1)
        self.assertEqual(len(self.backlog()), 1)

    def test_without_explore_or_outside_its_scope_run_does_not_explore(self):
        for explore, depth, role in ((False, "focused", "frontend"), (True, "skip", "frontend"),
                                     (True, "full", "backend")):
            with self.subTest(explore=explore, depth=depth, role=role):
                self.setUp()
                bin_dir, attempt = self.run_at(explore, depth, role)
                self.assertNotIn("qa", (bin_dir / "roles.txt").read_text().split())
                self.assertNotIn("exploratory", attempt)

    def test_a_failed_session_is_a_warning_and_the_review_goes_on(self):
        partial = probes()
        partial.pop("two-tabs")
        for name, data in (("no account of two-tabs", spec(probes=partial)), ("not UTF-8", spec(bad_bytes=True))):
            with self.subTest(name):
                self.setUp()
                bin_dir = self.stand_in(data)
                self.approve()
                self.runner.run(Selection(worker="claude-code", settings={}), trust_host=True, reserve=0,
                                explore=True)
                attempt = self.runner.state()["attempts"][-1]
                self.assertEqual((bin_dir / "roles.txt").read_text().split(), ["worker", "qa", "reviewer"])
                self.assertEqual(attempt["outcome"], "accepted")
                self.assertTrue(any("exploratory session" in warning for warning in attempt["warnings"]))
                self.assertEqual(self.backlog(), [])

    def test_a_malformed_finding_holds_the_run_for_the_owner(self):
        # P3-T5b: a finding QA wrote badly can't skip the owner by being malformed.
        self.stand_in(spec([finding(repro="")]))
        self.approve()
        result = self.runner.run(Selection(worker="claude-code", settings={}), trust_host=True, reserve=0,
                                 explore=True)
        [item] = self.backlog()
        self.assertEqual((result["status"], result["awaiting_decision"]), ("awaiting_decision", [item["id"]]))
        self.assertIn("repro must be non-empty text", item["evidence"])

    def test_a_security_finding_holds_the_run_for_the_owner(self):
        self.stand_in(spec([finding(category="security")]))
        self.approve()
        result = self.runner.run(Selection(worker="claude-code", settings={}), trust_host=True, reserve=0,
                                 explore=True)
        [item] = self.backlog()
        self.assertEqual((result["status"], result["awaiting_decision"]), ("awaiting_decision", [item["id"]]))


class EstimateTests(unittest.TestCase):
    def test_run_explore_counts_a_qa_call_per_attempt_against_the_reserve(self):
        def calls(role, depth, explore):
            contract = {"jobs": [{"id": "J", "role": role, "max_attempts": 2}]}
            bundle = {"team": 1, "planning": {"depth": depth}, "plan_critique": True}
            return usage.estimate(contract, bundle, [], brains=lambda name: None, explore=explore)["calls"]
        self.assertEqual(calls("frontend", "focused", False), [2, 4])
        self.assertEqual(calls("frontend", "focused", True), [3, 6])
        self.assertEqual(calls("frontend", "skip", True), [2, 4])
        self.assertEqual(calls("backend", "focused", True), [2, 4])


PNPM_BUILD = {"setup": [["pnpm", "install", "--frozen-lockfile"]], "ignore": ["node_modules"]}
PACKAGE = {"package.json": '{"name": "todo", "dependencies": {}}\n', "pnpm-lock.yaml": "lockfileVersion: '9.0'\n"}


class HostSandbox(Sandbox):
    """A sandbox backend for tests: QA's process runs on this machine; a package step only records
    itself, writes a module into the copy and returns the code ``codes`` gives its command."""
    name = "host-test"

    def __init__(self, bin_dir, codes=None):
        self.bin, self.codes, self.jobs = bin_dir, codes or {}, []

    def check(self):
        return self

    def run(self, job, *, input_text, log, timeout, on_start=None):
        self.jobs.append(job)
        if job.operation == "dependencies":
            Path(log).write_text("ERR_PNPM_TARBALL\n" if self.codes else "done\n")
            (job.work / "node_modules").mkdir(exist_ok=True)
            code = self.codes.get(job.argv, 0)
            if isinstance(code, Exception):
                raise code
            return code
        if job.operation != "worker":
            return 0
        places = {target: str(source) for source, target, _ in job.mounts}
        argv = [str(self.bin / "claude")]
        env = {**os.environ, **{key: value for key, value in job.env if value not in places}}
        code = run_process(argv, cwd=job.work, input_text=input_text, env=env, log=log, timeout=timeout,
                           on_start=on_start or (lambda _: None))
        return self.codes.get("worker", code)

    def steps(self):
        return [job for job in self.jobs if job.operation == "dependencies"]

    def session(self):
        return next(job for job in self.jobs if job.operation == "worker")


class PreparedSessionTests(Base):
    """P5-T27 (finding 114): QA can build and open the page. Vesper installs the candidate's packages in
    QA's copy before a session in a sandbox, from the lockfiles only."""

    def candidate(self, build=PNPM_BUILD, files=PACKAGE, paths=("server.py", "package.json", "pnpm-lock.yaml")):
        for name, text in files.items():
            (self.root / "seed" / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / "seed" / name).write_text(text)
        self.approve(paths=paths)
        attempt = self.submit()
        # The gates ran without a build here; the session reads the build from the approved contract.
        contract = {**self.runner.frozen_contract(self.runner.state()), "build": build}
        patcher = mock.patch.object(self.runner, "frozen_contract", return_value=contract)
        patcher.start()
        self.addCleanup(patcher.stop)
        return attempt

    def sandboxed(self, data=None, codes=None):
        sandbox = HostSandbox(self.stand_in(data or spec([finding()])), codes)
        with mock.patch("builder.sandbox.secrets.keychain", return_value="token"), self.runner.lock():
            result = exploratory.explore(self.runner, self.brain(), sandbox, False, timeout=60)
        return result, sandbox

    def failing(self, message, data=None, codes=None):
        with self.assertRaisesRegex(BuilderError, message) as caught:
            self.sandboxed(data, codes)
        return str(caught.exception)

    def brief(self):
        return (Path(self.temp.name) / "bin" / "brief.md").read_text()

    def warnings(self):
        return self.runner.state()["active"].get("warnings", [])

    def test_the_copy_is_installed_from_the_lockfile_though_the_job_owns_package_json(self):
        attempt = self.candidate()
        before = self.runner.state()["active"]["review"]["candidate_digest"]
        _, sandbox = self.sandboxed()
        [step] = sandbox.steps()
        self.assertEqual(step.argv, ("pnpm", "install", "--frozen-lockfile"))
        self.assertEqual((step.work.name, step.network), ("app", "egress"))
        self.assertEqual(step.hosts, worker_dependencies.hosts(self.runner.state()["bundle"]))
        cache = self.runner.control / "cache"
        self.assertIn((cache, "/cache", False), step.mounts)
        # The session reads that cache, with no network of its own beyond the brain's.
        session = sandbox.session()
        self.assertIn((cache, "/cache", True), session.mounts)
        self.assertNotIn("registry.npmjs.org", session.hosts)
        self.assertIn("installed the candidate's packages", self.brief())
        self.assertIn("`pnpm install --frozen-lockfile` in app/", self.brief())
        # The install went into QA's copy only.
        state = self.runner.state()
        candidate, _ = self.runner.reviewed_candidate(state, state["active"])
        self.assertFalse((candidate / "node_modules").exists())
        self.assertEqual(state["active"]["review"]["candidate_digest"], before)
        [record] = state["active"]["exploratory"]
        self.assertEqual([(item["command"], item["exit_code"]) for item in record["dependencies"]],
                         [(["pnpm", "install", "--frozen-lockfile"], 0)])
        self.assertTrue((self.root / record["dependencies"][0]["log"]).is_file())
        self.assertFalse(record["timed_out"])
        self.assertEqual(state["active"]["id"], attempt["id"])
        self.assertEqual(self.warnings(), [])

    def test_every_go_mod_has_its_modules_downloaded_whoever_owns_it(self):
        module = "module todo\n\ngo 1.21\n"
        self.candidate(build={}, files={"server/go.mod": module, "go.mod": module}, paths=("server.py",))
        _, sandbox = self.sandboxed()
        self.assertEqual([(step.argv, step.work.name) for step in sandbox.steps()],
                         [(("go", "mod", "download"), "app"), (("go", "mod", "download"), "server")])
        self.assertIn("`go mod download` in app/, `go mod download` in app/server/", self.brief())
        [record] = self.runner.state()["active"]["exploratory"]
        self.assertEqual([step["folder"] for step in record["dependencies"]], ["app", "app/server"])

    def test_an_approved_package_the_candidate_does_not_have_is_never_added(self):
        self.candidate()
        decisions = [{"id": "framework", "record": "ADR-0001", "jobs": ["J"], "packages": ["left-pad", "example.com/m"]}]
        with mock.patch("builder.worker_dependencies.accepted", return_value=decisions):
            _, sandbox = self.sandboxed()
        self.assertEqual([step.argv for step in sandbox.steps()], [("pnpm", "install", "--frozen-lockfile")])

    def test_a_failed_install_starts_the_session_and_says_why(self):
        self.candidate()
        result, _ = self.sandboxed(codes={("pnpm", "install", "--frozen-lockfile"): 1})
        self.assertEqual(len(result["findings"]), 1)
        self.assertIn("did not install all of app/'s packages", self.brief())
        self.assertIn("ERR_PNPM_TARBALL", self.brief())
        [warning] = self.warnings()
        self.assertIn("pnpm install --frozen-lockfile exited 1", warning)
        [record] = self.runner.state()["active"]["exploratory"]
        self.assertEqual(record["dependencies"][0]["exit_code"], 1)

    def test_a_preparation_that_cannot_run_starts_the_session_and_says_why(self):
        self.candidate()
        with mock.patch("builder.worker_dependencies.plan", side_effect=OSError("disk full")):
            self.sandboxed()
        self.assertIn("disk full", self.brief())
        self.assertIn("disk full", self.warnings()[0])

    def test_an_engine_that_hangs_during_the_install_starts_the_session_with_what_the_cache_has(self):
        # Review round 1 on #144: the engine's own commands raise TimeoutExpired, which is no BuilderError.
        self.candidate()
        hung = subprocess.TimeoutExpired(["docker", "network", "create"], 120)
        _, sandbox = self.sandboxed(codes={("pnpm", "install", "--frozen-lockfile"): hung})
        self.assertIn("timed out after 120 seconds", self.brief())
        self.assertIn("timed out after 120 seconds", self.warnings()[0])
        self.assertIn((self.runner.control / "cache", "/cache", True), sandbox.session().mounts)

    def test_a_skipped_preparation_says_why(self):
        self.candidate()
        skipped = {"node": [], "go": [], "go_dirs": [], "skipped": "the dependency check refuses this copy"}
        with mock.patch("builder.worker_dependencies.plan", return_value=skipped):
            _, sandbox = self.sandboxed()
        self.assertEqual(sandbox.steps(), [])
        self.assertIn("the dependency check refuses this copy", self.brief())
        self.assertIn("the dependency check refuses this copy", self.warnings()[0])

    def test_the_preparation_warning_stays_when_the_session_then_fails(self):
        self.candidate()
        self.failing("QA wrote no report|not valid JSON", spec(raw_json="{"),
                     {("pnpm", "install", "--frozen-lockfile"): 1})
        self.assertIn("exited 1", self.warnings()[0])

    def test_a_build_with_no_packages_is_not_said_to_have_them(self):
        self.candidate(build={}, files={})
        _, sandbox = self.sandboxed()
        self.assertEqual(sandbox.steps(), [])
        self.assertNotIn("installed the candidate's packages", self.brief())
        self.assertIn("You have no network", self.brief())
        self.assertEqual(self.warnings(), [])

    def test_without_a_sandbox_nothing_is_prepared(self):
        self.candidate()
        self.stand_in(spec())
        with mock.patch("builder.worker_dependencies.prepare") as prepare:
            self.explore()
        prepare.assert_not_called()
        self.assertNotIn("Vesper installed", self.brief())
        [record] = self.runner.state()["active"]["exploratory"]
        self.assertEqual(record["dependencies"], [])

    def test_a_complete_report_survives_the_time_limit(self):
        self.candidate()
        result, _ = self.sandboxed(spec([finding(severity="blocking")]), {"worker": 124})
        [item] = self.backlog()
        self.assertEqual((item["severity"], [item["id"]]), ("blocking", result["awaiting_decision"]))
        [warning] = self.warnings()
        self.assertIn("cut off at its 60 s time limit", warning)
        self.assertTrue(self.runner.state()["active"]["exploratory"][0]["timed_out"])

    def test_an_incomplete_report_at_the_time_limit_fails_as_before(self):
        self.candidate()
        short = probes()
        del short["two-tabs"]
        for data in (spec([finding()], probes=short), spec(raw_json='{"summary": "cut')):
            with self.subTest(data=data["raw_json"]):
                message = self.failing("exited 124", data, {"worker": 124})
                self.assertIn("report files are kept in", message)
                self.assertEqual(self.backlog(), [])
                self.assertNotIn("exploratory", self.runner.state()["active"])

    def test_another_failed_exit_records_nothing_even_with_a_complete_report(self):
        self.candidate()
        self.failing("exited 1", spec([finding()]), {"worker": 1})
        self.assertEqual(self.backlog(), [])


# A stand-in QA on the Pocket Todo solution: it starts the candidate's server.py and runs the
# probes it can run over HTTP (no browser in a stand-in), and reports what it saw.
POCKET_TODO_QA = r'''
import json, subprocess, sys, tempfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
HERE = Path(sys.argv[0]).parent
sys.stdin.read()
if not Path('report').is_dir():
    raise SystemExit('this stand-in only explores')

def call(base, method, path, body=None):
    request = Request(base + path, data=None if body is None else json.dumps(body).encode(), method=method,
                      headers={'Content-Type': 'application/json'})
    try:
        with urlopen(request, timeout=10) as reply:
            return reply.status, json.loads(reply.read() or b'null')
    except HTTPError as error:
        return error.code, None

with tempfile.TemporaryDirectory() as temp:
    boot = ('import socket, runpy, sys; socket.getfqdn = lambda name="": name; '
            'sys.argv = ["server.py", "--port", "0", "--db", sys.argv[1]]; '
            'runpy.run_path("app/server.py", run_name="__main__")')
    server = subprocess.Popen([sys.executable, '-B', '-c', boot, temp + '/db.sqlite3'], stdout=subprocess.PIPE, text=True)
    try:
        base = server.stdout.readline().split()[1]
        lists = call(base, 'GET', '/api/lists')[1]
        inbox = lists[0]['id'] if isinstance(lists, list) else lists['lists'][0]['id']
        seen = {
            'empty-input': call(base, 'POST', '/api/todos', {'listId': inbox, 'title': '   '})[0],
            'long-text': call(base, 'POST', '/api/todos', {'listId': inbox, 'title': 'x' * 201})[0],
            'emoji': call(base, 'POST', '/api/todos', {'listId': inbox, 'title': 'Buy \U0001F34E'})[0],
        }
        twice = [call(base, 'POST', '/api/todos', {'listId': inbox, 'title': 'Pay rent'})[0] for _ in range(2)]
    finally:
        server.terminate()
        server.wait()

findings = []
if twice == [201, 201]:
    findings.append({'severity': 'advisory', 'category': 'correctness', 'probe': 'double-click', 'path': 'server.py',
                     'scenario': 'The same new todo is sent twice in a row (a double click past the UI guard, a retry, two tabs)',
                     'consequence': 'Two identical todos appear',
                     'evidence': f'POST /api/todos twice with the same title -> {twice[0]} then {twice[1]}',
                     'recommendation': 'Accept an idempotency key on create, or say in the plan that duplicates are allowed',
                     'repro': '1. Start the app. 2. POST /api/todos {"listId": INBOX, "title": "Pay rent"}. '
                              '3. Send the same request again at once. 4. GET /api/todos: two "Pay rent" todos.'})
account = {name: f'Over HTTP: {status}' for name, status in seen.items()}
account['double-click'] = f'Over HTTP, the same create twice: {twice}'
for name in ('back-button', 'slow-network', 'two-tabs', 'keyboard-only'):
    account[name] = 'Not run: this stand-in has no browser'
lines = ['# Exploratory session: Pocket Todo', '']
for number, item in enumerate(findings, 1):
    lines += [f'## {number}. {item["scenario"]}', '', f'Repro: {item["repro"]}', '']
lines += ['## Probes', ''] + [f'- {name}: {text}' for name, text in account.items()]
Path('report/exploratory.md').write_text('\n'.join(lines) + '\n')
Path('report/exploratory.json').write_text(json.dumps({'summary': 'Explored adding todos.', 'probes': account,
                                                       'findings': findings}))
print(json.dumps({'type': 'result', 'result': 'Explored Pocket Todo [verified: ran the server].'}))
'''


class PocketTodoTests(Base):
    def test_on_the_pocket_todo_fixture_the_session_produces_a_report(self):
        self.approve(paths=SOLUTION)
        self.submit({name: (FIXTURE / "solution" / name).read_text() for name in SOLUTION})
        self.stand_in(spec(), script=POCKET_TODO_QA)
        result = self.explore()
        text = (self.root / result["report"]).read_text()
        self.assertIn("# Exploratory session: Pocket Todo", text)
        self.assertIn("empty-input: Over HTTP: 400", text)
        self.assertIn("long-text: Over HTTP: 400", text)
        self.assertIn("emoji: Over HTTP: 201", text)
        [item] = self.backlog()
        self.assertEqual((item["probe"], item["category"], item["severity"]), ("double-click", "correctness", "advisory"))
        self.assertIn("201 then 201", item["evidence"])
        self.assertIn("Repro: 1. Start the app.", text)


class CommandTests(unittest.TestCase):
    def test_the_commands_offer_the_session(self):
        helped = subprocess.run([sys.executable, "-B", str(ROOT / "vesper.py"), "explore", "--help"],
                                capture_output=True, text=True, check=True).stdout
        for words in ("--brain", "--sandbox", "--timeout"):
            self.assertIn(words, helped)
        helped = subprocess.run([sys.executable, "-B", str(ROOT / "build_local.py"), "--project", "x", "run",
                                 "--help"], capture_output=True, text=True, check=True).stdout
        self.assertIn("--explore", helped)
        usage = (ROOT / "docs" / "USAGE.md").read_text()
        self.assertIn("explore --brain", usage)
        self.assertIn("run --explore", usage)

    def test_the_qa_role_runs_the_exploratory_session(self):
        text = (ROOT / "team" / "roles" / "qa.md").read_text()
        for words in ("Exploratory session", "exploratory.md", "keyboard only", "two tabs", "add-check"):
            self.assertIn(words, text)


if __name__ == "__main__":
    unittest.main()
