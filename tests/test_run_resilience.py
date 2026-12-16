"""Runs survive a sleeping Mac; a timed-out review is retried (P4-T13, finding 71)."""
import json
import os
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
import test_rc1

from builder.brains import Selection
from builder.runner import Runner

EVIDENCE = ("requirements", "correctness", "scope", "tests", "maintainability", "security")

# A stand-in `claude`: as a worker it fixes the spinner; as a reviewer it hangs (prints
# nothing, so the call ends with no reply) while fewer reviews than the number in
# `hang-reviews` have been made, then approves.
CLAUDE = """
import json, sys, time
from pathlib import Path
HERE = Path(sys.argv[0]).parent.parent
prompt = sys.stdin.read()
if not Path('review.json').is_file():
    Path('app.js').write_text('export const loading = false;\\n')
    print(json.dumps({'type': 'result', 'result': 'Fixed the spinner.'}))
    raise SystemExit(0)
count = HERE / 'reviews'
made = int(count.read_text()) if count.is_file() else 0
count.write_text(str(made + 1))
hang = HERE / 'hang-reviews'
if made < (int(hang.read_text()) if hang.is_file() else 0):
    time.sleep(120)
packet = json.loads(Path('review.json').read_text())
report = {key: packet[key] for key in ('attempt_id', 'base_digest', 'candidate_digest')}
report.update(verdict='approve', summary='Independently verified the candidate.', findings=[],
              evidence={key: 'Read the diff and the gate result.' for key in EVIDENCE_KEYS})
print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': False, 'result': json.dumps(report)}),
      flush=True)
if (HERE / 'hang-after-reply').is_file():
    time.sleep(120)
""".replace("EVIDENCE_KEYS", repr(EVIDENCE))

# A stand-in `caffeinate`: records its pid and arguments, then waits to be stopped.
CAFFEINATE = """#!/bin/sh
echo "$$ $*" > "$(dirname "$0")/../caffeinate.txt"
exec sleep 600
"""


class RunResilienceBase(unittest.TestCase):
    setUp = test_rc1.TeamTests.setUp
    cli = test_rc1.TeamTests.cli
    git = test_rc1.TeamTests.git
    plan = test_rc1.TeamTests.plan
    approve = test_rc1.TeamTests.approve

    def stand_ins(self, caffeinate=False):
        bin_dir = self.root / "bin"
        bin_dir.mkdir(exist_ok=True)
        claude = bin_dir / "claude"
        claude.write_text(f"#!{sys.executable}\n" + CLAUDE)
        claude.chmod(0o700)
        if caffeinate:
            stub = bin_dir / "caffeinate"
            stub.write_text(CAFFEINATE)
            stub.chmod(0o700)
        self.env["PATH"] = str(bin_dir) + os.pathsep + self.env["PATH"]

    def reviewer_calls(self):
        ledger = Path(self.env["VESPER_STATE_DIR"]) / "usage.jsonl"
        return [call for call in map(json.loads, ledger.read_text().splitlines()) if call["role"] == "reviewer"]


class KeepAwakeTests(RunResilienceBase):
    """On macOS, `run` holds a power assertion (caffeinate) while it works, and only then."""

    def run_in_process(self, platform, path=None):
        project, command = self.plan()
        self.approve(command)
        env = {**self.env, **({"PATH": path} if path is not None else {})}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, "platform", platform):
            result = Runner(project).run(Selection(worker="claude-code"), None, trust_host=True)
        self.assertEqual(result["status"], "complete")

    def test_run_on_macos_keeps_the_mac_awake_until_it_returns(self):
        self.stand_ins(caffeinate=True)
        self.run_in_process("darwin")
        pid, *argv = (self.root / "caffeinate.txt").read_text().split()
        self.assertEqual(argv, ["-i", "-s", "-w", str(os.getpid())])
        with self.assertRaises(ProcessLookupError):
            os.kill(int(pid), 0)  # stopped and reaped when run returned

    def test_run_on_linux_does_not_start_caffeinate(self):
        self.stand_ins(caffeinate=True)
        self.run_in_process("linux")
        self.assertFalse((self.root / "caffeinate.txt").exists())

    def test_run_without_caffeinate_warns_once_and_completes(self):
        self.stand_ins()
        # Only the stand-in agent CLI and the tools a run needs; no caffeinate anywhere.
        tools = self.root / "tools"
        tools.mkdir()
        for name in ("git", "sh"):
            (tools / name).symlink_to(shutil.which(name))
        with mock.patch("sys.stderr") as stderr:
            self.run_in_process("darwin", path=os.pathsep.join([str(self.root / "bin"), str(tools)]))
        said = "".join(call.args[0] for call in stderr.write.call_args_list)
        self.assertEqual(said.count("caffeinate"), 1, said)
        self.assertFalse((self.root / "caffeinate.txt").exists())

    def test_other_commands_do_not_keep_the_mac_awake(self):
        # Nowhere but run: a review of the candidate on its own, for one, never starts caffeinate.
        self.stand_ins(caffeinate=True)
        project, command = self.plan()
        self.approve(command)
        attempt = command("prepare")
        (Path(attempt["workspace"]) / "app.js").write_text("export const loading = false;\n")
        command("submit", attempt["id"])
        with mock.patch.dict(os.environ, self.env, clear=True), mock.patch.object(sys, "platform", "darwin"):
            result = Runner(project).review_candidate(brain=Selection(reviewer="claude-code").reviewer(),
                                                      trust_host=True)
        self.assertEqual(result["outcome"], "accepted")
        self.assertFalse((self.root / "caffeinate.txt").exists())


class TimedOutReviewTests(RunResilienceBase):
    """A review that hit its limit with no reply is launched once more in the same run."""
    RUN = ("run", "--brain", "claude-code", "--trust-host", "--review-timeout", "3")

    def test_a_review_that_times_out_once_is_retried_and_completes(self):
        self.stand_ins()
        (self.root / "hang-reviews").write_text("1")
        _, command = self.plan()
        self.approve(command)
        result = command(*self.RUN)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(len(result["attempts"]), 1)  # a timed-out review is not an attempt
        attempt = result["attempts"][-1]
        self.assertEqual(attempt["review"]["verdict"], "approve")
        self.assertIn("timed out after 3 s", " ".join(attempt["warnings"]))
        self.assertEqual(len(self.reviewer_calls()), 2)  # both calls are in the ledger

    def test_a_review_that_times_out_twice_leaves_the_candidate_pending(self):
        self.stand_ins()
        (self.root / "hang-reviews").write_text("2")
        _, command = self.plan()
        self.approve(command)
        said = command(*self.RUN, code=2)
        self.assertIn("timed out twice", said)
        self.assertIn("after 3 s, then again after 3 s", said)
        self.assertIn("Tested candidate remains pending", said)
        status = command("status")
        self.assertEqual(status["status"], "awaiting_review")
        self.assertNotIn("verdict", status["active"]["review"])
        self.assertEqual(status["attempts"], [])
        self.assertEqual(len(self.reviewer_calls()), 2)
        # A second run that times out twice again adds no new warnings to the same candidate.
        (self.root / "reviews").write_text("0")
        self.assertIn("timed out twice", command(*self.RUN, code=2))
        warnings = command("status")["active"]["warnings"]
        self.assertEqual(len([text for text in warnings if "timed out" in text]), 2, warnings)
        # The next run reviews the same candidate again and, the reviewer back, completes it.
        (self.root / "hang-reviews").write_text("0")
        self.assertEqual(command(*self.RUN)["status"], "complete")

    def test_a_review_that_wrote_a_reply_before_timing_out_is_not_retried(self):
        self.stand_ins()
        (self.root / "hang-after-reply").write_text("")
        _, command = self.plan()
        self.approve(command)
        said = command(*self.RUN, code=2)
        self.assertIn("exited 124. Tested candidate remains pending.", said)
        self.assertNotIn("timed out twice", said)
        self.assertEqual(len(self.reviewer_calls()), 1)

    def test_review_candidate_alone_does_not_retry(self):
        self.stand_ins()
        (self.root / "hang-reviews").write_text("1")
        _, command = self.plan()
        self.approve(command)
        attempt = command("prepare")
        (Path(attempt["workspace"]) / "app.js").write_text("export const loading = false;\n")
        command("submit", attempt["id"])
        said = command("review-candidate", "--brain", "claude-code", "--trust-host", "--review-timeout", "3", code=2)
        self.assertIn("exited 124. Tested candidate remains pending.", said)
        self.assertEqual(len(self.reviewer_calls()), 1)


if __name__ == "__main__":
    unittest.main()
