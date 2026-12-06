"""Backend (Go) role, skills and the security checklist review (P4-T5).

The backend role builds Go by default: table-driven tests run with -race, the security baseline on
every job (lighter at skip depth), a spec-first API in api/openapi.yaml, a service built for its
host, and log/slog with request IDs. The go-delivery skill and the backend knowledge pack say how.
QA is offered six Go quality gates as command gates (`qa.GO_GATES`), and a Go fixture service
passes them all. The review of a backend job works through the baseline's checklist
(security-baseline.md, items SB-NN): a seeded fixture that reads request bodies with no size limit
is caught by it.
"""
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
import test_planning
import test_prove_checks

from builder import knowledge, qa, review_gate
from builder.brains import Selection
from builder.contracts import validate
from builder.planning import review_plan
from builder.team import PROFILES, freeze_team, profile

ROOT = Path(__file__).resolve().parents[1]
TEAM = ROOT / "team"
SERVICE = ROOT / "tests" / "fixtures" / "go-service"
SERVICE_FILES = ("go.mod", "main.go", "requestid.go", "server.go", "server_test.go")
BACKEND_FILES = {"security-baseline.md", "go-readability.md", "api-standards.md", "observability.md",
                 "migrations.md", "dependencies.md"}
SB_ITEM = re.compile(r"^## (SB-\d{2}) (.+)$", re.MULTILINE)
SIZE_LIMIT = "http.MaxBytesReader"


def flat(path):
    """The file's text on one line, so a phrase may wrap."""
    return " ".join((TEAM / path).read_text(encoding="utf-8").split())


def go_path():
    """PATH with the Go bin folder (where `go install` puts staticcheck and friends) added, or None
    when Go is not installed."""
    go = shutil.which("go")
    if not go:
        return None
    gopath = subprocess.run([go, "env", "GOPATH"], capture_output=True, text=True, check=False).stdout.strip()
    folders = [os.environ.get("PATH", os.defpath)] + ([str(Path(gopath) / "bin")] if gopath else [])
    return os.pathsep.join(folders)


def seeded(target):
    """A copy of the fixture service whose handler reads the request body with no size limit."""
    shutil.copytree(SERVICE, target)
    server = target / "server.go"
    lines = server.read_text(encoding="utf-8").splitlines(keepends=True)
    kept = [line for line in lines if SIZE_LIMIT not in line]
    assert len(lines) - len(kept) == 1, "the fixture sets the size limit on exactly one line"
    server.write_text("".join(kept), encoding="utf-8")
    return target


class RoleTextTests(unittest.TestCase):
    def test_the_backend_role_builds_go_by_default(self):
        role = flat("roles/backend.md")
        for words in ("Go by default", "table-driven", "-race", "security baseline", "skip depth",
                      "api/openapi.yaml", "stateless", "timeouts", "graceful shutdown", "health", "readiness",
                      "log/slog", "request ID", "go-delivery", "security-baseline.md"):
            with self.subTest(words=words):
                self.assertIn(words, role)

    def test_the_go_delivery_skill_loads_for_the_backend_and_names_every_gate(self):
        text = (TEAM / "skills/go-delivery/SKILL.md").read_text(encoding="utf-8")
        head = re.match(r"---\nname: go-delivery\ndescription: (Use when .+)\n---\n", text)
        self.assertTrue(head, "go-delivery needs name and description front matter")
        self.assertIn("go-delivery", PROFILES["backend"][2])
        self.assertIn("go-delivery", profile("backend", ["go-delivery"])["skills"])
        skill = flat("skills/go-delivery/SKILL.md")
        for words in ("gofmt -l .", "go vet ./...", "staticcheck ./...", "golangci-lint run", "govulncheck ./...",
                      "go test -race ./...", "http.Server", "MaxBytesReader", "slog", "api/openapi.yaml"):
            with self.subTest(words=words):
                self.assertIn(words, skill)

    def test_the_backend_pack_has_every_planned_file_with_valid_front_matter(self):
        files = knowledge.pack("backend")
        self.assertEqual(set(files), BACKEND_FILES)
        for name, text in files.items():
            meta = knowledge.front_matter(text, name)[0]
            self.assertTrue(meta["licence"].strip(), name)
            self.assertGreaterEqual(meta["last_checked"].year, 2026, name)
        self.assertIn("knowledge", profile("backend"))

    def test_the_pack_covers_the_plan(self):
        files = {name: " ".join(text.lower().split()) for name, text in knowledge.pack("backend").items()}
        topics = {
            "security-baseline.md": ("readheadertimeout", "http.maxbytesreader", "origin", "sec-fetch-site",
                                     "httponly", "samesite", "bcrypt", "argon2", "rate limit", "security headers",
                                     "cors allow-list", "environment", "detailed errors"),
            "go-readability.md": ("https://google.github.io/styleguide/go/", "own words"),
            "api-standards.md": ("error shape", "pagination", "naming", "versioning", "api/openapi.yaml"),
            "observability.md": ("log/slog", "request id", "health", "readiness", "metrics"),
            "migrations.md": ("versioned", "reversible", "forward", "backup", "restore"),
            "dependencies.md": ("standard library first", "go.sum", "govulncheck", "licence", "approved"),
        }
        for name, words in topics.items():
            for word in words:
                with self.subTest(file=name, topic=word):
                    self.assertIn(word, files[name])

    def test_every_baseline_item_says_what_to_look_for_how_to_prove_it_and_the_fix(self):
        body = knowledge.front_matter(knowledge.pack("backend")["security-baseline.md"], "security-baseline.md")[1]
        heads = list(SB_ITEM.finditer(body))
        self.assertGreaterEqual(len(heads), 10)
        self.assertEqual([head.group(1) for head in heads], [f"SB-{n:02d}" for n in range(1, len(heads) + 1)])
        for index, head in enumerate(heads):
            section = body[head.end():heads[index + 1].start() if index + 1 < len(heads) else len(body)]
            for part in ("Look for:", "Repro:", "Fix:"):
                with self.subTest(item=head.group(1), part=part):
                    self.assertIn(part, section)
        self.assertEqual([item["id"] for item in review_gate.security_checklist(
            knowledge.pack("backend")["security-baseline.md"])], [head.group(1) for head in heads])


# The tool each `sh -c` gate runs: the gate is skipped where that tool is missing, as the others are.
SHELL_TOOLS = {"GO_FMT": "gofmt", "GO_VULN": "govulncheck"}


class GateTests(unittest.TestCase):
    """The six Go quality gates QA is offered (P4-T5 step 3)."""

    def test_the_offered_gates_are_valid_command_gates(self):
        self.assertEqual([gate["id"] for gate in qa.GO_GATES],
                         ["GO_FMT", "GO_VET", "GO_STATICCHECK", "GO_LINT", "GO_VULN", "GO_TEST"])
        commands = {gate["id"]: " ".join(gate["command"]) for gate in qa.GO_GATES}
        self.assertIn("gofmt -l .", commands["GO_FMT"])
        self.assertEqual(commands["GO_VET"], "go vet ./...")
        self.assertEqual(commands["GO_STATICCHECK"], "staticcheck ./...")
        self.assertEqual(commands["GO_LINT"], "golangci-lint run")
        self.assertEqual(commands["GO_VULN"], 'sh -c govulncheck -db "file://$PWD/.vulndb" ./...')
        # P4-T8: gates have no network, so build setup fetches the database GO_VULN reads.
        self.assertEqual(qa.GO_BUILD["ignore"], [".vulndb"])
        self.assertIn("https://vuln.go.dev/vulndb.zip", " ".join(qa.GO_BUILD["setup"][-1]))
        self.assertEqual(commands["GO_TEST"], "go test -race ./...")
        contract = {"team": 1, "title": "Go", "delivery": "local patch",
                    "requirements": [{"id": "R", "description": "Go quality", "checks": [g["id"] for g in qa.GO_GATES]}],
                    "checks": [{key: gate[key] for key in ("id", "command", "timeout")} for gate in qa.GO_GATES],
                    "jobs": [{"id": "J", "role": "backend", "goal": "Serve notes", "paths": ["server.go"],
                              "depends_on": [], "checks": [gate["id"] for gate in qa.GO_GATES]}]}
        validate({**contract, "build": qa.GO_BUILD}, {})

    def run_gate(self, gate, work, path):
        tool = SHELL_TOOLS.get(gate["id"], gate["command"][0])
        if not shutil.which(tool, path=path):
            self.skipTest(f"{tool} is not installed here")
        env = {**os.environ, "PATH": path, "GOTOOLCHAIN": "local", "GOFLAGS": ""}
        return subprocess.run(gate["command"], cwd=work, env=env, capture_output=True, text=True, timeout=600,
                              check=False)

    @unittest.skipUnless(go_path(), "Go is not installed here")
    def test_the_go_fixture_service_passes_every_quality_gate(self):
        path = go_path()
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp) / "service"
            shutil.copytree(SERVICE, work)
            # What build setup does first (network); only GO_VULN needs it, so only where it runs.
            for command in qa.GO_BUILD["setup"] if shutil.which("govulncheck", path=path) else ():
                subprocess.run(command, cwd=work, env={**os.environ, "PATH": path, "GOTOOLCHAIN": "local"},
                               check=True, capture_output=True, timeout=600)
            for gate in qa.GO_GATES:
                with self.subTest(gate=gate["id"]):
                    result = self.run_gate(gate, work, path)
                    self.assertEqual(result.returncode, 0, f"{gate['id']}:\n{result.stdout}\n{result.stderr}")

    @unittest.skipUnless(go_path(), "Go is not installed here")
    def test_the_fmt_gate_fails_on_unformatted_code_and_the_tests_on_a_missing_size_limit(self):
        path = go_path()
        [fmt] = [gate for gate in qa.GO_GATES if gate["id"] == "GO_FMT"]
        [tests] = [gate for gate in qa.GO_GATES if gate["id"] == "GO_TEST"]
        with tempfile.TemporaryDirectory() as temp:
            work = seeded(Path(temp) / "service")
            (work / "extra.go").write_text("package main\nfunc  extra( ) {}\n", encoding="utf-8")
            result = self.run_gate(fmt, work, path)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("extra.go", result.stdout + result.stderr)
            (work / "extra.go").unlink()
            result = self.run_gate(tests, work, path)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("oversized_body_refused", result.stdout)


class QaOfferTests(unittest.TestCase):
    """draft-checks offers the Go gates to QA when the plan has a backend job."""
    setUp = test_planning.PlanningTests.setUp
    stand_in = test_prove_checks.DraftChecksTests.stand_in
    brain = test_prove_checks.DraftChecksTests.brain

    def test_a_plan_with_a_backend_job_offers_qa_the_go_gates(self):
        bin_dir = self.stand_in()
        qa.draft_checks(self.runner, self.brain(), None, True, timeout=60)
        brief = (bin_dir / "brief.md").read_text()
        self.assertIn(qa.GO_GATES_TASK.strip().splitlines()[0], brief)
        for gate in qa.GO_GATES:
            with self.subTest(gate=gate["id"]):
                self.assertIn(json.dumps(gate["command"]), brief)
        # P4-T8: the image runs all six (finding 77), so QA is offered every one, with no note
        # leaving any out, and the build step GO_VULN's database needs.
        self.assertNotIn("finding 77", brief)
        self.assertIn(json.dumps(qa.GO_BUILD), brief)

    def test_a_plan_without_a_backend_job_is_not_offered_them(self):
        contract = json.loads((self.root / "plan/contract.json").read_text())
        contract["jobs"][0]["role"] = "frontend"
        (self.root / "plan/contract.json").write_text(json.dumps(contract))
        bin_dir = self.stand_in()
        qa.draft_checks(self.runner, self.brain(), None, True, timeout=60)
        self.assertNotIn("GO_STATICCHECK", (bin_dir / "brief.md").read_text())


class ChecklistPromptTests(unittest.TestCase):
    def packet(self, depth="focused"):
        items = review_gate.security_checklist(knowledge.pack("backend")["security-baseline.md"])
        return {"attempt_id": "a", "base_digest": "b", "candidate_digest": "c", "checks": [],
                "security_checklist": {"depth": depth, "items": items}}

    def test_the_combined_and_security_reviews_get_the_checklist_and_the_others_do_not(self):
        reviewer = profile("reviewer")
        for lens in (None, "security"):
            with self.subTest(lens=lens):
                text = review_gate.prompt(reviewer, self.packet(), lens=lens)
                self.assertIn("Security checklist", text)
                self.assertIn("backend/security-baseline.md", text)
                for item in self.packet()["security_checklist"]["items"]:
                    self.assertIn(f"- {item['id']} {item['title']}", text)
        for lens in ("correctness", "performance", "readability"):
            with self.subTest(lens=lens):
                self.assertNotIn("Security checklist", review_gate.prompt(reviewer, self.packet(), lens=lens))
        self.assertNotIn("Security checklist", review_gate.prompt(reviewer, {**self.packet(),
                                                                              "security_checklist": None}))

    def test_skip_depth_checks_only_what_the_change_reaches(self):
        reviewer = profile("reviewer")
        self.assertIn("lighter", review_gate.prompt(reviewer, self.packet("skip")))
        self.assertNotIn("lighter", review_gate.prompt(reviewer, self.packet("full")))

    def test_the_frozen_team_carries_the_baseline_the_checklist_is_read_from(self):
        contract = {"team": 1, "jobs": [{"id": "J", "role": "backend"}]}
        frozen = freeze_team(contract)
        self.assertIn("security-baseline.md", frozen["knowledge"]["backend"])


# A stand-in `claude` CLI. As a worker it ships the Go service from the folder named in source.txt.
# As a reviewer it works through the security checklist in its prompt, and only that: for the item
# about request body size it looks for a handler that reads r.Body with no http.MaxBytesReader.
CHECKLIST_STAND_IN = r'''
import json, re, shutil, sys
from pathlib import Path
HERE = Path(sys.argv[0]).parent
prompt = sys.stdin.read()
if not Path('review.json').is_file():
    source = Path((HERE / 'source.txt').read_text())
    for name in SERVICE_FILES:
        shutil.copyfile(source / name, name)
    print(json.dumps({'type': 'result', 'result': 'Shipped the notes service [verified: go test -race passed].'}))
    raise SystemExit(0)
items = dict(re.findall(r'^- (SB-\d\d) (.+)$', prompt, re.MULTILINE))
(HERE / 'checklist.txt').write_text('\n'.join(items))
packet = json.loads(Path('review.json').read_text())
findings = []
body = next((ident for ident, title in items.items() if 'body' in title.lower()), None)
for path in sorted(Path('candidate').glob('*.go')):
    text = path.read_text()
    if body and not path.name.endswith('_test.go') and 'r.Body' in text and 'MaxBytesReader' not in text:
        findings.append({'severity': 'blocking', 'category': 'security', 'path': path.name, 'confidence': 'high',
                         'evidence': f'{body} ({items[body]}): createNote decodes r.Body with no http.MaxBytesReader.',
                         'recommendation': 'Wrap r.Body in http.MaxBytesReader and answer 413 when it trips.',
                         'repro': 'POST /api/v1/notes with a 2 MiB JSON body -> 422 after reading all of it '
                                  '(expected 413 at 1 MiB)'})
report = {key: packet[key] for key in ('attempt_id', 'base_digest', 'candidate_digest')}
report.update(verdict='request_changes' if findings else 'approve', summary='Checked the security checklist.',
              findings=findings, evidence={key: 'Read the diff and the checklist.' for key in (
                  'requirements', 'correctness', 'scope', 'tests', 'maintainability', 'security')})
print(json.dumps({'type': 'result', 'result': json.dumps(report)}))
'''.replace("SERVICE_FILES", repr(SERVICE_FILES))


class ChecklistReviewTests(unittest.TestCase):
    """A stand-in review of a backend job that works through the security checklist."""
    setUp = test_planning.PlanningTests.setUp
    full = test_planning.PlanningTests.full
    focused = test_planning.PlanningTests.focused
    write = test_planning.PlanningTests.write
    report = test_planning.PlanningTests.report

    def run_service(self, source):
        bin_dir = Path(self.temp.name) / "bin"
        bin_dir.mkdir(exist_ok=True)
        exe = bin_dir / "claude"
        exe.write_text(f"#!{sys.executable}\n" + CHECKLIST_STAND_IN)
        exe.chmod(0o700)
        (bin_dir / "source.txt").write_text(str(source))
        patcher = mock.patch.dict(os.environ, {"PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]})
        patcher.start()
        self.addCleanup(patcher.stop)
        contract = json.loads((self.root / "plan/contract.json").read_text())
        contract["jobs"][0].update(paths=list(SERVICE_FILES), max_attempts=1)
        (self.root / "plan/contract.json").write_text(json.dumps(contract))
        self.focused()
        review_plan(self.runner, report=self.report(), external_attested=True)
        self.runner.prove_checks()
        self.runner.approve(self.runner.review()["digest"])
        self.runner.run(Selection(worker="claude-code", settings={}), trust_host=True, reserve=0)
        return bin_dir, self.runner.state()["attempts"][-1]

    def test_a_service_with_no_request_size_limit_is_caught_by_the_checklist(self):
        bin_dir, attempt = self.run_service(seeded(Path(self.temp.name) / "seeded"))
        checklist = (bin_dir / "checklist.txt").read_text().split()
        self.assertEqual(checklist, [item["id"] for item in review_gate.security_checklist(
            knowledge.pack("backend")["security-baseline.md"])])
        self.assertEqual(attempt["review"]["verdict"], "request_changes")
        [blocker] = [item for item in attempt["review"]["findings"] if item["severity"] == "blocking"]
        self.assertEqual((blocker["category"], blocker["path"]), ("security", "server.go"))
        self.assertRegex(blocker["evidence"], r"SB-\d\d \(Request body size limit\)")
        self.assertEqual(attempt["outcome"], "rejected")

    def test_the_fixture_service_passes_the_same_review(self):
        _, attempt = self.run_service(SERVICE)
        self.assertEqual(attempt["review"]["verdict"], "approve")
        self.assertEqual(attempt["review"]["findings"], [])


if __name__ == "__main__":
    unittest.main()
