"""P5-T10: the planning-stage writers are guarded, told their shapes and scoped safely (findings 84-88).

- `draft-design`, `draft-checks`, `review-plan`, `explore` and `spike` are checked by the reserve guard
  before they start, like an attempt, and pause the same way (finding 84).
- A round that also changed files outside its scope copies the in-scope changes and refuses only the
  others, named and kept for the owner (finding 85).
- The designer is told the shapes `review` checks, and `draft-design` checks its files at the end of the
  round, resuming the designer with the errors before anything is copied (finding 86).
- `draft-checks` tells QA the plan's depth and takes the owner's note (finding 87).
- Round 1 is sketches only, light at 375 and 1280 px; directions name distinct interaction models
  (finding 88).
"""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
import test_design
import test_exploratory
import test_limit_pause
import test_planning

from builder import design, usage
from builder.brains import Selection
from builder.contracts import BuilderError, inventory
from builder.pause import LimitReached
from builder.team import validate_design

ROOT = Path(__file__).resolve().parents[1]
PNG = test_design.PNG

# A stand-in `claude` for a planning writer. bin/spec.json holds "files" (path -> text, "<PNG>" for a
# PNG, null to delete) written on the first call, and "fixes": [[words, files]], each written on a later
# call whose prompt holds its words. Every call is logged to bin/calls.jsonl.
WRITER = r"""
import json, os, sys
from pathlib import Path
HERE = Path(sys.argv[0]).resolve().parent
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 16
prompt = sys.stdin.read()
args = sys.argv[1:]
log = HERE / 'calls.jsonl'
first = not log.exists()
with log.open('a') as file:
    file.write(json.dumps({'argv': args, 'prompt': prompt}) + '\n')
# Like claude in a sandbox: the session's transcript in its config folder, so it can be resumed.
config = os.environ.get('CLAUDE_CONFIG_DIR')
session = next((args[args.index(flag) + 1] for flag in ('--session-id', '--resume') if flag in args), None)
if config and session:
    transcript = Path(config) / 'projects' / '-work' / (session + '.jsonl')
    transcript.parent.mkdir(parents=True, exist_ok=True)
    with transcript.open('a') as file:
        file.write(json.dumps({'prompt': prompt[:100]}) + '\n')
spec = json.loads((HERE / 'spec.json').read_text())

def write(files):
    for name, text in files.items():
        path = Path(name)
        if text is None:
            path.unlink(missing_ok=True)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(PNG if text == '<PNG>' else text.encode())

if first:
    write(spec.get('files', {}))
    for name, target in spec.get('links', {}).items():
        Path(name).symlink_to(target)
for words, files in spec.get('fixes', []):
    if not first and words in prompt:
        write(files)
if not first and spec.get('fail_later'):
    print('the fix call crashed', file=sys.stderr)
    raise SystemExit(1)
print(json.dumps({'type': 'result', 'result': 'Drafted [verified: rendered them].'}))
"""


def stand_in_writer(test, spec):
    bin_dir = Path(test.temp.name) / "writer-bin"
    bin_dir.mkdir(exist_ok=True)
    exe = bin_dir / "claude"
    exe.write_text(f"#!{sys.executable}\n" + WRITER)
    exe.chmod(0o700)
    (bin_dir / "spec.json").write_text(json.dumps(spec))
    (bin_dir / "calls.jsonl").unlink(missing_ok=True)
    patcher = mock.patch.dict(os.environ, {"PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]})
    patcher.start()
    test.addCleanup(patcher.stop)
    return bin_dir


def calls(bin_dir):
    path = bin_dir / "calls.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []


def own_state(test):
    """A usage ledger of the test's own (VESPER_STATE_DIR)."""
    state = tempfile.mkdtemp(prefix="vesper-state-", dir=test.temp.name)
    patcher = mock.patch.dict(os.environ, {"VESPER_STATE_DIR": state})
    patcher.start()
    test.addCleanup(patcher.stop)


def crowded_ledger(session=72.0):
    """Five calibrated runs (0.5 % of the session per 1k weighted tokens, 10k-token calls) and a reading
    of ``session`` % a minute ago: one more call is projected at 5 %, past a 25 % reserve from 72 %."""
    now = datetime.now(UTC)

    def at(minutes):
        return (now - timedelta(minutes=minutes)).isoformat(timespec="seconds")

    rows = []
    for number in range(5):
        start, run, level = 200 - 30 * number, f"calibration-{number}", 5.0 + 10 * number
        rows.append({"kind": "reading", "account": "claude", "session": level, "week": 20.0 + number,
                     "at": at(start), "mark": "before", "run": run})
        for offset, role in ((2, "backend"), (4, "reviewer")):
            rows.append({"kind": "call", "run": run, "job": "J1", "role": role, "brain": "strong",
                         "adapter": "claude-code", "account": "claude", "model": None, "effort": None,
                         "start": at(start - offset), "end": at(start - offset - 1), "tokens": 10000})
        rows.append({"kind": "reading", "account": "claude", "session": level + 10.0, "week": 20.5 + number,
                     "at": at(start - 10), "mark": "after", "run": run})
    rows.append({"kind": "reading", "account": "claude", "session": session, "week": 30.0, "at": at(1)})
    for row in rows:
        usage.append(row)


def no_launch(*args, **kwargs):
    raise AssertionError("the guard should have paused before the brain started")


# --- 1. the reserve guard before each planning writer --------------------------------------------

class PlanningGuardTests(test_design.Base):
    """A build run with a frontend job (test_design's), its own ledger, crowded past the reserve."""

    def setUp(self):
        super().setUp()
        own_state(self)
        crowded_ledger()
        self.brain = Selection(worker="claude-code", settings={}).worker("designer")

    def paused(self, call):
        with mock.patch("builder.brains.launch", side_effect=no_launch), \
                mock.patch("builder.brains.load_settings", return_value={}):
            with self.assertRaises(LimitReached) as caught:
                call()
        pause = caught.exception.pause
        self.assertEqual(pause["reason"], "reserve")
        self.assertEqual((pause["account"], pause["limit"]), ("claude", "session"))
        self.assertGreater(pause["projected"], pause["threshold"])
        self.assertIn("did not start", pause["message"])
        self.assertFalse((self.runner.control / "rounds").exists())
        return pause

    def test_draft_design_and_draft_checks_pause_before_they_start(self):
        from builder.qa import draft_checks
        self.paused(lambda: design.draft_design(self.runner, self.brain, None, True, timeout=60))
        self.paused(lambda: draft_checks(self.runner, self.brain, None, True, timeout=60))

    def test_the_critique_pauses_before_it_starts_and_spends_no_critique(self):
        from builder.planning import review_plan
        test_design.write_design(self.root)  # a plan review accepts
        with mock.patch("builder.brains.command"):
            self.paused(lambda: review_plan(self.runner, brain=self.brain, trust_host=True))
        history = self.runner.control / "plan-critique-attempts.json"
        self.assertTrue(not history.exists() or set(json.loads(history.read_text()).values()) <= {0})

    def test_a_spike_pauses_before_the_owner_is_asked(self):
        from builder.spike import spike
        with mock.patch("builder.approvals.confirm", side_effect=AssertionError("asked the owner")):
            self.paused(lambda: spike(self.runner, self.brain, None, True, question="Is SQLite fast enough?",
                                      timeout=60))

    def test_with_ignore_limits_it_starts_and_notes_the_limit(self):
        bin_dir = stand_in_writer(self, {"files": sketch_files()})
        with mock.patch("builder.brains.load_settings", return_value={}):
            result = design.draft_design(self.runner, self.brain, None, True, timeout=60, ignore_limits=True,
                                         task="anything")
        self.assertEqual(len(calls(bin_dir)), 1)
        self.assertTrue(any("--ignore-limits" in note for note in result["limit_notes"]), result["limit_notes"])

    def test_under_the_reserve_the_writer_starts(self):
        usage.append({"kind": "reading", "account": "claude", "session": 10.0, "week": 30.0,
                      "at": datetime.now(UTC).isoformat(timespec="seconds")})
        bin_dir = stand_in_writer(self, {"files": sketch_files()})
        with mock.patch("builder.brains.load_settings", return_value={}):
            design.draft_design(self.runner, self.brain, None, True, timeout=60, task="anything")
        self.assertEqual(len(calls(bin_dir)), 1)

    def test_the_commands_take_ignore_limits(self):
        for name in ("draft-design", "draft-checks", "review-plan", "explore", "spike"):
            helped = subprocess.run([sys.executable, "-B", str(ROOT / "vesper.py"), name, "--help"],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(helped.returncode, 0, helped.stderr)
            self.assertIn("--ignore-limits", helped.stdout, name)


class ExploreGuardTests(test_exploratory.Base):
    def test_the_explore_command_pauses_before_it_starts(self):
        self.approve()
        self.submit()
        own_state(self)
        crowded_ledger()
        from builder import exploratory
        with mock.patch("builder.brains.launch", side_effect=no_launch), \
                mock.patch("builder.brains.load_settings", return_value={}):
            with self.runner.lock(), self.assertRaises(LimitReached) as caught:
                exploratory.explore(self.runner, self.brain(), None, True, timeout=60)
        self.assertEqual(caught.exception.pause["reason"], "reserve")
        self.assertFalse(self.runner.state()["active"].get("exploratory"))


# --- 2. scope: keep the in-scope work, refuse only the rest ---------------------------------------

class ScopeTests(unittest.TestCase):
    """A bug-fix run (no design checks apply): what the designer or QA writes outside its scope."""

    setUp = test_planning.PlanningTests.setUp

    def brain(self):
        return Selection(worker="claude-code", settings={}).worker("designer")

    def test_a_round_that_edited_plan_design_md_keeps_its_design_work_and_names_the_refused_file(self):
        before = (self.root / "plan" / "design.md").read_text()
        stand_in_writer(self, {"files": {"plan/design/notes.md": "the designer's work\n",
                                         "plan/design.json": '{"audience": "x"}',
                                         "plan/design.md": "rewritten by the designer\n"}})
        result = design.draft_design(self.runner, self.brain(), None, True, timeout=60)
        self.assertEqual(result["changed"], ["plan/design.json", "plan/design/notes.md"])
        self.assertEqual(result["refused"], ["plan/design.md"])
        self.assertEqual((self.root / "plan" / "design" / "notes.md").read_text(), "the designer's work\n")
        self.assertEqual((self.root / "plan" / "design.md").read_text(), before)
        kept = self.root / result["refused_kept"]
        self.assertEqual((kept / "plan" / "design.md").read_text(), "rewritten by the designer\n")
        self.assertIn("plan/design.md", result["next"])

    def test_seed_kit_and_new_top_level_edits_are_refused_and_the_rest_is_kept(self):
        (self.root / "seed" / "app.js").write_text("export {};\n")
        stand_in_writer(self, {"files": {"plan/design/notes.md": "kept\n", "seed/app.js": "changed\n",
                                         "kit/sketch.py": "changed\n", "scratch.txt": "mine\n",
                                         "plan/contract.json": None}})
        contract = (self.root / "plan" / "contract.json").read_text()
        result = design.draft_design(self.runner, self.brain(), None, True, timeout=60)
        self.assertEqual(result["changed"], ["plan/design/notes.md"])
        self.assertEqual(result["refused"], ["kit/sketch.py", "plan/contract.json", "scratch.txt", "seed/app.js"])
        self.assertEqual((self.root / "seed" / "app.js").read_text(), "export {};\n")
        self.assertEqual((self.root / "plan" / "contract.json").read_text(), contract)
        kept = self.root / result["refused_kept"]
        self.assertEqual((kept / "seed" / "app.js").read_text(), "changed\n")
        self.assertEqual((kept / "scratch.txt").read_text(), "mine\n")
        self.assertFalse((kept / "plan" / "contract.json").exists())  # a deletion is named, nothing to keep

    def test_a_refused_folder_is_named_once_and_a_large_file_is_named_not_kept(self):
        from builder import pause
        stand_in_writer(self, {"files": {"plan/design/notes.md": "kept\n", "scratch/a.txt": "a\n",
                                         "scratch/big.bin": "x" * 64}})
        with mock.patch.object(pause, "REFUSED_FILE_LIMIT", 32):
            result = design.draft_design(self.runner, self.brain(), None, True, timeout=60)
        self.assertEqual(result["refused"], ["scratch/"])
        kept = self.root / result["refused_kept"]
        self.assertEqual((kept / "scratch" / "a.txt").read_text(), "a\n")
        self.assertFalse((kept / "scratch" / "big.bin").exists())
        self.assertIn("scratch/big.bin", (kept / "not-kept.txt").read_text())

    def test_a_link_or_unsafe_name_in_seed_refuses_the_seed_whole_and_keeps_the_rest(self):
        # Round 2 of review: inventory raised on seed/ after the round, which deleted it.
        (self.root / "seed" / "app.js").write_text("export {};\n")
        for extra in ({"files": {"seed/node_modules/x.js": "x\n"}}, {"links": {"seed/link.js": "app.js"}}):
            with self.subTest(extra=extra):
                shutil.rmtree(self.root / "plan" / "design", ignore_errors=True)
                spec = {"files": {"plan/design/notes.md": "kept\n", **extra.get("files", {})},
                        "links": extra.get("links", {})}
                stand_in_writer(self, spec)
                result = design.draft_design(self.runner, self.brain(), None, True, timeout=60)
                self.assertEqual(result["changed"], ["plan/design/notes.md"])
                self.assertEqual(result["refused"], ["seed/"])
                self.assertEqual(sorted(path.name for path in (self.root / "seed").iterdir()), ["app.js"])

    def test_a_round_with_only_refused_edits_changes_nothing_in_the_run(self):
        stand_in_writer(self, {"files": {"plan/product.md": "rewritten\n"}})
        before = inventory(self.root / "plan")
        result = design.draft_design(self.runner, self.brain(), None, True, timeout=60)
        self.assertEqual((result["changed"], result["refused"]), ([], ["plan/product.md"]))
        self.assertEqual(inventory(self.root / "plan"), before)

    def test_a_qa_round_that_edited_seed_keeps_its_checks(self):
        from builder.qa import draft_checks
        (self.root / "seed" / "server.py").write_text("VERSION = 1\n")
        stand_in_writer(self, {"files": {"checks/notes.md": "QA's work\n", "seed/server.py": "VERSION = 9\n"}})
        result = draft_checks(self.runner, self.brain(), None, True, timeout=60)
        self.assertEqual(result["changed"], ["checks/notes.md"])
        self.assertEqual(result["refused"], ["seed/server.py"])
        self.assertEqual((self.root / "seed" / "server.py").read_text(), "VERSION = 1\n")
        self.assertEqual((self.root / result["refused_kept"] / "seed" / "server.py").read_text(), "VERSION = 9\n")

    def test_a_kept_qa_round_that_edited_known_good_resumes_and_keeps_its_checks(self):
        # Round 3 of review: the resumed round hit "QA changed known-good/" and was deleted.
        from builder.qa import draft_checks
        tree = Path(self.temp.name) / "solution"
        tree.mkdir()
        (tree / "server.py").write_text("VERSION = 2\n")
        contract = (self.root / "plan" / "contract.json").read_text()
        stand_in_writer(self, {"files": {"checks/notes.md": "QA's work\n", "known-good/server.py": "edited\n",
                                         "plan/contract.json": "{not json"},
                               "fixes": [["Vesper checked your files", {"plan/contract.json": contract}]]})
        with self.assertRaisesRegex(BuilderError, "kept"):
            draft_checks(self.runner, self.brain(), None, True, timeout=60, known_good=tree)
        # A second stop before the fix (the contract still broken) must not drop the refused edit.
        with self.assertRaisesRegex(BuilderError, "kept"), \
                mock.patch("builder.pause.CHECKS_PROMPT", "Fix: {problems}\n"):
            draft_checks(self.runner, self.brain(), None, True, timeout=60, known_good=tree)
        result = draft_checks(self.runner, self.brain(), None, True, timeout=60, known_good=tree)
        self.assertEqual(result["changed"], ["checks/notes.md"])
        self.assertEqual(result["refused"], ["known-good/server.py"])
        self.assertEqual((tree / "server.py").read_text(), "VERSION = 2\n")
        self.assertEqual((self.root / result["refused_kept"] / "known-good" / "server.py").read_text(), "edited\n")

    def test_a_kept_qa_round_whose_fix_call_fails_is_kept(self):
        from builder.qa import draft_checks
        stand_in_writer(self, {"files": {"checks/notes.md": "QA's work\n", "plan/contract.json": "{not json"},
                               "fail_later": True})
        with self.assertRaisesRegex(BuilderError, "kept"):
            draft_checks(self.runner, self.brain(), None, True, timeout=60)
        rounds = self.runner.control / "rounds" / "qa"
        before = json.loads((rounds / "round.json").read_text())
        self.assertEqual("checks", before["reason"])
        first = before["problems"]
        self.assertTrue(first)
        with self.assertRaisesRegex(BuilderError, "the call fixing Vesper's checks failed"):
            draft_checks(self.runner, self.brain(), None, True, timeout=60)
        self.assertTrue((rounds / "workspace" / "checks" / "notes.md").is_file())
        kept = json.loads((rounds / "round.json").read_text())
        self.assertEqual("checks", kept["reason"])
        self.assertEqual(first, kept["problems"])  # the original problem survives the failed fix call

    def test_the_task_text_names_the_read_only_plan_files(self):
        self.assertIn("plan/design.md", design.DRAFT_TASK)
        self.assertIn("read-only", design.DRAFT_TASK.split("plan/design.md", 1)[1][:200])


# --- 3. shapes, and the checks at the end of the round --------------------------------------------

SKETCH_DESIGN = {
    "audience": "Two warehouse operators", "primary_task": "Find a pending shipment",
    "representative_content": "Order 42 and a failed save", "avoid": "Interchangeable dashboard cards",
    "directions": [
        {"name": "Ledger", "composition": "Grouped rows", "benefit": "Scan", "tradeoff": "Dense",
         "interaction": "Scan a table, act inline"},
        {"name": "Timeline", "composition": "A single ordered timeline", "benefit": "Focus", "tradeoff": "Tall",
         "interaction": "Scroll one feed, open a drawer"},
        {"name": "Board", "composition": "Columns by status", "benefit": "Overview", "tradeoff": "Wide",
         "interaction": "Drag cards between columns"},
    ],
}


def sketch_files(spec=None, *, names=("Ledger", "Timeline", "Board")):
    files = {"plan/design.json": json.dumps(spec or SKETCH_DESIGN),
             "plan/design/brief.json": json.dumps(test_design.BRIEF)}
    for name in names:
        files[f"plan/design/directions/{name}/wireframe.html"] = "<!doctype html><p>sketch</p>"
        files[f"plan/design/directions/{name}/wireframe-375-light.png"] = "<PNG>"
        files[f"plan/design/directions/{name}/wireframe-1280-light.png"] = "<PNG>"
    return files


def round_two_files(**changes):
    """A complete locked design (test_design's) for the round after the pick, as stand-in files."""
    files = {"plan/design.json": json.dumps(test_design.DESIGN),
             "plan/design/brief.json": json.dumps(test_design.BRIEF),
             "plan/design/tokens.json": json.dumps(test_design.TOKENS),
             "plan/design/components.json": json.dumps(test_design.COMPONENTS),
             "plan/design/motion.json": json.dumps(test_design.MOTION),
             "plan/design/screens/ledger.html": test_design.SCREEN,
             "plan/design/references/links.md": "- https://linear.app\n",
             "plan/design/directions/Ledger/mock.html": "<!doctype html><p>mock</p>"}
    files.update(changes)
    return files


class ShapeTests(test_design.Base):
    """A build run with a frontend job: draft-design checks its files before it copies anything."""

    def brain(self):
        return Selection(worker="claude-code", settings={}).worker("designer")

    def drawn(self):
        """Round 1 is done: the plan holds the sketched directions (test_design's, chosen Ledger)."""
        for name in ("Ledger", "Timeline"):
            folder = self.root / "plan" / "design" / "directions" / name
            folder.mkdir(parents=True)
            (folder / "wireframe.html").write_text("<!doctype html><p>sketch</p>")
            (folder / "wireframe-375-light.png").write_bytes(PNG)

    def test_the_designer_is_told_the_shapes_review_checks(self):
        task = design.DRAFT_TASK
        for words in ("sites_loved", "sites_disliked", "must_avoid", "list of strings", "variants", "sizes",
                      "list of names", "motion.json", "duration", "easing", "letterSpacing", "px or rem",
                      "only folders"):
            self.assertIn(words, task)

    def test_a_draft_that_breaks_a_shape_is_told_the_error_and_fixes_it_in_the_same_round(self):
        self.drawn()
        brief = {**test_design.BRIEF, "sites_loved": [{"url": "https://linear.app"}, {"url": "https://stripe.com"}]}
        bin_dir = stand_in_writer(self, {
            "files": round_two_files(**{"plan/design/brief.json": json.dumps(brief)}),
            "fixes": [["sites_loved", {"plan/design/brief.json": json.dumps(test_design.BRIEF)}]]})
        result = design.draft_design(self.runner, self.brain(), None, True, timeout=60, task="Round 2: Ledger")
        made = calls(bin_dir)
        self.assertEqual(len(made), 2)
        self.assertIn("sites_loved", made[1]["prompt"])
        self.assertIn("plan/design/brief.json", result["changed"])
        self.assertEqual(json.loads((self.root / "plan/design/brief.json").read_text()), test_design.BRIEF)
        self.runner.review()  # the copied design passes review
        self.assertEqual(result["fixes"], 1)

    def test_in_a_sandbox_the_fix_resumes_the_designers_session(self):
        self.drawn()
        brief = {**test_design.BRIEF, "sites_loved": "linear.app"}
        bin_dir = stand_in_writer(self, {
            "files": round_two_files(**{"plan/design/brief.json": json.dumps(brief)}),
            "fixes": [["sites_loved", {"plan/design/brief.json": json.dumps(test_design.BRIEF)}]]})
        sandbox = test_limit_pause.HostSandbox(bin_dir)
        with mock.patch("builder.sandbox.secrets.keychain", return_value="token"):
            result = design.draft_design(self.runner, self.brain(), sandbox, False, timeout=60)
        first, second = calls(bin_dir)
        session = first["argv"][first["argv"].index("--session-id") + 1]
        self.assertEqual(second["argv"][second["argv"].index("--resume") + 1], session)
        self.assertIn("sites_loved", second["prompt"])
        self.assertIn("plan/design/brief.json", result["changed"])

    def test_a_draft_that_stays_broken_copies_nothing_and_keeps_its_work(self):
        self.drawn()
        brief = {**test_design.BRIEF, "sites_loved": "linear.app"}
        bin_dir = stand_in_writer(self, {"files": round_two_files(**{"plan/design/brief.json": json.dumps(brief)})})
        before = inventory(self.root / "plan")
        with self.assertRaisesRegex(BuilderError, "sites_loved") as caught:
            design.draft_design(self.runner, self.brain(), None, True, timeout=60)
        self.assertIn("kept", str(caught.exception))
        self.assertEqual(len(calls(bin_dir)), 1 + design.FIX_ROUNDS)
        self.assertEqual(inventory(self.root / "plan"), before)
        kept = self.runner.control / "rounds" / "designer" / "workspace" / "plan" / "design" / "brief.json"
        self.assertEqual(json.loads(kept.read_text()), brief)

    def test_a_page_that_is_not_utf8_is_told_and_a_round_that_keeps_it_is_kept_not_lost(self):
        # Round 1 of review: reviewed_text's decode error escaped the checks and the round was deleted.
        self.drawn()
        stand_in_writer(self, {"files": round_two_files(**{"plan/design/screens/ledger.html": "<PNG>"})})
        with self.assertRaisesRegex(BuilderError, "UTF-8") as caught:
            design.draft_design(self.runner, self.brain(), None, True, timeout=60)
        self.assertIn("kept", str(caught.exception))
        self.assertTrue((self.runner.control / "rounds" / "designer" / "workspace" / "plan" / "design" / "screens"
                         / "ledger.html").is_file())

    def test_the_checks_follow_the_runs_own_contract_not_the_designers_copy(self):
        # Round 1 of review: dropping the frontend job from its own copy must not skip the checks.
        self.drawn()
        brief = {**test_design.BRIEF, "sites_loved": "linear.app"}
        contract = json.loads((self.root / "plan" / "contract.json").read_text())
        contract["jobs"][0]["role"] = "backend"
        bin_dir = stand_in_writer(self, {
            "files": round_two_files(**{"plan/design/brief.json": json.dumps(brief),
                                        "plan/contract.json": json.dumps(contract)}),
            "fixes": [["sites_loved", {"plan/design/brief.json": json.dumps(test_design.BRIEF)}]]})
        result = design.draft_design(self.runner, self.brain(), None, True, timeout=60)
        self.assertEqual(len(calls(bin_dir)), 2)
        self.assertEqual(result["refused"], ["plan/contract.json"])

    def test_malformed_directions_are_told_and_the_round_is_kept_not_lost(self):
        # Round 2 of review: "directions": null raised TypeError in the sketch checks.
        stand_in_writer(self, {"files": {**sketch_files(), "plan/design.json": json.dumps(
            {**SKETCH_DESIGN, "directions": None})}})
        with self.assertRaisesRegex(BuilderError, "directions") as caught:
            design.draft_design(self.runner, self.brain(), None, True, timeout=60)
        self.assertIn("kept", str(caught.exception))
        self.assertTrue((self.runner.control / "rounds" / "designer" / "round.json").is_file())

    def test_revised_sketches_before_the_pick_are_checked_as_sketches(self):
        # Round 1 of review: a second round of sketches (no pick yet) must be able to pass.
        self.drawn()
        files = sketch_files(names=("Ledger", "Timeline", "Board"))
        stand_in_writer(self, {"files": files})
        result = design.draft_design(self.runner, self.brain(), None, True, timeout=60,
                                     task="Redraw: none fits yet")
        self.assertIn("plan/design/directions/Board/wireframe.html", result["changed"])
        self.assertEqual(result["fixes"], 0)

    def test_a_fix_call_that_fails_keeps_the_round(self):
        # Round 5 of review: a failed fix call deleted the round's earlier work.
        self.drawn()
        brief = {**test_design.BRIEF, "sites_loved": "linear.app"}
        stand_in_writer(self, {"files": round_two_files(**{"plan/design/brief.json": json.dumps(brief)}),
                               "fail_later": True})
        with self.assertRaisesRegex(BuilderError, "the call fixing Vesper's checks failed .exit 1") as caught:
            design.draft_design(self.runner, self.brain(), None, True, timeout=60)
        self.assertIn("sites_loved", str(caught.exception))  # the problems the fix was for are kept
        folder = self.runner.control / "rounds" / "designer"
        self.assertEqual(json.loads((folder / "workspace/plan/design/brief.json").read_text()), brief)
        self.assertIn("sites_loved", json.loads((folder / "round.json").read_text())["problems"])
        # The resumed round's first call is a fix call too: failing again keeps the round.
        with self.assertRaisesRegex(BuilderError, "the call fixing Vesper's checks failed"):
            design.draft_design(self.runner, self.brain(), None, True, timeout=60)
        self.assertTrue((folder / "workspace/plan/design/brief.json").is_file())

    def test_only_folders_under_directions_count_as_directions(self):
        test_design.write_design(self.root)
        (self.root / "plan/design/directions/sketch-spec.json").write_text("{}")
        self.runner.review()

    def test_a_mock_is_needed_only_for_the_chosen_direction(self):
        test_design.write_design(self.root)
        (self.root / "plan/design/directions/Timeline/mock.html").unlink()
        self.runner.review()
        (self.root / "plan/design/directions/Ledger/mock.html").unlink()
        with self.assertRaisesRegex(BuilderError, "Ledger/mock.html"):
            self.runner.review()


# --- 4. QA is told the depth and the owner's note -------------------------------------------------

class QaNoteTests(test_design.Base):
    def test_draft_checks_passes_the_depth_and_the_note(self):
        from builder.qa import draft_checks
        bin_dir = stand_in_writer(self, {"files": {"checks/notes.md": "QA\n"}})
        draft_checks(self.runner, Selection(worker="claude-code", settings={}).worker("qa"), None, True,
                     timeout=60, task="The planner's note: probe busy writes on every action")
        prompt = calls(bin_dir)[0]["prompt"]
        self.assertIn("This plan's depth is full", prompt)
        self.assertIn("The planner's note: probe busy writes on every action", prompt)

    def test_the_depth_is_derived_as_review_does(self):
        from builder.planning import draft_depth
        plan = self.root / "plan"
        self.assertEqual(draft_depth(plan), "full")  # every build is full
        for path in (self.root / ".vesper.json", plan / "intake.json"):
            value = json.loads(path.read_text())
            value.get("intake", value)["mode"] = "bug"
            path.write_text(json.dumps(value))
        test_planning.narrow(self.root)
        self.assertEqual(draft_depth(plan), "skip")
        data = json.loads((plan / "planning.json").read_text())
        data["impact"]["cross_layer"] = True
        (plan / "planning.json").write_text(json.dumps(data))
        self.assertEqual(draft_depth(plan), "focused")
        (plan / "planning.json").write_text("not json")
        self.assertIsNone(draft_depth(plan))

    def test_draft_checks_takes_task_on_the_command_line(self):
        helped = subprocess.run([sys.executable, "-B", str(ROOT / "vesper.py"), "draft-checks", "--help"],
                                capture_output=True, text=True, check=False)
        self.assertIn("--task", helped.stdout)


# --- 5. round 1 is sketches only -----------------------------------------------------------------

class SketchRoundTests(test_design.Base):
    def brain(self):
        return Selection(worker="claude-code", settings={}).worker("designer")

    def test_round_one_sketches_pass_and_reach_the_run(self):
        bin_dir = stand_in_writer(self, {"files": sketch_files()})
        result = design.draft_design(self.runner, self.brain(), None, True, timeout=60, task="Round 1")
        self.assertEqual(len(calls(bin_dir)), 1)
        self.assertIn("plan/design/directions/Board/wireframe.html", result["changed"])
        prompt = calls(bin_dir)[0]["prompt"]
        for words in ("Round 1 is sketches only", "375 and 1280", "--themes light", "interaction",
                      "behaviour contract"):
            self.assertIn(words, prompt)

    def test_round_one_with_hi_fi_mocks_is_refused(self):
        files = sketch_files()
        for name in ("Ledger", "Timeline", "Board"):
            files[f"plan/design/directions/{name}/mock.html"] = "<!doctype html><p>hi-fi</p>"
        stand_in_writer(self, {"files": files})
        before = inventory(self.root / "plan")
        with self.assertRaisesRegex(BuilderError, "mock.html"):
            design.draft_design(self.runner, self.brain(), None, True, timeout=60)
        self.assertEqual(inventory(self.root / "plan"), before)

    def test_round_one_with_dark_renders_is_refused(self):
        files = sketch_files()
        files["plan/design/directions/Ledger/wireframe-375-dark.png"] = "<PNG>"
        stand_in_writer(self, {"files": files})
        with self.assertRaisesRegex(BuilderError, "dark"):
            design.draft_design(self.runner, self.brain(), None, True, timeout=60)

    def test_round_one_needs_light_renders_at_375_and_1280(self):
        files = sketch_files()
        del files["plan/design/directions/Board/wireframe-1280-light.png"]
        stand_in_writer(self, {"files": files})
        with self.assertRaisesRegex(BuilderError, "1280"):
            design.draft_design(self.runner, self.brain(), None, True, timeout=60)

    def test_three_look_alike_sketches_are_refused(self):
        spec = copy.deepcopy(SKETCH_DESIGN)
        for item in spec["directions"]:
            item["interaction"] = "Lists in a sidebar, tasks beside them"
        stand_in_writer(self, {"files": sketch_files(spec)})
        with self.assertRaisesRegex(BuilderError, "interaction"):
            design.draft_design(self.runner, self.brain(), None, True, timeout=60)

    def test_round_one_directions_must_name_their_interaction_model(self):
        spec = copy.deepcopy(SKETCH_DESIGN)
        del spec["directions"][2]["interaction"]
        stand_in_writer(self, {"files": sketch_files(spec)})
        with self.assertRaisesRegex(BuilderError, "interaction"):
            design.draft_design(self.runner, self.brain(), None, True, timeout=60)

    def test_validate_design_refuses_directions_that_name_the_same_interaction_model(self):
        spec = copy.deepcopy(test_design.DESIGN)
        for item in spec["directions"]:
            item["interaction"] = "Tabs on top"
        with self.assertRaisesRegex(BuilderError, "interaction"):
            validate_design(spec)
        spec["directions"][1]["interaction"] = "A single feed"
        validate_design(spec)
        validate_design(copy.deepcopy(test_design.DESIGN))  # a plan with none keeps passing


if __name__ == "__main__":
    unittest.main()
