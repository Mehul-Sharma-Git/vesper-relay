import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
from test_planning import narrow

ROOT = Path(__file__).resolve().parents[1]


class VesperTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "site"
        self.repo.mkdir()
        self.env = dict(os.environ, VESPER_STATE_DIR=str(self.root / "state"),
                        HOME=str(self.root / "home"))
        self.env.pop("VESPER_CONFIG", None)
        # Stand-in CLIs and trusted fixture gates: run on the host (sandbox none, which warns).
        config = self.root / "home" / ".config" / "vesper" / "config.toml"
        config.parent.mkdir(parents=True)
        config.write_text('[sandbox]\nbackend = "none"\n')
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")
        (self.repo / "app.js").write_text("export const loading = true;\n")
        (self.repo / "notes.txt").write_text("original\n")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], env=self.env)

    def cli(self, *args, code=0, cwd=None, binary=False, checkout=ROOT):
        p = subprocess.run([sys.executable, "-B", str(checkout / "vesper.py"), *map(str, args)],
                           cwd=cwd or self.repo, env=self.env, capture_output=True, check=False)
        self.assertEqual(p.returncode, code, p.stdout.decode() + p.stderr.decode())
        return p.stdout if binary else json.loads(p.stdout) if p.stdout else p.stderr.decode()

    def build(self):
        project = Path(self.cli("start", "--mode", "bug", "--idea", "Spinner never stops")["project"])
        command = lambda *args, **kwargs: self.cli("--project", project, *args, **kwargs)
        for name in ("product", "design", "architecture", "decisions"):
            (project / "plan" / f"{name}.md").write_text("Spinner stops on failure.\n")
        narrow(project)
        contract = {"team": 1, "title": "Fix spinner", "delivery": "Git patch",
                    "requirements": [{"id": "R1", "description": "Spinner stops on failure", "checks": ["G1"]}],
                    "checks": [{"id": "G1", "script": "gate.py"}],
                    "jobs": [{"id": "J1", "role": "frontend", "goal": "Fix the spinner",
                              "paths": ["app.js"], "depends_on": [], "checks": ["G1"]}]}
        (project / "plan" / "contract.json").write_text(json.dumps(contract))
        (project / "checks" / "gate.py").write_text(
            "from pathlib import Path\nimport sys\n"
            "assert (Path(sys.argv[1]) / 'app.js').read_text() == 'export const loading = false;\\n'\n")
        command("approve", "--digest", command("review", "--json")["digest"])
        attempt = command("prepare")
        command("submit", attempt["id"], code=1)
        attempt = command("prepare")
        (Path(attempt["workspace"]) / "app.js").write_text("export const loading = false;\n")
        candidate = command("submit", attempt["id"])
        packet = candidate["review"]
        report = {key: packet[key] for key in ("attempt_id", "base_digest", "candidate_digest")}
        report.update(verdict="approve", summary="Verified delivery fixture.", findings=[],
                      evidence={area: "Verified delivery fixture." for area in
                                ("requirements", "correctness", "scope", "tests", "maintainability", "security")})
        report_path = project / "review-fixture.json"
        report_path.write_text(json.dumps(report))
        # P2-T2: attesting independence needs a human confirmation on its own sheet.
        self.env.update(VESPER_TEST_CONFIRM_ANSWER="no")
        self.assertIn("not confirmed", command("review-candidate", "--report", report_path,
                                               "--attest-independent", code=2))
        self.assertEqual(command("status")["status"], "awaiting_review")
        sheets = self.root / "sheets"
        self.env.update(VESPER_TEST_CONFIRM_ANSWER="yes", VESPER_TEST_SHEETS=str(sheets))
        command("review-candidate", "--report", report_path, "--attest-independent")
        sheet = max(sheets.glob("*-attest-independence.txt")).read_text()
        for field in ("Review of: job J1", "Reviewer session it claims: not stated", "Verdict: approve, 0 blockers",
                      "this report came from a separate reviewer session, not the author", "Report: "):
            self.assertIn(field, sheet)
        return project, command

    def test_existing_repo_preserves_unrelated_work_and_requires_reviewed_patch(self):
        (self.repo / "notes.txt").write_text("work in progress\n")
        (self.repo / ".env").write_text("PRIVATE=secret")
        project, command = self.build()
        self.assertFalse((project / "seed" / ".env").exists())
        self.assertEqual((project / "seed" / "notes.txt").read_text(), "original\n")
        self.assertEqual((self.repo / "app.js").read_text(), "export const loading = true;\n")
        patch = command("patch", binary=True)
        self.assertIn(b"loading = false", patch)
        result = command("review-change")
        self.assertEqual(result["files"], ["app.js"])
        self.assertEqual(self.cli("runs", "--repo", self.repo)["runs"][0]["project"], str(project))
        command("apply", "--digest", "invalid", code=2)
        # P2-T2: applying needs a human confirmation on the patch sheet.
        self.env.update(VESPER_TEST_CONFIRM_ANSWER="no")
        self.assertIn("not confirmed", command("apply", "--digest", result["digest"], code=2))
        self.assertEqual((self.repo / "app.js").read_text(), "export const loading = true;\n")
        self.env.update(VESPER_TEST_CONFIRM_ANSWER="yes")
        # Every overlap check runs after the human confirms: an edit made while the dialog
        # was open is still refused, never merged (P2-T2 review).
        editor, stand_in_path = self.root / "editing-confirmer.py", self.env["VESPER_TEST_CONFIRMER"]
        editor.write_text(f"#!{sys.executable}\nimport sys\nsys.stdin.read()\n"
                          f"open({str(self.repo / 'app.js')!r}, 'a').write('// edited while confirming\\n')\n")
        editor.chmod(0o700)
        self.env["VESPER_TEST_CONFIRMER"] = str(editor)
        self.assertIn("Local edit overlaps the patch: app.js", command("apply", "--digest", result["digest"], code=2))
        self.assertEqual((self.repo / "app.js").read_text(),
                         "export const loading = true;\n// edited while confirming\n")
        (self.repo / "app.js").write_text("export const loading = true;\n")
        self.env["VESPER_TEST_CONFIRMER"] = stand_in_path
        command("apply", "--digest", result["digest"])
        sheet = max((self.root / "sheets").glob("*-apply-patch.txt")).read_text()
        for field in (f"Repository: {result['repository']}", "Branch: ", "app.js: +1 −1 lines",
                      "J1: approve (operator)", "What changed: first confirmation",
                      f"Patch digest: {result['digest'][:12]}"):
            self.assertIn(field, sheet)
        self.assertEqual((self.repo / "app.js").read_text(), "export const loading = false;\n")
        self.assertEqual((self.repo / "notes.txt").read_text(), "work in progress\n")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), b"")

    def test_apply_refuses_conflicting_edits_and_moved_head(self):
        _, command = self.build()
        digest = command("review-change")["digest"]
        (self.repo / "app.js").write_text("user edit\n")
        command("apply", "--digest", digest, code=2)
        self.assertEqual((self.repo / "app.js").read_text(), "user edit\n")
        self.git("add", "app.js")
        self.git("commit", "-qm", "head moved")
        command("apply", "--digest", digest, code=2)

    def test_staged_rename_cannot_be_bypassed_by_restoring_its_source(self):
        _, command = self.build()
        digest = command("review-change")["digest"]
        self.git("mv", "app.js", "renamed.js")
        (self.repo / "app.js").write_bytes((self.repo / "renamed.js").read_bytes())
        self.assertIn("Staged change overlaps", command("apply", "--digest", digest, code=2))
        self.assertEqual((self.repo / "app.js").read_text(), "export const loading = true;\n")

    def test_worktree_content_filter_cannot_rewrite_reviewed_bytes(self):
        _, command = self.build()
        digest = command("review-change")["digest"]
        (self.repo / ".gitattributes").write_text("*.js filter=unspecified\n")
        self.git("config", "filter.unspecified.smudge", "sed s/false/true/")
        self.assertIn("Git conversion attribute filter", command("apply", "--digest", digest, code=2))
        self.assertEqual((self.repo / "app.js").read_text(), "export const loading = true;\n")

    def test_installer_shares_skill_and_cli_does_not_overwrite_unrelated_file(self):
        installation = self.cli("install", "--for", "both")
        self.assertEqual(len(installation["skills"]), 2)
        files = [Path(path) for path in installation["skills"]]
        self.assertEqual(files[0].read_bytes(), files[1].read_bytes())
        self.assertTrue(files[0].read_text().startswith("---\nname: vesper-relay\n"))
        executable = Path(installation["command"])
        result = subprocess.run([str(executable), "--help"], env=self.env, capture_output=True, check=True)
        self.assertIn(b"Vesper Relay", result.stdout)
        self.cli("install", "--for", "both")
        executable.write_text("unrelated\n")
        self.cli("install", "--for", "both", code=2)
        self.assertEqual(executable.read_text(), "unrelated\n")

    def test_maintenance_requires_frozen_baseline_regression(self):
        checkout = self.root / "maintenance-source"
        shutil.copytree(ROOT, checkout, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        for args in (("init", "-q"), ("add", "."), ("-c", "user.name=Test", "-c",
                     "user.email=test@example.com", "commit", "-qm", "maintenance fixture")):
            subprocess.check_call(["git", "-C", str(checkout), *args], env=self.env)
        project = Path(self.cli("maintain", checkout=checkout)["project"])
        command = lambda *args, **kwargs: self.cli("--project", project, *args, **kwargs)
        for name in ("product", "design", "architecture", "decisions"):
            (project / "plan" / f"{name}.md").write_text("Maintenance request.\n")
        narrow(project)
        contract = {"team": 1, "title": "Improve toolkit", "delivery": "Git patch",
                    "requirements": [{"id": "R1", "description": "Verified change", "checks": ["G1"]}],
                    "checks": [{"id": "G1", "script": "vesper_regression.py"}],
                    "jobs": [{"id": "J1", "role": "backend", "goal": "Fix the issue",
                              "paths": ["README.md"], "depends_on": [], "checks": ["G1"]}]}
        target = project / "plan" / "contract.json"
        target.write_text(json.dumps(contract))
        self.assertIn("requires the VESPER_REGRESSION", command("review", code=2))
        for item in (contract["requirements"][0], contract["jobs"][0]):
            item["checks"] = ["VESPER_REGRESSION"]
        contract["checks"][0]["id"] = "VESPER_REGRESSION"
        target.write_text(json.dumps(contract))
        gate = project / "checks" / "vesper_regression.py"
        reviewed = gate.read_text()
        self.assertIn("\nSHARDS = 4\n", reviewed)  # P5-T24: the baseline suite in shards
        for changed in ("pass\n", reviewed.replace("\nSHARDS = 4\n", "\nSHARDS = 1\n")):
            gate.write_text(changed)
            self.assertIn("regression script changed", command("review", code=2))
        intake = project / "plan" / "intake.json"
        intake.write_text(json.dumps({**json.loads(intake.read_text()), "mode": "bug"}))
        self.assertIn("Managed intake metadata changed", command("review", code=2))

    def test_repeated_verified_failures_propose_and_promote_scoped_guidance(self):
        first, _ = self.build()
        self.assertEqual(self.cli("learn")["signals"]["reproduce-first"], 1)
        self.cli("--project", first, "learn")
        result = self.cli("--project", first, "learn")
        self.assertEqual(result["signals"]["reproduce-first"], 1)
        self.assertEqual(result["proposals"], [])
        second, _ = self.build()
        result = self.cli("--project", second, "learn")
        self.assertEqual(result["proposals"], ["reproduce-first"])
        result = self.cli("learn", "--promote", "reproduce-first")
        self.assertIn("reproduce-first", result["active"])
        result = self.cli("start", "--mode", "bug", "--idea", "Another bug")
        self.assertEqual(result["planning_version"], 2)  # new runs write manifest version 2 (P2-T5)
        self.assertIn("reproduce-first", result["guidance"])
        result = self.cli("start", "--mode", "design", "--idea", "New colors")
        self.assertNotIn("reproduce-first", result["guidance"])


class HelpTests(unittest.TestCase):
    """Every command's --help prints. Python 3.14 checks each help string when the parser is
    built, so one bare % in a help string stopped every vesper command there (P4-T10 CI)."""

    def walk(self, script, *words):
        done = subprocess.run([sys.executable, "-B", str(ROOT / script), *words, "--help"],
                              capture_output=True, text=True, timeout=60, check=False)
        if script == "vesper.py" and "Pass --project PATH before the command" in done.stderr:
            return 0  # a core command vesper forwards: build_local.py's walk prints its help
        self.assertEqual(done.returncode, 0, f"{script} {' '.join(words)} --help:\n{done.stderr[-800:]}")
        seen = 1
        # Subcommands are listed as a positional "{a,b,c}" on a line of its own (flag choices
        # such as "--brain {x,y}" never start a line).
        choices = re.search(r"^ {2}\{([\w,-]+)\}", done.stdout, re.MULTILINE)
        for word in choices.group(1).split(",") if choices else ():
            seen += self.walk(script, *words, word)
        return seen

    def test_every_command_of_both_clis_prints_its_help(self):
        for script in ("vesper.py", "build_local.py"):
            with self.subTest(script=script):
                self.assertGreater(self.walk(script), 10)


if __name__ == "__main__":
    unittest.main()
