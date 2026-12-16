"""P2-T4, P4-T0: limit-aware scheduling. Pause before an attempt that would cross the reserve; never
during one."""
import json
import os
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

import stand_in  # noqa: F401
import test_usage

from build_local import initialize
from builder import usage
from builder.brains import Selection
from builder.contracts import BuilderError
from builder.runner import Runner

# A stand-in Claude worker: writes the job's file and reports the tokens the test chose.
WORKER = """
import json, sys
from pathlib import Path
prompt = sys.stdin.read()
home = Path(sys.argv[0]).resolve().parent.parent  # brains see a filtered environment: use files
control = json.loads((home / 'control.json').read_text())
state = home / 'calls.json'
calls = json.loads(state.read_text()) if state.exists() else []
job = 'J1' if 'Job J1' in prompt else 'J2'
calls.append(job)
state.write_text(json.dumps(calls))
fail_first = control.get('fail_first') == job and calls.count(job) == 1
if not fail_first:
    Path('first.txt' if job == 'J1' else 'second.txt').write_text('one' if job == 'J1' else 'two')
print(json.dumps({'type': 'result', 'result': 'done', 'usage': {'input_tokens': control['tokens'],
                                                                 'output_tokens': 0}}))
"""


class Clock:
    """A fake clock. Given a time it stands still there; given none it follows real time (as the
    ledger's call stamps do), and sleeping moves it forward."""
    def __init__(self, when=None):
        self.when = when
        self.offset = timedelta()

    def __call__(self):
        return (self.when or datetime.now(UTC)) + self.offset

    def sleep(self, seconds):
        self.offset += timedelta(seconds=seconds)


def shifted(rows, days):
    """Synthetic history moved into the past, so it never overlaps the test's own calls."""
    keys = ("at", "start", "end")
    return [{**row, **{key: (datetime.fromisoformat(row[key]) + timedelta(days=days)).isoformat(timespec="seconds")
                       for key in keys if key in row}} for row in rows]


class ResetTests(unittest.TestCase):
    def test_next_reset_comes_from_the_last_recorded_reset(self):
        rows = [{"kind": "reading", "account": "claude", "session": 60, "week": 30, "at": test_usage.at(0)},
                {"kind": "reading", "account": "claude", "session": 4, "week": 31, "at": test_usage.at(90)}]
        now = test_usage.START + timedelta(minutes=100)
        self.assertEqual(usage.next_reset(rows, "claude", "session", now), test_usage.START + timedelta(minutes=90, hours=5))
        later = test_usage.START + timedelta(minutes=90, hours=11)
        self.assertEqual(usage.next_reset(rows, "claude", "session", later), test_usage.START + timedelta(minutes=90, hours=15))
        self.assertIsNone(usage.next_reset(rows, "claude", "week", now))

    def test_start_after_waits_for_the_next_such_time(self):
        clock = Clock(datetime(2026, 11, 20, 8, 0).astimezone())
        usage.wait_until("09:30", clock=clock, sleep=clock.sleep)
        self.assertEqual((clock().hour, clock().minute), (9, 30))
        usage.wait_until("09:00", clock=clock, sleep=clock.sleep)
        self.assertEqual((clock().day, clock().hour), (21, 9))
        with self.assertRaises(BuilderError):
            usage.wait_until("25:00", clock=clock, sleep=clock.sleep)


class CommandTests(unittest.TestCase):
    def test_run_refuses_a_bad_start_time(self):
        import subprocess
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder) / "run"
            initialize(project, "Anything")
            done = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve().parents[1] / "build_local.py"),
                                   "--project", str(project), "run", "--start-after", "25:00"],
                                  capture_output=True, text=True, check=False)
        self.assertEqual(done.returncode, 2)
        self.assertIn("24-hour time", done.stderr)


class SchedulingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        (bin_dir / "claude").write_text(f"#!{sys.executable}\n" + WORKER)
        (bin_dir / "claude").chmod(0o700)
        config = self.root / "config.toml"
        # The roles name the brain `run` uses, so the approval's estimate covers it (P2-T9).
        config.write_text('[sandbox]\nbackend = "none"\n[limits]\nreserve_percent = 25\n'
                          '[brains.strong]\nuse = "claude-code"\n'
                          '[roles]\nbackend = "strong"\nfrontend = "strong"\n')
        environ = mock.patch.dict(os.environ, {
            "VESPER_STATE_DIR": str(self.root / "state"), "VESPER_CONFIG": str(config),
            "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]})
        environ.start()
        self.addCleanup(environ.stop)
        self.project = self.root / "project"
        initialize(self.project, "Write two files")
        for name in ("product", "design", "architecture", "decisions"):
            (self.project / "plan" / f"{name}.md").write_text("# Plan\n")
        (self.project / "checks" / "first.py").write_text(
            "from pathlib import Path\nimport sys\nassert (Path(sys.argv[1]) / 'first.txt').read_text() == 'one'\n")
        (self.project / "checks" / "last.py").write_text(
            "from pathlib import Path\nimport sys\nassert (Path(sys.argv[1]) / 'second.txt').read_text() == 'two'\n")
        (self.project / "plan" / "contract.json").write_text(json.dumps({
            "title": "Two files", "delivery": "local files",
            "requirements": [{"id": "R1", "description": "two files", "checks": ["G1", "G2"]}],
            "checks": [{"id": "G1", "script": "first.py"}, {"id": "G2", "script": "last.py"}],
            "jobs": [{"id": "J1", "role": "backend", "goal": "write first", "paths": ["first.txt"],
                      "depends_on": [], "checks": ["G1"], "max_attempts": 2},
                     {"id": "J2", "role": "frontend", "goal": "write second", "paths": ["second.txt"],
                      "depends_on": ["J1"], "checks": ["G2"], "max_attempts": 2}]}))
        # Calibration: 0.5% of the session per 1k tokens, give or take; history has 4-9k-token calls.
        # It is logged before approval, so the approval keeps a calibrated estimate (P2-T9).
        for row in shifted(test_usage.synthetic(6, model=None), days=-10):
            usage.append(row)
        self.runner = Runner(self.project)
        self.runner.approve(self.runner.review()["digest"])
        self.clock = Clock()
        self.control(1000)

    def control(self, tokens, fail_first=None):
        (self.root / "control.json").write_text(json.dumps({"tokens": tokens, "fail_first": fail_first}))

    def reading(self, session, week=40, ago=None):
        when = self.clock() - (ago or timedelta())
        usage.append({"kind": "reading", "account": "claude", "session": session, "week": week,
                      "at": when.isoformat(timespec="seconds")})

    def run_jobs(self, **options):
        return self.runner.run(Selection(worker="claude-code", settings={}), trust_host=True, clock=self.clock,
                               sleep=self.clock.sleep, **options)

    def calls(self):
        path = self.root / "calls.json"
        return json.loads(path.read_text()) if path.exists() else []

    def test_pauses_before_the_job_that_would_cross_the_reserve_then_resumes_from_the_snapshot(self):
        self.reading(session=50)
        self.control(40000)  # J1 uses about 20% of the session
        result = self.run_jobs()
        self.assertEqual(result["status"], "paused_for_limits")
        self.assertEqual(result["completed"], ["J1"])
        pause = result["pause"]
        self.assertEqual((pause["job"], pause["account"], pause["limit"]), ("J2", "claude", "session"))
        self.assertGreater(pause["projected"], 75)
        self.assertGreater(pause["used_since"], 15)  # J1's own calls count against the window
        self.assertEqual(pause["threshold"], 75)
        self.assertIn("run again", pause["resume"])
        self.assertIn("resets_at", pause)
        self.assertEqual(self.calls(), ["J1"])
        self.assertEqual([item["job"] for item in self.runner.state()["attempts"]], ["J1"])
        # The window resets; run again picks up at J2 from the accepted snapshot.
        self.clock.sleep(60)
        self.reading(session=3)
        self.control(1000)
        result = self.run_jobs()
        self.assertEqual(result["status"], "complete")
        self.assertEqual(self.calls(), ["J1", "J2"])
        self.assertEqual([item["job"] for item in self.runner.state()["attempts"]], ["J1", "J2"])

    def test_ignore_limits_starts_the_job_the_check_would_pause_and_says_so(self):
        # The owner's override (P4-G, 15 Dec 2026): the check still runs, but its pause becomes a note.
        self.reading(session=50)
        self.control(40000)  # J1 uses about 20% of the session, so J2 would pause
        result = self.run_jobs(ignore_limits=True)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(self.calls(), ["J1", "J2"])
        notes = [note for note in result.get("limit_notes", []) if "ignore-limits" in note]
        self.assertEqual(len(notes), 1, result.get("limit_notes"))
        self.assertIn("J2", notes[0])
        self.assertIn("75%", notes[0])

    def test_start_after_resumes_past_a_reset_without_a_new_reading(self):
        # A recorded reset 3 hours ago puts the next one 2 hours from now.
        self.reading(session=90, ago=timedelta(hours=4))
        self.reading(session=5, ago=timedelta(hours=3))
        self.reading(session=50, ago=timedelta(minutes=1))
        self.control(40000)
        pause = self.run_jobs()["pause"]
        self.assertEqual(pause["job"], "J2")
        reset = datetime.fromisoformat(pause["resets_at"])
        self.assertAlmostEqual((reset - self.clock()).total_seconds(), 2 * 3600, delta=120)
        local = reset.astimezone()
        self.assertEqual(pause["resets_at_local"], local.strftime("%Y-%m-%d %H:%M"))
        self.assertEqual(pause["start_after"], (local + timedelta(minutes=1)).strftime("%H:%M"))
        # Unattended: wait past the reset with --start-after, no new reading, and J2 runs.
        self.control(1000)
        result = self.run_jobs(start_after=pause["start_after"])
        self.assertEqual(result["status"], "complete")
        self.assertGreater(self.clock(), reset)

    def test_an_old_reset_never_hides_a_fresh_high_reading(self):
        # Review round 2: windows start at first use, so a reset recorded long ago, rolled forward
        # in 5-hour steps, says nothing about a reading taken after an idle gap.
        self.reading(session=90, ago=timedelta(hours=16))
        self.reading(session=5, ago=timedelta(hours=15, minutes=10))
        self.reading(session=72, ago=timedelta(minutes=30))
        result = self.run_jobs()
        self.assertEqual((result["status"], result["pause"]["job"]), ("paused_for_limits", "J1"))
        self.assertEqual(result["pause"]["last_reading"], 72)
        self.assertEqual(self.calls(), [])

    def test_calls_after_the_earliest_possible_reset_still_count(self):
        # Review round 3: the window holding the reading ended somewhere between P + 5 h and
        # R + 5 h. J1 ran after the earliest end, so it may be in the current window: a resume
        # past R + 5 h must still count it and pause before J2.
        self.reading(session=90, ago=timedelta(hours=9))
        self.reading(session=5, ago=timedelta(hours=4, minutes=1))
        self.control(140000)  # P4-T0: one attempt at the 80th percentile, so J1 alone crosses the line
        pause = self.run_jobs()["pause"]
        self.assertEqual(pause["job"], "J2")
        result = self.run_jobs(start_after=pause["start_after"])
        self.assertEqual((result["status"], result["pause"]["job"]), ("paused_for_limits", "J2"))
        self.assertEqual(result["pause"]["last_reading"], 0)
        self.assertGreater(result["pause"]["used_since"], 30)
        self.assertEqual(self.calls(), ["J1"])

    def test_a_jobs_second_attempt_is_checked_and_can_pause(self):
        # P4-T0: J1's first attempt fails and pushes usage over the line. That attempt runs to its
        # end (an attempt is never stopped); the guard pauses before attempt 2, and the next run
        # starts attempt 2.
        self.reading(session=50)
        self.control(45000, fail_first="J1")
        with mock.patch("builder.usage.limit_check", wraps=usage.limit_check) as check:
            result = self.run_jobs()
        self.assertEqual(check.call_count, 2)  # before attempt 1 and before attempt 2, never during one
        self.assertEqual(self.calls(), ["J1"])
        self.assertEqual((result["status"], result["pause"]["job"], result["pause"]["attempt"]),
                         ("paused_for_limits", "J1", 2))
        state = self.runner.state()
        self.assertIsNone(state["active"])
        first, = state["attempts"]
        self.assertEqual(first["job"], "J1")
        self.assertNotEqual(first["outcome"], "interrupted")
        self.clock.sleep(60)
        self.reading(session=3)
        self.control(1000)
        result = self.run_jobs()
        self.assertEqual(result["status"], "complete")
        self.assertEqual(self.calls(), ["J1", "J1", "J2"])
        self.assertEqual([item["job"] for item in self.runner.state()["attempts"]], ["J1", "J1", "J2"])

    def test_the_first_job_pauses_when_the_last_reading_is_already_close(self):
        self.reading(session=72)  # one attempt of J1 projects about 4 points (P4-T0)
        result = self.run_jobs()
        self.assertEqual((result["status"], result["pause"]["job"]), ("paused_for_limits", "J1"))
        self.assertEqual(self.calls(), [])

    def oversized(self, points=100.7):
        """One attempt projected above what a whole window allows over the reserve (P4-G, finding 93:
        Opus uncalibrated, at the account's highest rate)."""
        real = usage.project_attempt

        def project(*args, **kwargs):
            projection, notes = real(*args, **kwargs)
            projection["claude"]["session"] = points
            return projection, notes
        return mock.patch("builder.usage.project_attempt", side_effect=project)

    def test_an_attempt_larger_than_the_window_starts_when_usage_is_below_the_reserve(self):
        # Owner, 12 Dec 2026: waiting cannot bring a 100.7% attempt under 75%, so it starts while the
        # window still has room below the reserve, and says it may reach the limit.
        self.reading(session=18)
        with self.oversized():
            result = self.run_jobs()
        self.assertEqual(result["status"], "complete")
        self.assertEqual(self.calls(), ["J1", "J2"])
        notes = " ".join(result.get("limit_notes", []))
        self.assertIn("waiting would not bring it under", notes)
        self.assertIn("may reach the limit", notes)

    def test_an_attempt_larger_than_the_window_still_pauses_once_usage_reaches_the_reserve(self):
        self.reading(session=76)
        with self.oversized():
            result = self.run_jobs()
        self.assertEqual((result["status"], result["pause"]["job"]), ("paused_for_limits", "J1"))
        self.assertEqual(self.calls(), [])

    def test_a_failed_dependency_step_warns_and_the_worker_still_starts_and_is_told(self):
        # P4-G finding 94: Vesper prepares a worker's dependencies first; a failure is never terminal,
        # so a job can recover on its next attempt: the worker starts, told what failed.
        failed = {"ok": False, "steps": [], "cache": None, "skipped": "",
                  "reason": "Preparing J1's dependencies: pnpm install exited 1"}
        with mock.patch("builder.worker_dependencies.prepare", return_value=failed) as prepare, \
                mock.patch("builder.runner.launch", wraps=__import__("builder.runner", fromlist=["launch"]).launch) as launch:
            result = self.run_jobs()
        self.assertTrue(prepare.called)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(self.calls(), ["J1", "J2"])
        prompts = [call.kwargs["input_text"] for call in launch.call_args_list]
        self.assertTrue(all("could not prepare this job's dependencies" in text for text in prompts))
        attempts = self.runner.state()["attempts"]
        self.assertIn("pnpm install exited 1", " ".join(attempts[0].get("warnings", [])))

    def test_each_worker_attempt_gets_a_checked_copy_of_the_approved_plan(self):
        # P4-G finding 96: the worker copies what the plan names (fonts, images) from its own copy.
        from builder.contracts import inventory
        seen = []
        launch_real = __import__("builder.runner", fromlist=["launch"]).launch

        def spy(*args, **kwargs):
            copy = kwargs.get("plan")
            seen.append(copy is not None and copy.is_dir() and inventory(copy) == self.runner.state()["bundle"]["plan"])
            return launch_real(*args, **kwargs)
        with mock.patch("builder.runner.launch", side_effect=spy):
            self.assertEqual(self.run_jobs()["status"], "complete")
        self.assertEqual(seen, [True, True])
        attempts = Path(self.runner.root) / ".builder" / "attempts"
        self.assertTrue(list(attempts.glob("*/worker.log")))
        self.assertFalse(list(attempts.glob("*/plan")))  # removed once each worker is done

    def test_a_plan_copy_that_differs_from_the_approved_plan_is_refused(self):
        copy_real = __import__("builder.runner", fromlist=["copy_tree"]).copy_tree

        def tampered(source, destination, *args, **kwargs):
            copy_real(source, destination, *args, **kwargs)
            if Path(destination).name == "plan" and Path(destination).parent.parent.name == "attempts":
                (Path(destination) / "extra.md").write_text("not approved\n")
        with mock.patch("builder.runner.copy_tree", side_effect=tampered), \
                self.assertRaisesRegex(BuilderError, "approved plan changed before the worker started"):
            self.run_jobs()
        self.assertEqual(self.calls(), [])
        attempts = Path(self.runner.root) / ".builder" / "attempts"
        self.assertTrue(list(attempts.glob("*/job.md")))
        self.assertFalse(list(attempts.glob("*/plan")))  # a refused copy is removed too

    def test_a_worker_whose_dependencies_were_prepared_is_told_it_works_offline(self):
        # P4-G finding 95: a worker that ran `pnpm install` waited on a registry it cannot reach.
        from builder.worker_dependencies import OFFLINE_NOTE
        launch_real = __import__("builder.runner", fromlist=["launch"]).launch
        # (cache, skipped, told the cache was prepared); with no cache a skip gets its own note.
        for cache, skipped, told in (("/tmp/cache", "", True), ("/tmp/cache", "a refused copy", True),
                                     (None, "a refused copy", False), (None, "", False)):
            prepared = {"ok": True, "steps": [], "cache": cache, "skipped": skipped, "reason": ""}
            with self.subTest(cache=cache, skipped=skipped), mock.patch("builder.worker_dependencies.prepare", return_value=prepared), \
                    mock.patch("builder.runner.launch", wraps=launch_real) as launch:
                self.setUp()
                self.assertEqual(self.run_jobs()["status"], "complete")
                prompts = [call.kwargs["input_text"] for call in launch.call_args_list]
                self.assertTrue(prompts)
                self.assertTrue(all((OFFLINE_NOTE in text) == told for text in prompts))
                said = ("were not installed: a refused copy" if cache else "did not install this job's packages "
                        "before you started: a refused copy")
                self.assertTrue(all((said in text) == bool(skipped) for text in prompts))

    def test_without_a_reading_it_runs_and_says_why_it_could_not_check(self):
        ledger = usage.ledger_path()
        ledger.write_text("".join(json.dumps(row) + "\n" for row in usage.entries() if row["kind"] == "call"))
        self.control(40000)
        result = self.run_jobs()
        self.assertEqual(result["status"], "complete")
        self.assertIn("no plan reading", " ".join(result.get("limit_notes", [])))


if __name__ == "__main__":
    unittest.main()
