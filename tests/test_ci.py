"""A project's CI runs its gates, not a second list (P4-T11).

builder/ci.py reads a workflow, checks that ci.yml runs exactly the contract's command gates (the
runner's vesper.ci gate), lists a repository's CI gaps against the CI rule set (Git mode: advisories,
never an edit) and decides which runner gates a candidate gets (vesper.ci and vesper.actionlint).

The runner tests put a stand-in actionlint on PATH (gates run on the host here). ActionlintImageTests
runs the real, pinned actionlint in the sandbox image; it needs Docker and the image built from
the current Dockerfile (vesper sandbox build).
"""
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
import test_builder
import test_rc1

from builder import ci, seeds
from builder.contracts import BuilderError

NAMES = ("astro-site", "go-api", "vite-app")


def seed_ci(name):
    return (seeds.SEEDS / name / ".github" / "workflows" / "ci.yml").read_text()


def without_step(text, name):
    """The workflow with the step named `name` (and its following lines) taken out."""
    lines, out, skipping = text.splitlines(keepends=True), [], False
    for line in lines:
        if line.strip() == f"- name: {name}":
            skipping = True
            continue
        if skipping and (line.startswith("      - ") or not line.startswith("        ")):
            skipping = False
        if not skipping:
            out.append(line)
    return "".join(out)


GATE = ["python3", "-c", "import pathlib; assert pathlib.Path('first.txt').read_text() == 'one'"]


def workflow(*steps, job_extra=""):
    body = "".join(f"      - name: {name}\n        run: {run}\n" for name, run in steps)
    return ("name: ci\non:\n  pull_request:\n  push:\n    branches: [main]\npermissions:\n  contents: read\n"
            "jobs:\n  test:\n    runs-on: ubuntu-latest\n    timeout-minutes: 5\n" + job_extra
            + "    steps:\n      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1\n"
            + body)


GOOD = workflow(("Install", "pip install nothing"), ("G1", shlex.join(GATE)))


class ReaderTests(unittest.TestCase):
    def test_reads_the_seeds_and_vesper_s_own_workflow(self):
        for name in NAMES:
            with self.subTest(seed=name):
                data = ci.read_workflow(seed_ci(name))
                self.assertEqual(data["permissions"], {"contents": "read"})
                self.assertEqual(data["on"], {"pull_request": None, "push": {"branches": ["main"]}})
        own = ci.read_workflow((ROOT / ".github" / "workflows" / "checks.yml").read_text())
        self.assertEqual(own["jobs"]["unit"]["strategy"]["matrix"]["shard"], ["0", "1", "2", "3"])
        self.assertEqual(own["jobs"]["verify-macos"]["if"], "github.event_name == 'push'")

    def test_scalars_blocks_and_sequences(self):
        text = (
            "---\n"
            "# a comment\n"
            "on: [push, 'pull_request']  # events\n"
            "env:\n"
            "  A: \"x\\ty\"\n"
            "  B: 'it''s'\n"
            "  C: plain value # trailing comment\n"
            "  D: {}\n"
            "jobs:\n"
            "  j:\n"
            "    steps:\n"
            "    - name: literal\n"
            "      run: |\n"
            "        one\n"
            "\n"
            "          two\n"
            "    - name: folded\n"
            "      run: >-\n"
            "        a\n"
            "        b\n"
            "\n"
            "        c\n"
            "    - name: kept\n"
            "      run: |+\n"
            "        x\n"
            "\n"
            "    - - nested\n"
            "      - list\n"
            "    -\n"
            "      name: later\n"
            "      run: a long\n"
            "        plain line\n"
        )
        data = ci.read_workflow(text)
        self.assertEqual(data["on"], ["push", "pull_request"])
        self.assertEqual(data["env"], {"A": "x\ty", "B": "it's", "C": "plain value", "D": {}})
        steps = data["jobs"]["j"]["steps"]
        self.assertEqual(steps[0]["run"], "one\n\n  two\n")
        self.assertEqual(steps[1]["run"], "a b\nc")
        self.assertEqual(steps[2]["run"], "x\n\n")
        self.assertEqual(steps[3], ["nested", "list"])
        self.assertEqual(steps[4], {"name": "later", "run": "a long plain line"})

    def test_yaml_outside_the_subset_is_refused(self):
        for text in ("a: &anchor 1\n", "a: *alias\n", "a: !tag x\n", "a: {b: 1}\n", "a:\n\tb: 1\n",
                     "a: 'open\n", "a: 1\na: 2\n", "a: 1\n---\nb: 2\n", "a:\n    b: 1\n  c: 2\n",
                     "a: |2\n   x\n", "- a\n", "a: [b, [c]]\n"):
            with self.subTest(text=text), self.assertRaises(BuilderError):
                ci.read_workflow(text)


class HostileInputTests(unittest.TestCase):
    """A worker writes ci.yml, so no input may crash the runner: each one is a result, never an exception."""

    def test_parts_of_the_wrong_shape_and_deep_nesting_are_unreadable(self):
        for text, words in (
                (GOOD.replace("jobs:\n", "defaults: bash\njobs:\n"), "defaults in the workflow must be a mapping"),
                (workflow(("G1", shlex.join(GATE)), job_extra="    defaults: [a]\n"), "defaults in a job must be a mapping"),
                (GOOD.replace("jobs:\n", "defaults:\n  run: 3\njobs:\n"), "defaults: run: in the workflow"),
                ("- " * 3000 + "a\n", "nested more than 32 deep")):
            with self.subTest(words=words):
                problems = ci.gate_problems({"checks": [{"id": "G1", "command": GATE}]}, text)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn("is unreadable", problems[0])
                self.assertIn(words, problems[0])
                gaps = ci.rule_gaps({".github/workflows/a.yml": text})  # never reads defaults
                self.assertEqual(gaps[0]["rule"] == 15, "nested" in words)

    def test_chained_bare_items_are_siblings_not_recursion(self):
        self.assertEqual(ci.read_workflow("a:\n-\n-\n"), {"a": [None, None]})
        self.assertEqual(ci.read_workflow("a:\n  -\n    b: 1\n  -\n"), {"a": [{"b": "1"}, None]})
        contract = {"checks": [{"id": "G1", "command": GATE}]}
        problems = ci.gate_problems(contract, "on: push\njobs:\n  j:\n    steps:\n" + "    -\n" * 500)
        self.assertEqual(len(problems), 1)
        self.assertIn("is unreadable", problems[0])
        self.assertEqual(ci.rule_gaps({".github/workflows/x.yml": "-\n" * 3000})[0]["rule"], 15)
        nested = "a:\n" + "".join("  " * level + "-\n" for level in range(1, 60))
        self.assertIn("nested more than 32 deep", ci.rule_gaps({".github/workflows/x.yml": nested})[0]["evidence"])

    def test_a_long_line_reads_in_linear_time(self):
        import time
        started = time.monotonic()
        for line in ("a" + " " * 250_000 + "b: 1\n", "a" * 250_000 + ": b\n", "- " + "x " * 120_000 + "\n"):
            try:
                ci.read_workflow(line)
            except BuilderError:
                pass
        self.assertLess(time.monotonic() - started, 2)

    def test_mutated_workflows_never_raise(self):
        import random
        chooser = random.Random(11)
        texts = [seed_ci(name) for name in NAMES] + [(ROOT / ".github" / "workflows" / "checks.yml").read_text()]
        pieces = ["- ", ": ", "[", "]", "{", "}", '"', "'", "#", "|", ">", "&", "*", "\t", "  ", "\n", "---",
                  "defaults: x", "steps: 3", "jobs: []", "on: 5", "run: []", "name: [G]", "uses: [a]", "if:",
                  "types: [[a]]", "needs: [[b]]", "needs: 7", "pull_request: 3", "runs-on: [windows]"]
        for _ in range(2000):
            lines = chooser.choice(texts).splitlines(keepends=True)
            for _ in range(chooser.randint(1, 4)):
                at = chooser.randrange(len(lines))
                if chooser.random() < 0.5:
                    lines.insert(at, " " * chooser.randint(0, 8) + chooser.choice(pieces) + chooser.choice(pieces) + "\n")
                else:
                    cut = chooser.randint(0, len(lines[at]))
                    lines[at] = lines[at][:cut] + chooser.choice(pieces) + lines[at][cut:]
            text = "".join(lines)
            self.assertIsInstance(ci.gate_problems(seeds.manifest("go-api"), text), list)
            self.assertIsInstance(ci.rule_gaps({".github/workflows/x.yml": text}), list)


    def test_random_documents_never_raise(self):
        import random
        chooser = random.Random(7)
        tokens = ["-", "- ", "- a", "- a: b", "a:", "a: b", "b: |", "c: >-", "- - x", '"q": 1', "'k': v", "x: [a, b]",
                  "y: {}", "#c", "", "on: push", "jobs:", "steps:", "name: G1", "run: true", "defaults:", "run:",
                  "needs: [a]", "if: x", "types: [opened]", "runs-on: ${{ matrix.os }}"]
        for _ in range(1500):
            text = "".join(" " * chooser.choice([0, 0, 1, 2, 2, 4, 4, 6, 8]) + chooser.choice(tokens) + "\n"
                           for _ in range(chooser.randint(1, 300)))
            self.assertIsInstance(ci.gate_problems(seeds.manifest("go-api"), text), list)
            self.assertIsInstance(ci.rule_gaps({".github/workflows/x.yml": text}), list)


class GateMatchTests(unittest.TestCase):
    """The acceptance: a workflow that drops a gate fails the check."""

    def test_each_seed_s_ci_runs_exactly_its_gates(self):
        for name in NAMES:
            with self.subTest(seed=name):
                self.assertEqual(ci.gate_problems(seeds.manifest(name), seed_ci(name)), [])

    def test_a_workflow_that_drops_a_gate_fails(self):
        text = without_step(seed_ci("go-api"), "GO_VET")
        self.assertNotIn("GO_VET", text)
        self.assertEqual(ci.gate_problems(seeds.manifest("go-api"), text),
                         ["CI does not run gate GO_VET: add a step named GO_VET that runs: go vet ./..."])
        report, passed = ci.gate_report(seeds.manifest("go-api"), text)
        self.assertFalse(passed)
        self.assertIn("GO_VET", report)

    def test_a_changed_command_an_added_gate_and_a_skipped_gate_fail(self):
        contract = {"checks": [{"id": "G1", "command": GATE}]}
        self.assertEqual(ci.gate_problems(contract, GOOD), [])
        changed = workflow(("G1", "python3 -c 'print(1)'"))
        self.assertIn("the gate's command, word for word, is:", ci.gate_problems(contract, changed)[0])
        added = workflow(("G1", shlex.join(GATE)), ("EXTRA_TESTS", "pytest"))
        self.assertIn("the contract has no gate EXTRA_TESTS", ci.gate_problems(contract, added)[0])
        stepped = GOOD.replace("      - name: G1\n", "      - name: G1\n        if: github.event_name == 'push'\n")
        self.assertIn("an `if:` on the step", ci.gate_problems(contract, stepped)[0])
        jobbed = workflow(("G1", shlex.join(GATE)), job_extra="    if: false\n")
        self.assertIn("an `if:` on the job", ci.gate_problems(contract, jobbed)[0])
        tolerated = GOOD.replace("      - name: G1\n", "      - name: G1\n        continue-on-error: true\n")
        self.assertIn("continue-on-error lets CI pass", ci.gate_problems(contract, tolerated)[0])
        self.assertEqual(ci.gate_problems(contract, GOOD.replace("name: G1", "name: Tests")),
                         ["CI does not run gate G1: add a step named G1 that runs: " + shlex.join(GATE)])
        self.assertIn("is unreadable", ci.gate_problems(contract, "jobs: &x\n")[0])
        self.assertIn("was removed", ci.gate_report(contract, None)[0])

    def test_any_gate_style_name_the_contract_lacks_is_refused(self):
        contract = {"checks": [{"id": "G1", "command": GATE}]}
        for name in ("G2", "LINT", "E2E", "EXTRA_TESTS", "API-CHECK"):
            with self.subTest(name=name):
                problems = ci.gate_problems(contract, workflow(("G1", shlex.join(GATE)), (name, "pytest")))
                self.assertEqual(len(problems), 1)
                self.assertIn(f"the contract has no gate {name}", problems[0])
        for name in ("Install", "Lint setup", "Trivy (go.sum)"):
            with self.subTest(name=name):
                self.assertEqual(ci.gate_problems(contract, workflow(("G1", shlex.join(GATE)), (name, "true"))), [])

    def test_ci_runs_on_pull_requests_and_pushes(self):
        contract = {"checks": [{"id": "G1", "command": GATE}]}
        manual = GOOD.replace("on:\n  pull_request:\n  push:\n    branches: [main]\n", "on: workflow_dispatch\n")
        self.assertEqual(ci.gate_problems(contract, manual),
                         [("CI never runs the gates on pull_request or push: trigger on pull_request and on push "
                          "to the main branch")])
        pushes = GOOD.replace("  pull_request:\n", "")
        self.assertIn("never runs the gates on pull_request:", ci.gate_problems(contract, pushes)[0])

    def test_a_gate_step_runs_with_the_default_shell_from_the_root(self):
        contract = {"checks": [{"id": "G1", "command": GATE}]}
        self.assertEqual(ci.gate_problems(contract, GOOD.replace("        run: python3", "        shell: bash\n"
                                                                    "        run: python3")), [])
        for text, words in (
                (GOOD.replace("        run: python3", "        shell: python {0}\n        run: python3"),
                 "shell python {0} on the step"),
                (GOOD.replace("        run: python3", "        working-directory: web\n        run: python3"),
                 "working-directory web on the step"),
                (workflow(("G1", shlex.join(GATE)), job_extra="    defaults:\n      run:\n        working-directory: api\n"),
                 "working-directory api on the job's defaults"),
                (GOOD.replace("jobs:\n", "defaults:\n  run:\n    shell: pwsh\njobs:\n"),
                 "shell pwsh on the workflow's defaults")):
            with self.subTest(words=words):
                problems = ci.gate_problems(contract, text)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn(words, problems[0])

    def test_a_gate_ci_can_skip_another_way_fails(self):
        contract = {"checks": [{"id": "G1", "command": GATE}]}
        needs = GOOD.replace("jobs:\n", "jobs:\n  setup:\n    if: false\n    runs-on: ubuntu-latest\n    steps:\n"
                             "      - run: true\n").replace("    timeout-minutes: 5\n",
                                                          "    timeout-minutes: 5\n    needs: [setup]\n")
        windows = GOOD.replace("runs-on: ubuntu-latest", "runs-on: windows-latest")
        closed = GOOD.replace("  pull_request:\n", "  pull_request:\n    types: [closed]\n")
        for text, words in ((needs, "an `if:` on a job it needs"), (windows, "the default shell is pwsh"),
                            (closed, "types leaves out opened or synchronize")):
            with self.subTest(words=words):
                problems = ci.gate_problems(contract, text)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn(words, problems[0])
        listed = GOOD.replace("  pull_request:\n", "  pull_request:\n    types: [opened, synchronize, reopened]\n")
        self.assertEqual(ci.gate_problems(contract, listed), [])
        self.assertIn("opened or synchronize", ci.gate_problems(contract, GOOD.replace(
            "  pull_request:\n", "  pull_request:\n    types:\n      - [opened]\n"))[0])

    def test_if_always_is_no_skip_and_a_matrix_windows_runner_is(self):
        contract = {"checks": [{"id": "G1", "command": GATE}]}
        always = GOOD.replace("jobs:\n", "jobs:\n  setup:\n    if: always()\n    runs-on: ubuntu-latest\n    steps:\n"
                              "      - run: true\n").replace("    timeout-minutes: 5\n",
                                                           "    timeout-minutes: 5\n    needs: setup\n    if: ${{ always() }}\n")
        self.assertEqual(ci.gate_problems(contract, always), [])
        matrix = GOOD.replace("runs-on: ubuntu-latest", "runs-on: ${{ matrix.os }}\n    strategy:\n      matrix:\n"
                              "        os: [ubuntu-latest, windows-latest]")
        self.assertIn("the default shell is pwsh", ci.gate_problems(contract, matrix)[0])
        linux = matrix.replace(", windows-latest", "")
        self.assertEqual(ci.gate_problems(contract, linux), [])

    def test_a_gate_added_after_approval_may_be_in_ci_but_need_not(self):
        contract = {"checks": [{"id": "G1", "command": GATE}, {"id": "G_EXTRA", "command": ["true"]}]}
        self.assertEqual(ci.gate_problems(contract, GOOD, frozenset({"G_EXTRA"})), [])
        report, passed = ci.gate_report(contract, GOOD, frozenset({"G_EXTRA"}))
        self.assertTrue(passed)
        self.assertIn("added after approval, run in Vesper's sandbox only unless CI names them: G_EXTRA", report)
        named = workflow(("G1", shlex.join(GATE)), ("G_EXTRA", "true"))
        self.assertEqual(ci.gate_problems(contract, named, frozenset({"G_EXTRA"})), [])
        wrong = workflow(("G1", shlex.join(GATE)), ("G_EXTRA", "false"))
        self.assertIn("word for word, is: true", ci.gate_problems(contract, wrong, frozenset({"G_EXTRA"}))[0])
        self.assertIn("CI does not run gate G_EXTRA", ci.gate_problems(contract, GOOD)[0])

    def test_a_record_only_gate_runs_with_continue_on_error(self):
        contract = {"checks": [{"id": "G1", "command": GATE, "blocking": False}]}
        self.assertIn("needs continue-on-error: true", ci.gate_problems(contract, GOOD)[0])
        recorded = GOOD.replace("      - name: G1\n", "      - name: G1\n        continue-on-error: true\n")
        self.assertEqual(ci.gate_problems(contract, recorded), [])
        for spelling in ("True", "TRUE"):  # YAML reads each as true (review note on #104)
            with self.subTest(spelling=spelling):
                self.assertEqual(ci.gate_problems(contract, recorded.replace(": true", ": " + spelling)), [])
                blocking = {"checks": [{"id": "G1", "command": GATE}]}
                self.assertIn("continue-on-error lets CI pass",
                              ci.gate_problems(blocking, recorded.replace(": true", ": " + spelling))[0])
        self.assertEqual(ci.gate_problems({"checks": [{"id": "G1", "command": GATE}]},
                                          recorded.replace(": true", ": False")), [])

    def test_gates_on_vesper_s_own_files_stay_out_of_ci(self):
        contract = {"checks": [
            {"id": "G1", "command": GATE},
            {"id": "G2", "script": "gate.py"},
            {"id": "DESIGN_TOKENS", "command": ["node", ".vesper-design/gate.ts", "tokens"],
             "overlay": {"from": "design-gates", "to": ".vesper-design"}}]}
        self.assertEqual(ci.ci_gates(contract)[1], {"G2", "DESIGN_TOKENS"})
        self.assertEqual(ci.gate_problems(contract, GOOD), [])
        overlay = workflow(("G1", shlex.join(GATE)), ("DESIGN_TOKENS", "node .vesper-design/gate.ts tokens"))
        self.assertIn("does not ship", ci.gate_problems(contract, overlay)[0])

    def test_which_runner_gates_a_candidate_gets(self):
        files = {ci.CI_FILE: ["x", 0o644], "app.js": ["y", 0o644]}
        plain = {"app.js": ["y", 0o644]}
        cases = (
            # git mode, final job, changed paths, candidate -> gates
            (False, True, ["app.js"], files, [ci.CI_GATE, ci.ACTIONLINT_GATE]),
            (False, False, ["app.js"], files, []),
            (False, False, [ci.CI_FILE], files, [ci.CI_GATE, ci.ACTIONLINT_GATE]),
            (False, False, [ci.CI_FILE], plain, [ci.CI_GATE]),          # ci.yml removed by this job
            (False, True, ["app.js"], plain, []),
            (False, False, [".github/workflows/other.yaml"], {**plain, ".github/workflows/other.yaml": ["z", 0o644]},
             [ci.ACTIONLINT_GATE]),
            (True, True, ["app.js"], files, []),                        # the user's CI, untouched
            (True, False, [ci.CI_FILE], files, [ci.ACTIONLINT_GATE]),  # a CI task in Git mode
        )
        for git_mode, final, changed, candidate, gates in cases:
            with self.subTest(git_mode=git_mode, final=final, changed=changed):
                self.assertEqual(ci.runner_gates(git_mode=git_mode, final=final, changed=changed,
                                                 candidate=candidate), gates)
        self.assertTrue(ci.is_workflow(".github/workflows/a.yaml"))
        self.assertFalse(ci.is_workflow(".github/workflows/sub/a.yml"))
        self.assertFalse(ci.is_workflow(".github/dependabot.yml"))


WEAK = """name: tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: ./local-action
      - run: make test
  call:
    uses: org/repo/.github/workflows/shared.yml@main
"""


class RuleGapTests(unittest.TestCase):
    def test_weak_ci_has_a_gap_per_rule(self):
        gaps = ci.rule_gaps({".github/workflows/tests.yml": WEAK})
        self.assertEqual(sorted(gap["rule"] for gap in gaps), [6, 8, 9, 10, 11, 12, 14])
        for item in gaps:
            self.assertEqual((item["severity"], item["category"]), ("advisory", "ci"))
            self.assertTrue(item["evidence"].startswith(f"{ci.RULES} rule {item['rule']}:"))
        pins = next(item for item in gaps if item["rule"] == 12)["evidence"]
        self.assertIn("actions/checkout@v4", pins)
        self.assertIn("shared.yml@main", pins)
        self.assertNotIn("local-action", pins)
        timeouts = next(item for item in gaps if item["rule"] == 10)["evidence"]
        self.assertIn("job test", timeouts)
        self.assertNotIn("call", timeouts)

    def test_a_wildcard_push_and_cancelling_every_event_are_gaps(self):
        base = seed_ci("go-api")
        wildcard = base.replace("branches: [main]", "branches: ['**']")
        self.assertEqual([gap["rule"] for gap in ci.rule_gaps({ci.CI_FILE: wildcard})], [9])
        everywhere = base.replace("cancel-in-progress: ${{ github.event_name == 'pull_request' }}",
                                  "cancel-in-progress: true")
        self.assertEqual([gap["rule"] for gap in ci.rule_gaps({ci.CI_FILE: everywhere})], [8])
        self.assertEqual([gap["rule"] for gap in ci.rule_gaps({ci.CI_FILE: everywhere.replace(
            "cancel-in-progress: true", "cancel-in-progress: True")})], [8])
        loud = base.replace("persist-credentials: false", "persist-credentials: False")
        self.assertNotEqual(loud, base)
        self.assertEqual(ci.rule_gaps({ci.CI_FILE: loud}), [])  # review note on #105

    def test_the_seeds_follow_the_rule_set_and_an_unreadable_file_is_one_gap(self):
        for name in NAMES:
            with self.subTest(seed=name):
                self.assertEqual(ci.rule_gaps({ci.CI_FILE: seed_ci(name)}), [])
        gaps = ci.rule_gaps({".github/workflows/odd.yml": "on: &x push\n"})
        self.assertEqual([gap["rule"] for gap in gaps], [15, 14])
        self.assertEqual(ci.rule_gaps({}), [])


def stand_in_actionlint(folder):
    """An actionlint on PATH that records its arguments and fails on a workflow that says BROKEN."""
    folder.mkdir(parents=True, exist_ok=True)
    tool = folder / "actionlint"
    tool.write_text(f"#!/bin/sh\necho \"$@\" > {shlex.quote(str(folder.parent / 'actionlint-args'))}\n"
                    "if grep -rq BROKEN .github/workflows; then echo 'ci.yml:1:1: broken [syntax-check]'; exit 1; fi\n")
    tool.chmod(0o755)
    return folder


class RunnerGateTests(unittest.TestCase):
    """vesper.ci and vesper.actionlint run with the gates in a build run (host, stand-in actionlint)."""
    write_plan = test_builder.BuilderTests.write_plan
    args = test_builder.BuilderTests.args
    command = test_builder.BuilderTests.command
    approve = test_builder.BuilderTests.approve
    candidate = test_builder.BuilderTests.candidate

    def setUp(self):
        test_builder.BuilderTests.setUp(self)
        self.env = {**os.environ, "PATH": f"{stand_in_actionlint(self.project.parent / 'bin')}{os.pathsep}"
                    + os.environ.get("PATH", os.defpath)}
        workflows = self.project / "seed" / ".github" / "workflows"
        workflows.mkdir(parents=True)
        (workflows / "ci.yml").write_text(GOOD)
        self.plan = {
            "title": "Fixture", "delivery": "local CLI",
            "requirements": [{"id": "R1", "description": "one file", "checks": ["G1"]}],
            "checks": [{"id": "G1", "command": GATE}],
            "jobs": [{"id": "J1", "role": "backend", "goal": "write first",
                      "paths": ["first.txt", ".github/workflows/ci.yml"], "depends_on": [], "checks": ["G1"],
                      "max_attempts": 3}]}
        self.write_plan()

    def submit(self, workflow_text, code):
        self.approve()
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("one")
        if workflow_text is not None:
            (workspace / ".github" / "workflows" / "ci.yml").write_text(workflow_text)
        self.command("submit", attempt["id"], code=code, env=self.env)
        done = self.command("status")["attempts"][-1]
        return done, {item["id"]: item for item in done["checks"]}

    def test_a_workflow_that_runs_the_gates_passes_both_runner_gates(self):
        done, checks = self.submit(None, 0)
        self.assertEqual(done["outcome"], "accepted")
        self.assertEqual({name: item["exit_code"] for name, item in checks.items()},
                         {"vesper.ci": 0, ci.ACTIONLINT_GATE: 0, "G1": 0})
        self.assertIn("OK: it runs every command gate", (self.project / checks["vesper.ci"]["log"]).read_text())

    def test_a_worker_that_drops_a_gate_from_ci_is_rejected(self):
        done, checks = self.submit(workflow(("Install", "pip install nothing")), 1)
        self.assertEqual(done["outcome"], "rejected")
        self.assertEqual(checks["vesper.ci"]["exit_code"], 1)
        self.assertIn("CI does not run gate G1", (self.project / checks["vesper.ci"]["log"]).read_text())
        self.assertIn("CI does not run gate G1", done["reason"])

    def test_a_malformed_workflow_is_rejected_not_a_crash(self):
        done, checks = self.submit(GOOD.replace("jobs:\n", "defaults: bash\njobs:\n"), 1)
        self.assertEqual(done["outcome"], "rejected")
        self.assertEqual(checks["vesper.ci"]["exit_code"], 1)
        self.assertIn("defaults in the workflow must be a mapping", done["reason"])

    def test_a_check_added_after_approval_does_not_wedge_the_final_job(self):
        self.plan["jobs"][0]["paths"] = ["first.txt"]  # not a CI task: J1 cannot change ci.yml
        self.write_plan()
        self.approve()
        self.command("add-check", "--id", "G_EXTRA", "--command", "true", "--jobs", "J1", "--reason", "QA: extra",
                     env=self.env)
        attempt, workspace = self.candidate("J1")
        (workspace / "first.txt").write_text("one")
        self.command("submit", attempt["id"], env=self.env)
        done = self.command("status")["attempts"][-1]
        checks = {item["id"]: item for item in done["checks"]}
        self.assertEqual(done["outcome"], "accepted")
        self.assertEqual({name: item["exit_code"] for name, item in checks.items()},
                         {"vesper.ci": 0, ci.ACTIONLINT_GATE: 0, "G1": 0, "G_EXTRA": 0})
        self.assertIn("added after approval", (self.project / checks["vesper.ci"]["log"]).read_text())

    def test_a_broken_workflow_fails_actionlint(self):
        done, checks = self.submit(GOOD + "# BROKEN\n", 1)
        self.assertEqual(done["outcome"], "rejected")
        self.assertEqual(checks[ci.ACTIONLINT_GATE]["exit_code"], 1)
        self.assertEqual((self.project.parent / "actionlint-args").read_text().strip(),
                         "-shellcheck= -pyflakes= .github/workflows/ci.yml")

    def test_without_a_workflow_neither_runner_gate_runs(self):
        (self.project / "seed" / ".github" / "workflows" / "ci.yml").unlink()
        self.plan["jobs"][0]["paths"] = ["first.txt"]
        self.write_plan()
        _, checks = self.submit(None, 0)
        self.assertEqual(set(checks), {"G1"})

    def test_review_warns_when_the_seed_s_ci_misses_a_gate(self):
        (self.project / "seed" / ".github" / "workflows" / "ci.yml").write_text(workflow())
        self.plan["jobs"][0]["paths"] = ["first.txt"]
        self.write_plan()
        warnings = self.command("review", "--json")["warnings"]
        self.assertEqual(len(warnings), 1)
        self.assertIn("does not run exactly the contract's command gates yet", warnings[0])
        self.assertIn("CI does not run gate G1", warnings[0])
        self.assertIn("no job may change it", warnings[0])
        sheet = subprocess.run(self.args("review"), capture_output=True, text=True, check=True).stdout
        self.assertIn(warnings[0], sheet)


class GitModeTests(unittest.TestCase):
    """The acceptance: a Git-mode fixture with weak CI produces advisories and no edit. It borrows
    TeamTests' helpers rather than subclassing it, so TeamTests' own tests do not run twice."""
    cli = test_rc1.TeamTests.cli
    git = test_rc1.TeamTests.git
    plan = test_rc1.TeamTests.plan
    approve = test_rc1.TeamTests.approve
    submit = test_rc1.TeamTests.submit

    def setUp(self):
        test_rc1.TeamTests.setUp(self)
        (self.repo / ".github" / "workflows").mkdir(parents=True)
        (self.repo / ".github" / "workflows" / "tests.yml").write_text(WEAK)
        self.git("add", ".")
        self.git("commit", "-qm", "weak CI")
        self.env["PATH"] = f"{stand_in_actionlint(self.root / 'bin')}{os.pathsep}{self.env.get('PATH', os.defpath)}"

    def test_weak_ci_becomes_advisories_and_the_run_leaves_it_alone(self):
        project, command = self.plan()
        review = command("review", "--json")
        self.assertEqual(len(review["warnings"]), 1)
        self.assertIn("7 gaps against the CI rule set", review["warnings"][0])
        self.assertIn(review["warnings"][0], command("review", binary=True).decode())  # listed once
        items = [item for item in command("status")["backlog"] if item["source"] == "ci-rules"]
        self.assertEqual(sorted(item["rule"] for item in items), [6, 8, 9, 10, 11, 12, 14])
        self.assertTrue(all(item["status"] == "noted" and item["category"] == "ci" for item in items))
        self.assertEqual({item["path"] for item in items}, {".github/workflows/tests.yml", ".github/workflows"})
        self.approve(command)
        self.submit(command)
        attempt = command("status")["active"]  # verified, waiting for its review
        self.assertEqual([item["id"] for item in attempt["checks"]], ["G1"])  # neither runner gate
        self.assertEqual((self.repo / ".github" / "workflows" / "tests.yml").read_text(), WEAK)
        self.assertEqual((project / "seed" / ".github" / "workflows" / "tests.yml").read_text(), WEAK)
        self.assertEqual(self.git("status", "--porcelain"), b"")

    def test_a_repair_of_vesper_lists_no_ci_advisories(self):
        from builder.runner import Runner
        project = self.root / "maintenance"
        (project / "seed" / ".github" / "workflows").mkdir(parents=True)
        (project / "seed" / ".github" / "workflows" / "tests.yml").write_text(WEAK)
        bundle = {"intake": {"mode": "maintenance", "repository": {"path": str(ROOT), "commit": "0" * 40}},
                  "seed": {".github/workflows/tests.yml": ["x", 0o644]}}
        self.assertEqual(Runner(project).ci_review({"checks": [], "jobs": []}, bundle), [])
        self.assertFalse((project / ".builder").exists())

    def test_a_ci_task_in_git_mode_gets_actionlint_but_not_the_gate_match(self):
        project, command = self.plan()
        contract = json.loads((project / "plan" / "contract.json").read_text())
        contract["jobs"][0]["paths"].append(".github/workflows/tests.yml")
        (project / "plan" / "contract.json").write_text(json.dumps(contract))
        self.approve(command)
        attempt = command("prepare")
        workspace = Path(attempt["workspace"])
        (workspace / "app.js").write_text("export const loading = false;\n")
        (workspace / ".github" / "workflows" / "tests.yml").write_text(WEAK.replace("@v4", "@" + "a" * 40))
        command("submit", attempt["id"])
        done = command("status")["active"]
        self.assertEqual([item["id"] for item in done["checks"]], [ci.ACTIONLINT_GATE, "G1"])


def image_ready():
    from test_sandbox import engine_ready
    return engine_ready()


@unittest.skipUnless(image_ready(), "Docker and the sandbox image are needed (vesper sandbox build)")
class ActionlintImageTests(unittest.TestCase):
    """The pinned actionlint in the sandbox image passes the seeds' workflows and fails a broken one."""

    def actionlint(self, text):
        from builder.sandbox import Docker
        image = Docker().check().ref()
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / ".github" / "workflows"
            folder.mkdir(parents=True)
            (folder / "ci.yml").write_text(text)
            return subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{temp}:/work:ro", "-w",
                                   "/work", image, *ci.ACTIONLINT, ".github/workflows/ci.yml"], capture_output=True, text=True,
                                  check=False, timeout=120)

    def test_the_seeds_pass_and_a_broken_workflow_fails(self):
        for name in NAMES:
            with self.subTest(seed=name):
                result = self.actionlint(seed_ci(name))
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        broken = seed_ci("go-api").replace("runs-on: ubuntu-latest", "runs-on: ubuntu-latest\n    needs: nowhere", 1)
        result = self.actionlint(broken)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("nowhere", result.stdout)


if __name__ == "__main__":
    unittest.main()
