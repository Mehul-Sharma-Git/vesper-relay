import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)

ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, str(ROOT / "build_local.py")]


def host_config(directory):
    """A private config that runs gates and brains on the host (sandbox none, which warns):
    these tests use stand-in CLIs and trusted fixture gates, and need no container engine."""
    path = Path(directory) / "vesper-test-config.toml"
    path.write_text('[sandbox]\nbackend = "none"\n')
    return str(path)


class BuilderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        environ = mock.patch.dict(os.environ, {"VESPER_CONFIG": host_config(temp.name)})
        environ.start()
        self.addCleanup(environ.stop)
        self.project = Path(temp.name) / "project"
        self.command("init", "--idea", "Write two files")
        (self.project / "plan" / "product.md").write_text("# Approved idea\n")
        (self.project / "plan" / "design.md").write_text("# CLI behavior\n")
        (self.project / "plan" / "architecture.md").write_text("# File layout\n")
        (self.project / "plan" / "decisions.md").write_text("# Delegated choices\n")
        (self.project / "checks" / "first.py").write_text(
            "from pathlib import Path\nimport sys\n"
            "assert (Path(sys.argv[1]) / 'first.txt').read_text() == 'one'\n")
        (self.project / "checks" / "last.py").write_text(
            "from pathlib import Path\nimport sys\n"
            "assert (Path(sys.argv[1]) / 'second.txt').read_text() == 'two'\n")
        self.plan = {
            "title": "Fixture", "delivery": "local CLI",
            "requirements": [{"id": "R1", "description": "two files", "checks": ["G1", "G2"]}],
            "checks": [{"id": "G1", "script": "first.py"}, {"id": "G2", "script": "last.py"}],
            "jobs": [
                {"id": "J1", "role": "backend", "goal": "write first", "paths": ["first.txt"],
                 "depends_on": [], "checks": ["G1"], "max_attempts": 3},
                {"id": "J2", "role": "frontend", "goal": "write second", "paths": ["second.txt"],
                 "depends_on": ["J1"], "checks": ["G2"], "max_attempts": 3},
            ]
        }
        self.write_plan()

    def write_plan(self):
        (self.project / "plan" / "contract.json").write_text(json.dumps(self.plan))

    def args(self, *args):
        return [*CLI, "--project", str(self.project), *args]

    def command(self, *args, code=0, env=None):
        result = subprocess.run(self.args(*args), capture_output=True, text=True, env=env, check=False)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout) if result.stdout else result.stderr

    def approve(self):
        review = self.command("review", "--json")
        self.command("approve", "--digest", review["digest"])

    def candidate(self, job):
        attempt = self.command("prepare")
        self.assertEqual(attempt["job"], job)
        return attempt, Path(attempt["workspace"])

    def test_approval_requires_exact_review_and_blocks_jobs(self):
        self.command("prepare", code=2)
        digest = self.command("review", "--json")["digest"]
        (self.project / "plan" / "design.md").write_text("changed")
        self.command("approve", "--digest", digest, code=2)
        self.approve()
        (self.project / "checks" / "first.py").write_text("raise SystemExit(0)\n")
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("wrong")
        self.command("submit", attempt["id"], code=1)
        self.assertEqual(self.command("status")["completed"], [])

    def test_rejects_cyclic_jobs_and_uncovered_requirements(self):
        self.plan["jobs"][0]["depends_on"] = ["J2"]
        self.write_plan()
        self.assertIn("cycle", self.command("review", code=2))
        self.plan["jobs"][0]["depends_on"] = []
        self.plan["requirements"][0]["checks"] = []
        self.write_plan()
        self.command("review", code=2)

    def test_rejects_out_of_scope_and_symlink_then_promotes_only_verified_files(self):
        self.approve()
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("one")
        (workspace / "second.txt").write_text("bypass")
        self.command("submit", attempt["id"], code=1)
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").symlink_to("/etc/passwd")
        self.command("submit", attempt["id"], code=1)
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("one")
        self.command("submit", attempt["id"])
        self.assertEqual(self.command("status")["completed"], ["J1"])
        (workspace / "first.txt").write_text("later")
        attempt, workspace = self.candidate("J2")
        self.assertEqual((workspace / "first.txt").read_text(), "one")
        (workspace / "second.txt").write_text("two")
        self.command("submit", attempt["id"])
        state = self.command("status")
        self.assertEqual(state["completed"], ["J1", "J2"])
        self.assertEqual(state["status"], "complete")
        self.assertEqual([item["id"] for item in state["attempts"][-1]["checks"]], ["G1", "G2"])

    def test_rejects_out_of_scope_directory_changes(self):
        (self.project / "seed" / "protected").mkdir()
        self.approve()
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("one")
        (workspace / "protected").chmod(0o777)
        (workspace / "unexpected").mkdir()
        result = self.command("submit", attempt["id"], code=1)
        self.assertIn("protected", result["reason"])
        self.assertIn("unexpected", result["reason"])

    def test_a_gates_writes_stay_in_its_own_copy(self):
        # Each gate writes only its own throwaway copy (P4-G finding 107): the next gate and the
        # snapshot see the candidate as submitted.
        (self.project / "checks" / "first.py").write_text(
            "from pathlib import Path\nimport sys\n"
            "(Path(sys.argv[1]) / 'second.txt').write_text('temporary')\n")
        (self.project / "checks" / "last.py").write_text(
            "from pathlib import Path\nimport sys\n"
            "assert (Path(sys.argv[1]) / 'second.txt').read_text() == 'two'\n")
        self.plan["jobs"] = [dict(self.plan["jobs"][0], paths=["first.txt", "second.txt"], checks=["G1", "G2"])]
        self.write_plan()
        self.approve()
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("one")
        (workspace / "second.txt").write_text("two")
        result = self.command("submit", attempt["id"])
        self.assertEqual([check["id"] for check in result["checks"]], ["G1", "G2"])
        self.assertEqual(result["outcome"], "accepted", result.get("reason"))
        self.assertEqual((Path(self.command("status")["snapshot"]) / "second.txt").read_text(), "two")

    def test_retry_grant_is_explicit_and_preserves_failed_attempt(self):
        self.plan["jobs"][0]["max_attempts"] = 1
        self.write_plan()
        self.approve()
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("wrong")
        self.command("submit", attempt["id"], code=1)
        self.assertEqual(self.command("status", code=1)["status"], "blocked")
        self.command("prepare", code=2)
        self.command("retry", "--reason", "Fixed local provider login")
        replacement, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("one")
        self.command("submit", replacement["id"])
        state = self.command("status")
        self.assertEqual([item["outcome"] for item in state["attempts"]], ["rejected", "accepted"])
        self.assertEqual(state["retry_grants"][0]["reason"], "Fixed local provider login")

    def say_what_first_got(self):
        (self.project / "checks" / "first.py").write_text(
            "from pathlib import Path\nimport sys\n"
            "text = (Path(sys.argv[1]) / 'first.txt').read_text()\n"
            "assert text == 'one', 'first.txt held ' + text\n")

    def test_retry_starts_from_the_last_candidate_and_carries_every_reason(self):
        # P1-G run 4 (finding 48): retries rewrote from the empty base and were told only the
        # last failure, so each fix undid the one before.
        self.say_what_first_got()
        self.approve()
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("draft-1")
        self.command("submit", attempt["id"], code=1)
        attempt, workspace = self.candidate("J1")
        self.assertEqual((workspace / "first.txt").read_text(), "draft-1")
        (workspace / "first.txt").write_text("draft-2")
        self.command("submit", attempt["id"], code=1)
        attempt, workspace = self.candidate("J1")
        self.assertEqual((workspace / "first.txt").read_text(), "draft-2")
        brief = Path(attempt["brief"]).read_text()
        self.assertIn("first.txt held draft-1", brief)
        self.assertIn("first.txt held draft-2", brief)
        self.assertLess(brief.index("Attempt 1 (failed a gate)"), brief.index("Attempt 2 (failed a gate)"))
        self.assertIn("starts from attempt 2's files", brief)
        (workspace / "first.txt").write_text("one")
        self.command("submit", attempt["id"])
        self.assertEqual(self.command("status")["completed"], ["J1"])

    def test_retry_skips_an_attempt_that_left_no_checked_candidate(self):
        self.say_what_first_got()
        self.approve()
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("draft-1")
        self.command("submit", attempt["id"], code=1)
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("draft-2")
        (workspace / "second.txt").write_text("out of scope")
        self.command("submit", attempt["id"], code=1)
        attempt, workspace = self.candidate("J1")
        self.assertEqual((workspace / "first.txt").read_text(), "draft-1")
        self.assertFalse((workspace / "second.txt").exists())
        brief = Path(attempt["brief"]).read_text()
        self.assertIn("starts from attempt 1's files", brief)
        self.assertIn("first.txt held draft-1", brief)
        self.assertIn("Changes outside job scope: second.txt", brief)

    def test_history_stays_within_its_limit(self):
        from builder.runner import HISTORY_LIMIT, attempt_history
        for count in (1, 2, 20):
            previous = [{"outcome": "rejected", "failure_kind": "check", "reason": "x" * 50_000}] * count
            text = attempt_history(previous)
            self.assertLessEqual(len(text), HISTORY_LIMIT + 60 * count)
            self.assertEqual(text.count("Attempt "), count)

    def test_changed_earlier_candidate_is_not_carried(self):
        self.approve()
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("draft-1")
        self.command("submit", attempt["id"], code=1)
        earlier = self.command("status")["attempts"][0]["candidate"]
        (self.project / earlier["path"] / "first.txt").write_text("changed after the check")
        attempt, workspace = self.candidate("J1")
        self.assertFalse((workspace / "first.txt").exists())
        self.assertIn("starts from the accepted version", Path(attempt["brief"]).read_text())

    def test_workers_get_a_copy_of_the_gates_that_never_decides_or_ships(self):
        self.approve()
        attempt, workspace = self.candidate("J1")
        gates = workspace / ".vesper-gates"
        self.assertEqual((gates / "first.py").read_text(), (self.project / "checks" / "first.py").read_text())
        brief = Path(attempt["brief"]).read_text()
        self.assertIn("G1: python3 -I -B .vesper-gates/first.py CANDIDATE", brief)
        self.assertNotIn("G2:", brief)
        # The copy is read-only, and even a changed copy decides nothing: Vesper runs the approved gates.
        self.assertEqual((gates / "first.py").stat().st_mode & 0o222, 0)
        with self.assertRaises(PermissionError):
            (gates / "first.py").write_text("raise SystemExit(0)\n")
        (gates / "first.py").chmod(0o644)
        (gates / "first.py").write_text("raise SystemExit(0)\n")
        (workspace / "first.txt").write_text("wrong")
        self.command("submit", attempt["id"], code=1)
        attempt, workspace = self.candidate("J1")
        self.assertEqual((workspace / ".vesper-gates" / "first.py").read_text(),
                         (self.project / "checks" / "first.py").read_text())
        (workspace / "first.txt").write_text("one")
        self.command("submit", attempt["id"])
        # The copy is never promoted; the last job's brief names every gate.
        attempt, workspace = self.candidate("J2")
        self.assertIn("G1:", Path(attempt["brief"]).read_text())
        self.assertIn("G2: python3 -I -B .vesper-gates/last.py CANDIDATE", Path(attempt["brief"]).read_text())
        (workspace / "second.txt").write_text("two")
        self.command("submit", attempt["id"])
        export = self.project.parent / "export"
        self.command("export", str(export))
        self.assertEqual(sorted(path.name for path in export.iterdir()), ["first.txt", "second.txt"])

    def test_python_caches_a_worker_leaves_are_dropped_not_fatal(self):
        # P1-G run 5 (finding 49): a worker that imported its own server.py left
        # __pycache__/server.cpython-313.pyc, and the whole attempt was rejected unchecked.
        self.approve()
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("one")
        (workspace / "__pycache__").mkdir()
        (workspace / "__pycache__" / "server.cpython-313.pyc").write_bytes(b"\x00")
        (workspace / ".vesper-gates" / "__pycache__").mkdir()
        outside = self.project.parent / "kept"
        outside.mkdir()
        (outside / "keep.txt").write_text("keep")
        (workspace / "deps").mkdir()
        (workspace / "deps" / "__pycache__").symlink_to(outside)
        # Caches go (a linked one is unlinked, never followed); only the stray folder is reported.
        result = self.command("submit", attempt["id"], code=1)
        self.assertEqual(result["reason"], "Changes outside job scope: deps")
        self.assertEqual((outside / "keep.txt").read_text(), "keep")
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("one")
        (workspace / "__pycache__").mkdir()
        (workspace / "__pycache__" / "server.cpython-313.pyc").write_bytes(b"\x00")
        self.command("submit", attempt["id"])
        self.assertEqual(self.command("status")["completed"], ["J1"])

    def test_seed_cannot_use_the_reserved_gates_folder(self):
        (self.project / "seed" / ".vesper-gates").mkdir()
        self.approve()
        self.assertIn(".vesper-gates", self.command("prepare", code=2))

    def test_isolation_launcher_receives_workers_and_checks(self):
        self.approve()
        launcher = self.project.parent / "launcher"
        launcher.write_text(
            f"#!{sys.executable}\n"
            "import os, sys\nfrom pathlib import Path\n"
            "assert 'PILOT_SECRET' not in os.environ\n"
            "if sys.argv[1] == 'worker':\n"
            " assert sys.argv[2] == 'codex'\n"
            " prompt = sys.stdin.read()\n"
            " if 'Job J1' in prompt: Path('first.txt').write_text('one')\n"
            " else: Path('second.txt').write_text('two')\n"
            "elif sys.argv[1] == 'check':\n"
            " os.execv(sys.executable, [sys.executable, '-I', '-B', *sys.argv[2:]])\n"
            "else: raise AssertionError(sys.argv)\n")
        launcher.chmod(0o700)
        env = dict(os.environ, PILOT_SECRET="should not cross the worker boundary")
        self.command("run", "--brain", "codex", "--launcher", str(launcher), env=env)
        self.assertEqual(self.command("status")["status"], "complete")

    def test_rejects_tampered_accepted_snapshot(self):
        self.approve()
        accepted = Path(self.command("status")["snapshot"])
        (accepted / "extra.txt").write_text("unexpected")
        self.command("status", code=2)
        self.command("prepare", code=2)

    def test_only_one_manual_attempt_can_be_active_and_abandon_resumes(self):
        self.approve()
        attempt, _ = self.candidate("J1")
        self.command("prepare", code=2)
        self.command("abandon", attempt["id"])
        replacement, _ = self.candidate("J1")
        self.assertNotEqual(replacement["id"], attempt["id"])

    def provider_environment(self, body, name="codex"):
        bin_dir = self.project.parent / "bin"
        bin_dir.mkdir(exist_ok=True)
        exe = bin_dir / name
        exe.write_text(f"#!{sys.executable}\n" + body)
        exe.chmod(0o700)
        return dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ["PATH"])

    def test_provider_dispatch_checks_protocol_and_uses_fresh_scoped_jobs(self):
        self.approve()
        # A sandbox whose engine isn't installed stops the run before any attempt.
        empty = self.project.parent / "empty-bin"
        empty.mkdir()
        stderr = self.command("run", "--brain", "codex", "--sandbox", "docker", code=2,
                              env=dict(os.environ, PATH=str(empty)))
        self.assertIn("docker not found", stderr)
        self.assertEqual(self.command("status")["attempts"], [])
        env = self.provider_environment(
            "from pathlib import Path\nimport sys\n"
            "assert '--skip-git-repo-check' in sys.argv and sys.argv[-1] == '-'\n"
            "prompt = sys.stdin.read()\n"
            "assert 'Approved contract' in prompt and 'write' in prompt\n"
            "if 'Job J1' in prompt: Path('first.txt').write_text('one')\n"
            "elif 'Job J2' in prompt: Path('second.txt').write_text('two')\n"
            "else: raise AssertionError(prompt)\n")
        self.command("run", "--brain", "codex", "--trust-host", env=env)
        self.assertEqual(self.command("status")["status"], "complete")

    def test_claude_adapter_supports_provider_switch(self):
        self.approve()
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("one")
        self.command("submit", attempt["id"])
        env = self.provider_environment(
            "from pathlib import Path\nimport sys\n"
            "assert '-p' in sys.argv and 'Job J2' in sys.stdin.read()\n"
            "assert Path('first.txt').read_text() == 'one'\n"
            "Path('second.txt').write_text('two')\n", name="claude")
        self.command("run", "--brain", "claude-code", "--trust-host", env=env)
        self.assertEqual(self.command("status")["status"], "complete")

    def test_gemini_adapter_supports_brain_switch(self):
        self.approve()
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("one")
        self.command("submit", attempt["id"])
        env = self.provider_environment(
            "from pathlib import Path\nimport sys\n"
            "assert sys.argv[sys.argv.index('--approval-mode') + 1] == 'auto_edit'\n"
            "assert '-p' in sys.argv and 'Job J2' in sys.stdin.read()\n"
            "assert Path('first.txt').read_text() == 'one'\n"
            "Path('second.txt').write_text('two')\n", name="gemini")
        self.command("run", "--brain", "gemini-cli", "--trust-host", env=env)
        self.assertEqual(self.command("status")["status"], "complete")

    def test_supervisor_stops_descendants_when_leader_and_coordinator_exit(self):
        self.approve()
        env = self.provider_environment(
            "import os, time\nfrom pathlib import Path\n"
            "pid = os.fork()\n"
            "if pid == 0:\n"
            " time.sleep(1)\n"
            " Path('escaped').touch()\n"
            "else:\n"
            " Path('spawned').touch()\n"
            " while not Path('release').exists(): time.sleep(.01)\n"
            " Path('leader-done').touch()\n")
        proc = subprocess.Popen(self.args("run", "--brain", "codex", "--trust-host"), env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        supervisor = None
        try:
            for _ in range(90):
                active = self.command("status")["active"]
                if active and active.get("child_pid"):
                    workspace = self.project / ".builder" / "attempts" / active["id"] / "workspace"
                    if (workspace / "spawned").exists():
                        supervisor = active["child_pid"]
                        break
                time.sleep(.01)
            self.assertIsNotNone(supervisor)
            os.kill(supervisor, signal.SIGSTOP)
            proc.kill()
            proc.wait(timeout=2)
            (workspace / "release").touch()
            for _ in range(30):
                if (workspace / "leader-done").exists():
                    break
                time.sleep(.01)
            self.assertTrue((workspace / "leader-done").exists())
            time.sleep(.08)
            os.kill(supervisor, signal.SIGCONT)
            time.sleep(1)
            self.assertFalse((workspace / "escaped").exists())
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if supervisor:
                try:
                    os.killpg(supervisor, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_killed_runner_preserves_checkpoint_and_recovers_in_new_process(self):
        self.approve()
        env = self.provider_environment(
            "from pathlib import Path\nimport time\n"
            "Path('first.txt').write_text('unverified')\n"
            "time.sleep(20)\n")
        proc = subprocess.Popen(self.args("run", "--brain", "codex", "--trust-host"), env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                state = self.command("status")
                if state["active"] and state["active"].get("child_pid"):
                    break
                time.sleep(0.03)
            else:
                self.fail("worker did not start")
            self.command("prepare", code=2)
            os.kill(proc.pid, signal.SIGKILL)
            proc.wait(timeout=3)
            self.assertFalse((Path(state["snapshot"]) / "first.txt").exists())
            env = self.provider_environment(
                "from pathlib import Path\nimport sys\n"
                "p = sys.stdin.read()\n"
                "assert not Path('first.txt').exists() if 'Job J1' in p else True\n"
                "if 'Job J1' in p: Path('first.txt').write_text('one')\n"
                "else: Path('second.txt').write_text('two')\n")
            self.command("run", "--brain", "codex", "--trust-host", env=env)
            state = self.command("status")
            self.assertEqual(state["attempts"][0]["outcome"], "interrupted")
            self.assertEqual(state["completed"], ["J1", "J2"])
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if "state" in locals() and state.get("active") and state["active"].get("child_pid"):
                try:
                    os.killpg(state["active"]["child_pid"], signal.SIGKILL)
                except ProcessLookupError:
                    pass


if __name__ == "__main__":
    unittest.main()
