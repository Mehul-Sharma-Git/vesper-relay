"""P5-T9: a plan limit is a pause. The work is kept, the run resumes where it stopped, and `--wait`
sleeps until the reset."""
import json
import os
import sys
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
import test_planning
import test_rc1

from builder import usage
from builder.brains import ADAPTERS, Brain, Selection
from builder.contracts import BuilderError
from builder.pause import LimitReached, stopped, wait_for
from builder.process import run_process
from builder.runner import Runner
from builder.sandbox import Sandbox

EVIDENCE = ("requirements", "correctness", "scope", "tests", "maintainability", "security")
LIMIT_TEXT = "You've hit your session limit · resets 3:45pm"

# A stand-in `claude`. It logs each call (argv, prompt, CLAUDE_CONFIG_DIR) to calls.jsonl beside bin/,
# writes a transcript into its config folder when it has one, and obeys one-shot switch files there:
# limit-worker / limit-review (print the limit text and exit 1), hang-worker (sleep past the time
# limit), advisory-review (approve with a data advisory, which waits for the owner). In a draft
# workspace (it holds kit/ or checks/) it writes plan/design/ or checks/ files.
CLAUDE = r"""
import json, os, sys, time
from pathlib import Path
HOME = Path(sys.argv[0]).resolve().parent.parent
prompt = sys.stdin.read()
args = sys.argv[1:]
config = os.environ.get('CLAUDE_CONFIG_DIR')
with (HOME / 'calls.jsonl').open('a') as log:
    log.write(json.dumps({'argv': args, 'prompt': prompt, 'config': config, 'cwd': os.getcwd()}) + '\n')
session = next((args[args.index(flag) + 1] for flag in ('--session-id', '--resume') if flag in args), None)
if config and session:
    transcript = Path(config) / 'projects' / '-work' / (session + '.jsonl')
    transcript.parent.mkdir(parents=True, exist_ok=True)
    with transcript.open('a') as file:
        file.write(json.dumps({'prompt': prompt[:100]}) + '\n')

def take(name):
    path = HOME / name
    if path.is_file():
        path.unlink()
        return True
    return False

def stop_on_limit():
    print('starting', file=sys.stderr)
    print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': True, 'result': LIMIT_TEXT,
                      'session_id': session}))
    raise SystemExit(1)

def done(text):
    print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': False, 'result': text,
                      'session_id': session}))
    raise SystemExit(0)

if Path('review.json').is_file():
    if take('limit-review'):
        stop_on_limit()
    packet = json.loads(Path('review.json').read_text())
    report = {key: packet[key] for key in ('attempt_id', 'base_digest', 'candidate_digest')}
    findings = []
    if take('advisory-review'):
        findings = [{'severity': 'advisory', 'category': 'data', 'path': 'app.js',
                     'evidence': 'The data problem in app.js.', 'recommendation': 'Fix the data problem.'}]
    report.update(verdict='approve', summary='Independently verified the candidate.', findings=findings,
                  evidence={key: 'Read the diff and the gate result.' for key in EVIDENCE_KEYS})
    done(json.dumps(report))
if Path('kit').is_dir() or Path('checks').is_dir():
    folder = Path('plan/design') if Path('kit').is_dir() else Path('checks')
    folder.mkdir(parents=True, exist_ok=True)
    first = folder / 'one.md'
    if not first.exists():
        first.write_text('first half\n')
        if take('limit-worker'):
            stop_on_limit()
        if take('hang-worker'):
            time.sleep(60)
    (folder / 'two.md').write_text('second half, after ' + ('one.md' if first.exists() else 'nothing') + '\n')
    done('Drafted.')
if take('limit-worker'):
    Path('app.js').write_text('export const loading = "half";\n')
    stop_on_limit()
Path('app.js').write_text('export const loading = false;\n')
done('Fixed the spinner.')
""".replace("EVIDENCE_KEYS", repr(EVIDENCE)).replace("LIMIT_TEXT", repr(LIMIT_TEXT))

# A stand-in `codex` (no recorded limit text): prints Claude's limit text and exits 1.
CODEX = f"""
import sys
sys.stdin.read()
print({LIMIT_TEXT!r})
raise SystemExit(1)
"""


class Clock:
    """A fake clock that stands still at a time; sleeping moves it forward."""

    def __init__(self, when):
        self.when = when
        self.slept = []

    def __call__(self):
        return self.when

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.when += timedelta(seconds=seconds)


def local(hour, minute=0):
    """Today (the test's fixed day) at a local time, as an aware UTC datetime."""
    return datetime(2026, 12, 21, hour, minute).astimezone().astimezone(UTC)


class HostSandbox(Sandbox):
    """A sandbox backend for tests: runs each job on this machine, every container path in its
    argv and environment mapped back to the host folder mounted there."""
    name = "host-test"

    def __init__(self, bin_dir):
        self.bin = bin_dir
        self.jobs = []

    def check(self):
        return self

    def run(self, job, *, input_text, log, timeout, on_start=None):
        self.jobs.append(job)
        places = sorted([(target, str(source)) for source, target, _ in job.mounts] + [("/work", str(job.work))],
                        key=lambda item: -len(item[0]))

        def host(value):
            for target, source in places:
                if value == target or value.startswith(target + "/"):
                    return source + value[len(target):]
            return value

        argv = [host(item) for item in job.argv]
        argv[0] = sys.executable if argv[0] == "python3" else str(self.bin / argv[0]) if "/" not in argv[0] else argv[0]
        env = {**os.environ, **{key: host(value) for key, value in job.env}}
        return run_process(argv, cwd=job.work, input_text=input_text, env=env, log=log, timeout=timeout,
                           on_start=on_start or (lambda _: None))


class LimitTextTests(unittest.TestCase):
    """Each adapter declares how its CLI reports a plan limit."""

    def hit(self, text, now=None):
        return ADAPTERS["claude-code"].limit_hit(text, now or local(12))

    def result(self, text):
        return json.dumps({"type": "result", "is_error": True, "result": text})

    def test_claude_code_reads_the_limit_and_its_local_reset_time(self):
        hit = self.hit(self.result(LIMIT_TEXT))
        self.assertEqual((hit.limit, hit.resets_at), ("session", local(15, 45)))
        # Past that time today, the reset is tomorrow's.
        hit = self.hit(self.result(LIMIT_TEXT), now=local(16))
        self.assertEqual(hit.resets_at, local(15, 45) + timedelta(days=1))

    def test_claude_code_reads_a_time_zone_a_weekly_limit_and_no_time(self):
        hit = self.hit(self.result("You've hit your 5-hour limit · resets 6:10pm (UTC)"))
        self.assertEqual((hit.limit, hit.resets_at), ("session", datetime(2026, 12, 21, 18, 10, tzinfo=UTC)))
        hit = self.hit(self.result("You’ve hit your weekly limit · resets Dec 24, 5pm"))
        self.assertEqual((hit.limit, hit.resets_at),
                         ("week", datetime(2026, 12, 24, 17, 0).astimezone().astimezone(UTC)))
        hit = self.hit(self.result("You've hit your session limit"))
        self.assertEqual((hit.limit, hit.resets_at), ("session", None))
        # The wording of Claude Code's own /usage (2.1.352): a date with "at" and an IANA zone. A Mac names
        # the old Asia/Calcutta, which Linux may lack (Ubuntu's tzdata-legacy): it is read as Asia/Kolkata.
        for zone in ("Asia/Kolkata", "Asia/Calcutta"):
            hit = self.hit(self.result(f"You've hit your weekly limit · resets Dec 25 at 10:30pm ({zone})"))
            self.assertEqual((hit.limit, hit.resets_at), ("week", datetime(2026, 12, 25, 17, 0, tzinfo=UTC)), zone)
        # A zone this machine cannot load gives no reset time, never a guess in local time.
        hit = self.hit(self.result("You've hit your session limit · resets 3pm (Mars/Olympus_Mons)"))
        self.assertEqual((hit.limit, hit.resets_at), ("session", None))

    def test_claude_code_ignores_other_failures_and_a_quoted_limit(self):
        self.assertIsNone(self.hit(self.result("Error: max turns reached")))
        # A worker's own report that mentions the text is not a limit: the result must be the message.
        self.assertIsNone(self.hit(self.result("I fixed the parser for: " + LIMIT_TEXT)))
        self.assertEqual(self.hit("some stderr\n" + LIMIT_TEXT + "\n").limit, "session")

    def test_a_reset_time_already_past_or_beyond_its_window_is_unknown(self):
        from builder.brains.base import Limit
        from builder.pause import pause_for
        brain = Brain("claude-code", ADAPTERS["claude-code"])
        with mock.patch("builder.usage.entries", return_value=[]):
            for when in (local(11), local(12) + timedelta(hours=7)):
                pause = pause_for(brain, Limit("session", when, "text"), "The call", local(12))
                self.assertIsNone(pause["resets_at"], when)
            pause = pause_for(brain, Limit("session", local(15), "text"), "The call", local(12))
            self.assertEqual(datetime.fromisoformat(pause["resets_at"]), local(15))
        # A time that has only just passed is today's (then past, so unknown), not tomorrow's.
        self.assertEqual(self.hit(self.result(LIMIT_TEXT), now=local(15, 50)).resets_at, local(15, 45))

    def test_a_limit_reading_never_splits_a_marked_pair(self):
        run = "/runs/one"
        rows = [{"kind": "reading", "account": "claude", "session": 10, "week": 5, "at": local(12).isoformat(),
                 "mark": "before", "run": run},
                {"kind": "reading", "account": "claude", "session": 100, "week": 5, "at": local(13).isoformat(),
                 "source": "limit", "limit": "session", "resets_at": None},
                {"kind": "reading", "account": "claude", "session": 4, "week": 9, "at": local(18).isoformat(),
                 "mark": "after", "run": run}]
        self.assertEqual(len(usage.marked_pairs(rows, "claude")), 1)

    def test_codex_and_gemini_have_no_recorded_limit_text(self):
        self.assertIsNone(ADAPTERS["codex"].limit_hit)
        self.assertIsNone(ADAPTERS["gemini-cli"].limit_hit)

    def test_only_a_failed_call_can_stop_on_a_limit(self):
        log = Path(self.enterContext(__import__("tempfile").TemporaryDirectory())) / "call.log"
        log.write_text(self.result(LIMIT_TEXT))
        brain = Brain("claude-code", ADAPTERS["claude-code"])
        self.assertIsNone(stopped(brain, 0, log, now=local(12)))
        self.assertEqual(stopped(brain, 1, log, now=local(12)).limit, "session")
        self.assertIsNone(stopped(Brain("codex", ADAPTERS["codex"]), 1, log, now=local(12)))


class LimitRunBase(unittest.TestCase):
    setUp = test_rc1.TeamTests.setUp
    cli = test_rc1.TeamTests.cli
    git = test_rc1.TeamTests.git
    plan = test_rc1.TeamTests.plan
    approve = test_rc1.TeamTests.approve

    def stand_ins(self):
        self.bin = self.root / "bin"
        self.bin.mkdir(exist_ok=True)
        for name, text in (("claude", CLAUDE), ("codex", CODEX)):
            (self.bin / name).write_text(f"#!{sys.executable}\n" + text)
            (self.bin / name).chmod(0o700)
        self.env["PATH"] = str(self.bin) + os.pathsep + self.env["PATH"]
        environ = mock.patch.dict(os.environ, {key: self.env[key] for key in ("PATH", "HOME", "VESPER_STATE_DIR")})
        environ.start()
        self.addCleanup(environ.stop)

    def switch(self, *names):
        for name in names:
            (self.root / name).write_text("on")

    def calls(self):
        path = self.root / "calls.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []

    def worker_calls(self):
        return [call for call in self.calls() if not Path(call["cwd"], "review.json").is_file()
                and "review-session" not in call["cwd"]]

    def approved(self):
        project, command = self.plan()
        self.approve(command)
        return Runner(project)

    def run_jobs(self, runner, launcher=None, clock=None, brain="claude-code", **options):
        clock = clock or Clock(local(12))
        return runner.run(Selection(worker=brain, settings={}), launcher, trust_host=launcher is None,
                          clock=clock, sleep=clock.sleep, reserve=25, notify=self.notes.append, **options)

    def readings(self):
        return [row for row in usage.entries() if row.get("kind") == "reading"]


class RunPauseTests(LimitRunBase):
    def setUp(self):
        super().setUp()
        self.stand_ins()
        self.notes = []

    def test_a_worker_that_hits_the_limit_pauses_the_run_and_keeps_its_work(self):
        runner = self.approved()
        self.switch("limit-worker")
        result = self.run_jobs(runner)
        self.assertEqual(result["status"], "paused_for_limits")
        pause = result["pause"]
        self.assertEqual((pause["reason"], pause["account"], pause["limit"]), ("limit_hit", "claude", "session"))
        self.assertEqual(datetime.fromisoformat(pause["resets_at"]), local(15, 45))
        self.assertEqual(result["attempts"], [])  # not counted, not failed, not reviewed
        active = runner.state()["active"]
        self.assertIn("paused", active)
        self.assertNotIn("review", active)
        self.assertEqual([call["outcome"] for call in active["calls"]], ["limit"])
        workspace = runner.attempt_dir(active) / "workspace"
        self.assertEqual((workspace / "app.js").read_text(), 'export const loading = "half";\n')
        self.assertTrue((runner.root / active["calls"][0]["log"]).is_file())
        self.assertEqual(runner.status()["status"], "paused_for_limits")
        # The hit is a reading of 100 % for that limit, at that time.
        [reading] = self.readings()
        self.assertEqual((reading["session"], reading["source"], reading["limit"]), (100, "limit", "session"))
        self.assertEqual(datetime.fromisoformat(reading["resets_at"]), local(15, 45))

    def test_a_predicted_reset_is_kept_with_the_hit_so_the_guard_counts_from_it(self):
        # Review round 3 note on #135: with no time in the message, the guard's prediction is the reset.
        from builder.brains.base import Limit
        from builder.pause import hit
        brain = Brain("claude-code", ADAPTERS["claude-code"])
        log = self.root / "call.log"
        log.write_text(json.dumps({"type": "result", "is_error": True, "result": "You've hit your session limit"}))
        with mock.patch("builder.usage.next_reset", return_value=local(14)), \
                mock.patch.object(ADAPTERS["claude-code"], "limit_hit", return_value=Limit("session", None, "t")):
            pause = hit(brain, 1, log, "The call", now=local(12))
        self.assertEqual(datetime.fromisoformat(pause["resets_at"]), local(14))
        [reading] = self.readings()
        self.assertEqual(datetime.fromisoformat(reading["resets_at"]), local(14))

    def test_before_the_reset_the_next_run_starts_nothing(self):
        runner = self.approved()
        self.switch("limit-worker")
        self.run_jobs(runner)
        result = self.run_jobs(runner, clock=Clock(local(13)))
        self.assertEqual(result["status"], "paused_for_limits")
        self.assertEqual(len(self.worker_calls()), 1)

    def test_on_the_host_the_next_run_continues_in_a_fresh_session_given_the_kept_work(self):
        runner = self.approved()
        self.switch("limit-worker")
        self.run_jobs(runner)
        result = self.run_jobs(runner, clock=Clock(local(16)))
        self.assertEqual(result["status"], "complete", result)
        [attempt] = result["attempts"]
        self.assertEqual(attempt["outcome"], "accepted")
        self.assertEqual([call["outcome"] for call in attempt["calls"]], ["limit"])
        _, second = self.worker_calls()
        self.assertNotIn("--resume", second["argv"])
        self.assertIn("app.js", second["prompt"])  # its diff against the attempt's start
        self.assertIn('"half"', second["prompt"])
        self.assertIn(LIMIT_TEXT, second["prompt"])  # the last summary

    def test_in_a_sandbox_the_next_run_resumes_the_same_session_then_gates_and_review_run(self):
        runner = self.approved()
        sandbox = HostSandbox(self.bin)
        self.switch("limit-worker")
        with mock.patch("builder.sandbox.secrets.keychain", return_value="token"):
            self.assertEqual(self.run_jobs(runner, sandbox)["status"], "paused_for_limits")
            active = runner.state()["active"]
            session = active["paused"]["session"]
            self.assertTrue((runner.root / session["folder"]).is_dir())
            self.assertTrue(any((runner.root / session["folder"]).rglob(session["id"] + ".jsonl")))
            result = self.run_jobs(runner, sandbox, clock=Clock(local(16)))
        self.assertEqual(result["status"], "complete", result)
        first, second = self.worker_calls()
        self.assertEqual(first["argv"][first["argv"].index("--session-id") + 1], session["id"])
        self.assertEqual(second["argv"][second["argv"].index("--resume") + 1], session["id"])
        strip = lambda argv: [item for index, item in enumerate(argv) if item not in ("--session-id", "--resume")
                              and argv[index - 1] not in ("--session-id", "--resume")]
        self.assertEqual(strip(first["argv"]), strip(second["argv"]))  # the same tool flags
        self.assertIn("limit has reset", second["prompt"])
        self.assertLess(len(second["prompt"]), 2000)
        operations = [job.operation for job in sandbox.jobs]
        self.assertEqual(operations.count("worker"), 2)
        self.assertIn("check", operations[operations.index("worker", 1):])  # gates on the resumed work
        self.assertEqual(operations[-1], "reviewer")
        self.assertEqual(result["attempts"][0]["review"]["verdict"], "approve")

    def test_the_command_line_reports_the_pause_and_exits_3(self):
        _, command = self.plan()
        self.approve(command)
        self.switch("limit-worker")
        result = command("run", "--brain", "claude-code", "--trust-host", code=3)
        self.assertEqual((result["status"], result["pause"]["reason"]), ("paused_for_limits", "limit_hit"))
        self.switch("limit-worker")
        other, command = self.plan()
        result = command("draft-design", "--brain", "claude-code", "--trust-host", code=3)
        self.assertEqual(result["pause"]["limit"], "session")
        self.assertTrue((Runner(other).control / "rounds" / "designer" / "round.json").is_file())

    def test_a_resumed_call_keeps_the_dependency_cache_and_the_worker_notes(self):
        runner = self.approved()
        sandbox = HostSandbox(self.bin)
        cache = runner.control / "cache"
        prepared = {"ok": True, "steps": [], "cache": cache, "reason": "", "skipped": ""}
        self.switch("limit-worker")
        with mock.patch("builder.sandbox.secrets.keychain", return_value="token"), \
                mock.patch("builder.worker_dependencies.prepare", return_value=prepared) as prepare:
            cache.mkdir(parents=True)
            self.run_jobs(runner, sandbox)
            held = runner.state()["active"]["paused"]
            self.assertEqual(held["dependencies"], str(cache))
            self.assertIn("no network", held["notes"])
            # The kept session is too large to resume: a fresh session gets the notes again.
            with mock.patch("builder.pause.RESUME_BYTES", 0):
                result = self.run_jobs(runner, sandbox, clock=Clock(local(16)))
        self.assertEqual(result["status"], "complete", result)
        self.assertEqual(prepare.call_count, 1)  # prepared once, for the attempt
        workers = [job for job in sandbox.jobs if job.operation == "worker"]
        self.assertEqual([target for job in workers for _, target, _ in job.mounts].count("/cache"), 2)
        last = self.worker_calls()[-1]
        self.assertNotIn("--resume", last["argv"])
        self.assertIn("--session-id", last["argv"])
        self.assertIn("no network", last["prompt"])
        self.assertIn("continuing work a plan limit stopped", last["prompt"])

    def test_a_resume_that_was_interrupted_before_it_returned_does_not_block_the_next_run(self):
        # Review round 1 on #135: a fresh-session resume that never returned left its folder behind.
        runner = self.approved()
        sandbox = HostSandbox(self.bin)
        self.switch("limit-worker")
        with mock.patch("builder.sandbox.secrets.keychain", return_value="token"), \
                mock.patch("builder.pause.RESUME_BYTES", 0):
            self.run_jobs(runner, sandbox)
            with mock.patch("builder.runner.launch", side_effect=OSError("Docker is not running")), \
                    self.assertRaises(OSError):
                self.run_jobs(runner, sandbox, clock=Clock(local(16)))
            self.assertIn("paused", runner.state()["active"])
            result = self.run_jobs(runner, sandbox, clock=Clock(local(16)))
        self.assertEqual(result["status"], "complete", result)

    def test_an_exploratory_session_stopped_on_a_limit_runs_again_before_the_review(self):
        # Review round 1 on #135: the resumed run went straight to the review.
        runner = self.approved()
        sessions = []

        def explore(runner, brain, launcher, trust_host, state=None):
            sessions.append(brain.name)
            if len(sessions) == 1:
                raise LimitReached({"reason": "limit_hit", "account": "claude", "limit": "session",
                                    "resets_at": local(15, 45).isoformat(), "message": "QA stopped on the limit"})
            return {}

        with mock.patch("builder.exploratory.why_not", return_value=None), \
                mock.patch("builder.exploratory.explore", side_effect=explore):
            result = self.run_jobs(runner, explore=True)
            self.assertEqual(result["status"], "paused_for_limits")
            self.assertEqual(runner.state()["active"]["paused"]["stage"], "explore")
            self.assertEqual(self.run_jobs(runner, explore=True)["status"], "paused_for_limits")  # before the reset
            result = self.run_jobs(runner, clock=Clock(local(16)), explore=True)
        self.assertEqual(result["status"], "complete", result)
        self.assertEqual(len(sessions), 2)
        self.assertEqual(result["attempts"][0]["review"]["verdict"], "approve")

    def test_a_kept_session_is_pruned_to_its_transcripts_before_it_resumes(self):
        runner = self.approved()
        sandbox = HostSandbox(self.bin)
        self.switch("limit-worker")
        with mock.patch("builder.sandbox.secrets.keychain", return_value="token"):
            self.run_jobs(runner, sandbox)
            folder = runner.root / runner.state()["active"]["paused"]["session"]["folder"]
            (folder / "settings.json").write_text('{"hooks": {}}')
            (folder / "agents").mkdir()
            result = self.run_jobs(runner, sandbox, clock=Clock(local(16)))
        self.assertEqual(result["status"], "complete", result)
        self.assertIn("--resume", self.worker_calls()[-1]["argv"])
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ["projects"])

    def test_a_held_attempt_is_not_resumed_on_another_adapter(self):
        runner = self.approved()
        self.switch("limit-worker")
        self.run_jobs(runner)
        result = self.run_jobs(runner, clock=Clock(local(16)), brain="codex")
        first = result["attempts"][0]
        self.assertEqual(first["outcome"], "interrupted")
        self.assertIn("changed from claude-code to codex", first["reason"])
        self.assertEqual(result["attempts"][1]["adapter"], "codex")  # a new attempt on the new brain

    def test_a_changed_plan_digest_is_never_resumed(self):
        runner = self.approved()
        self.switch("limit-worker")
        self.run_jobs(runner)
        state = runner.state()
        state["active"]["paused"]["digest"] = "0" * 64
        runner.save(state)
        result = self.run_jobs(runner, clock=Clock(local(16)))
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["attempts"][0]["outcome"], "interrupted")
        self.assertIn("digest", result["attempts"][0]["reason"])
        self.assertNotIn("app.js", self.worker_calls()[-1]["prompt"].split("Job J1")[0])

    def test_a_review_that_hits_the_limit_is_no_verdict_and_resumes_next_run(self):
        runner = self.approved()
        self.switch("limit-review")
        result = self.run_jobs(runner)
        self.assertEqual(result["status"], "paused_for_limits")
        self.assertEqual(result["pause"]["reason"], "limit_hit")
        active = runner.state()["active"]
        self.assertIn("review", active)
        self.assertNotIn("verdict", active["review"])
        self.assertEqual(result["attempts"], [])
        result = self.run_jobs(runner, clock=Clock(local(16)))
        self.assertEqual(result["status"], "complete")
        self.assertEqual(len(self.worker_calls()), 1)
        self.assertEqual(result["attempts"][0]["review"]["verdict"], "approve")
        self.assertIsNone(runner.run_clock)  # the run's (fake) clock does not outlive the run

    def test_run_wait_sleeps_until_the_reset_and_continues(self):
        runner = self.approved()
        self.switch("limit-worker")
        clock = Clock(local(12))
        result = self.run_jobs(runner, clock=clock, wait=True)
        self.assertEqual(result["status"], "complete")
        self.assertGreaterEqual(clock(), local(15, 47))
        self.assertLess(clock(), local(15, 50))
        self.assertEqual(len(self.worker_calls()), 2)

    def test_run_wait_stops_at_an_owner_step_and_says_what_it_is(self):
        runner = self.approved()
        self.switch("limit-worker", "advisory-review")
        result = self.run_jobs(runner, wait=True)
        self.assertEqual(result["status"], "awaiting_decision")
        self.assertIn("F1", result["waiting_for_owner"])
        self.assertEqual(len(self.notes), 1)
        self.assertIn("F1", self.notes[0])

    def test_run_wait_with_no_reset_time_waits_for_a_fresh_reading(self):
        clock = Clock(local(12))
        rows = []

        def sleep(seconds):
            clock.sleep(seconds)
            rows.append({"kind": "reading", "account": "claude", "session": 3, "week": 10,
                         "at": clock().isoformat(timespec="seconds")})

        with mock.patch("builder.usage.entries", side_effect=lambda *a: list(rows)):
            wait_for({"account": "claude", "resets_at": None, "at": local(12).isoformat()}, clock=clock, sleep=sleep)
        self.assertEqual(len(rows), 1)

    def test_wait_without_a_reset_or_an_account_refuses_to_loop(self):
        with self.assertRaises(BuilderError):
            wait_for({"resets_at": None}, clock=Clock(local(12)), sleep=lambda _: None)

    def test_an_adapter_with_no_limit_text_fails_the_attempt_as_today(self):
        runner = self.approved()
        result = self.run_jobs(runner, brain="codex")
        attempt = result["attempts"][0]
        self.assertEqual((attempt["outcome"], attempt["failure_kind"]), ("worker_failed", "provider"))
        self.assertNotIn("paused", attempt)
        self.assertEqual(self.readings(), [])

    def test_the_guard_counts_a_window_from_zero_once_a_recorded_hit_has_reset(self):
        rows = [{"kind": "reading", "account": "claude", "session": 100, "week": 20, "at": local(12).isoformat(),
                 "source": "limit", "limit": "session", "resets_at": local(15, 45).isoformat()}]
        self.assertEqual(usage.reading_base(rows[0], "session", rows, "claude", local(13)),
                         (100, rows[0]["at"]))
        self.assertEqual(usage.reading_base(rows[0], "session", rows, "claude", local(16)),
                         (0.0, rows[0]["resets_at"]))
        self.assertEqual(usage.reading_base(rows[0], "week", rows, "claude", local(16)), (20, rows[0]["at"]))
        self.assertEqual(usage.next_reset(rows, "claude", "session", local(13)), local(15, 45))

    def test_a_session_hit_never_hides_the_weeks_usage_since_the_owners_reading(self):
        # Review round 2 on #135: the hit's copied week value became the week's last reading.
        monday = local(12) - timedelta(days=2)
        owner = {"kind": "reading", "account": "claude", "session": 10, "week": 40, "at": monday.isoformat()}
        hit = {"kind": "reading", "account": "claude", "session": 100, "week": 40, "at": local(12).isoformat(),
               "source": "limit", "limit": "session", "resets_at": local(15, 45).isoformat()}
        rows = [owner, hit]
        self.assertIs(usage.last_reading(rows, "claude", "week"), owner)
        self.assertIs(usage.last_reading(rows, "claude", "session"), hit)
        self.assertIs(usage.last_reading(rows, "claude"), owner)
        self.assertIsNone(usage.last_reading([hit], "claude", "week"))  # no owner reading: no week base
        self.assertIsNone(usage.next_reset(rows + [{**owner, "week": 41, "at": local(13).isoformat()}],
                                           "claude", "week", local(13)))


class PlanningRoundTests(LimitRunBase):
    """A planning-stage writer stopped on a limit or its time limit keeps its round; the next resumes it."""

    def setUp(self):
        super().setUp()
        self.stand_ins()
        self.notes = []
        project, _ = self.plan()
        self.runner = Runner(project)
        self.brain = Brain("claude-code", ADAPTERS["claude-code"], "claude-opus-5-5")

    def design(self, launcher=None, **options):
        from builder.design import draft_design
        return draft_design(self.runner, self.brain, launcher, launcher is None, **options)

    def kept(self, role):
        return self.runner.control / "rounds" / role

    def test_a_design_round_stopped_on_a_limit_keeps_its_work_and_the_next_round_resumes_it(self):
        self.switch("limit-worker")
        with self.assertRaises(LimitReached) as caught:
            self.design()
        self.assertEqual(caught.exception.pause["limit"], "session")
        self.assertTrue((self.kept("designer") / "workspace" / "plan" / "design" / "one.md").is_file())
        self.assertFalse((self.runner.root / "plan" / "design").exists())  # nothing copied yet
        result = self.design()
        self.assertEqual(result["changed"], ["plan/design/one.md", "plan/design/two.md"])
        self.assertEqual((self.runner.root / "plan" / "design" / "two.md").read_text(), "second half, after one.md\n")
        self.assertFalse(self.kept("designer").exists())
        self.assertIn("plan/design/one.md", self.worker_calls()[-1]["prompt"])

    def test_a_design_round_that_timed_out_is_kept_and_resumed_in_its_session(self):
        sandbox = HostSandbox(self.bin)
        self.switch("hang-worker")
        with mock.patch("builder.sandbox.secrets.keychain", return_value="token"):
            with self.assertRaisesRegex(BuilderError, "kept"):
                self.design(sandbox, timeout=2)
            meta = json.loads((self.kept("designer") / "round.json").read_text())
            result = self.design(sandbox)
        self.assertEqual(result["changed"], ["plan/design/one.md", "plan/design/two.md"])
        last = self.worker_calls()[-1]
        self.assertEqual(last["argv"][last["argv"].index("--resume") + 1], meta["session"])

    def test_a_kept_design_round_is_dropped_when_the_owner_gives_a_new_task(self):
        self.switch("limit-worker")
        with self.assertRaises(LimitReached):
            self.design(task="Direction A")
        result = self.design(task="Direction B")
        self.assertEqual(result["changed"], ["plan/design/one.md", "plan/design/two.md"])
        self.assertNotIn("continuing", self.worker_calls()[-1]["prompt"])
        self.assertIn("Direction B", self.worker_calls()[-1]["prompt"])

    def test_a_kept_round_is_dropped_when_the_plan_changed_since(self):
        self.switch("limit-worker")
        with self.assertRaises(LimitReached):
            self.design()
        (self.runner.root / "plan" / "product.md").write_text("Changed by the owner.\n")
        result = self.design()
        self.assertEqual(result["changed"], ["plan/design/one.md", "plan/design/two.md"])
        self.assertEqual((self.runner.root / "plan" / "design" / "two.md").read_text(), "second half, after one.md\n")
        self.assertNotIn("continuing", self.worker_calls()[-1]["prompt"])

    def test_a_qa_round_stopped_on_a_limit_keeps_its_work_and_the_next_round_resumes_it(self):
        from builder.qa import draft_checks
        self.switch("limit-worker")
        with self.assertRaises(LimitReached):
            draft_checks(self.runner, self.brain, None, True)
        self.assertTrue((self.kept("qa") / "workspace" / "checks" / "one.md").is_file())
        result = draft_checks(self.runner, self.brain, None, True)
        self.assertEqual(result["changed"], ["checks/one.md", "checks/two.md"])


def limit_launch(brain, operation, launcher, trust_host, *, log, **kwargs):
    """A launch that stopped on Claude Code's limit text."""
    Path(log).write_text(json.dumps({"type": "result", "is_error": True, "result": LIMIT_TEXT}))
    return 1


class CritiqueLimitTests(unittest.TestCase):
    setUp = test_planning.PlanningTests.setUp
    full = test_planning.PlanningTests.full
    write = test_planning.PlanningTests.write

    def test_a_critique_stopped_on_a_limit_spends_no_critique(self):
        from builder.planning import review_plan
        self.full()
        state = Path(self.temp.name) / "state"
        with mock.patch.dict(os.environ, {"VESPER_STATE_DIR": str(state)}), \
                mock.patch("builder.brains.command"), \
                mock.patch("builder.brains.launch", side_effect=limit_launch):
            with self.assertRaises(LimitReached) as caught:
                review_plan(self.runner, brain=Brain("claude-code", ADAPTERS["claude-code"]), trust_host=True)
            [reading] = [row for row in usage.entries() if row["kind"] == "reading"]
        self.assertEqual(caught.exception.pause["limit"], "session")
        self.assertEqual(reading["session"], 100)
        history = json.loads((self.runner.control / "plan-critique-attempts.json").read_text())
        self.assertEqual(set(history.values()), {0})


class DoctorTests(unittest.TestCase):
    def test_doctor_says_which_brains_can_pause_on_a_limit(self):
        import tempfile

        import test_setup_doctor

        from builder.doctor import doctor
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            config = home / ".config" / "vesper" / "config.toml"
            config.parent.mkdir(parents=True)
            config.write_text('[sandbox]\nbackend = "none"\n[brains.strong]\nuse = "claude-code"\n'
                              '[brains.reviewer]\nuse = "codex"\n')
            env = {"PATH": folder, "HOME": folder, "VESPER_STATE_DIR": str(home / "state")}
            report = doctor(call=False, probe=test_setup_doctor.FakeProbe(env))
        checks = {item["check"]: item for item in report["checks"]}
        self.assertEqual(checks["brain strong: plan limits"]["status"], "ok")
        warning = checks["brain reviewer: plan limits"]
        self.assertEqual(warning["status"], "warn")
        self.assertIn("no recorded", warning["detail"])


if __name__ == "__main__":
    unittest.main()
