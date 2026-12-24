"""Shared agent foundation (P3-T1, P3-T1b): the critical-thinking skill in every role, a worker
hand-off of labelled claims, and only those claims shown to the reviewer.

P3-T1b (owner, 23 Nov 2026): workers write no reasoning note. At P3-G Claude's
reasoning_extraction safeguard refused a brief that asked for one (appendix B, finding 65). The
design rationale lives in the plan (`options`, the architecture handoff). A note-shaped section
a worker writes anyway still never reaches the reviewer (00-context, "One AI is enough")."""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
import test_planning

from builder.brains import Selection
from builder.planning import review_plan
from builder.providers import (
    CLAIM_LABEL,
    CLAIM_LENGTH,
    CLAIMS_LIMIT,
    CUT_MARK,
    REASONING_FIELDS,
    handoff_claims,
    labelled_claims,
    worker_prompt,
)
from builder.review_gate import prompt as review_prompt
from builder.team import PROFILES, SHARED_SKILLS, catalog, freeze_team, profile, render

# A note-shaped section, as P3-T1's workers wrote it. Workers are no longer asked for one; if a
# worker writes one anyway, none of it may reach the reviewer.
NOTE = """## Reasoning note
Understanding: Restore the stale-write version check.
Assumptions: Only the check regressed [verified: the gate fails on the seed].
Options considered: a version column (no waiting) or a row lock (blocks the second device).
Choice and why: The version column, because it detects stale writes without waiting.
Pre-mortem: A guard comparing counts instead of versions; the gate writes with an old version.
How I'd know I'm wrong: A write with an old version is accepted.
"""
SUMMARY = "Restored the check [verified: ran the gate]."
# What a model must not be asked for (finding 65): a note by either name, or its fields.
NOTE_WORDS = ("reasoning note", "decision record", *(field.lower() + ":" for field in REASONING_FIELDS))

# A stand-in `claude` CLI. As a worker it edits server.py and prints its summary; a `note` file
# next to it adds a note-shaped section first, a `no-claims` file drops the labels. As a reviewer
# it approves.
STAND_IN = """
import json, sys
from pathlib import Path
HERE = Path(sys.argv[0]).parent
prompt = sys.stdin.read()
if not Path('review.json').is_file():
    (HERE / 'brief.md').write_text(prompt)
    Path('server.py').write_text('VERSION_CHECK = True\\n')
    said = 'Restored the check.' if (HERE / 'no-claims').exists() else %r
    if (HERE / 'said.md').exists():
        said = (HERE / 'said.md').read_text()
    if (HERE / 'note').exists():
        said = %r + '\\n## Summary\\n' + said
    print(json.dumps({'type': 'result', 'result': said}))
    raise SystemExit(0)
packet = json.loads(Path('review.json').read_text())
(HERE / 'review.json').write_text(json.dumps(packet))
(HERE / 'review.md').write_text(prompt)
report = {key: packet[key] for key in ('attempt_id', 'base_digest', 'candidate_digest')}
report.update(verdict='approve', summary='Checked.', findings=[],
              evidence={key: 'Read the diff of server.py; it makes no promise.' for key in ('requirements', 'correctness', 'scope', 'tests',
                                                          'maintainability', 'security')})
print(json.dumps({'type': 'result', 'result': json.dumps(report)}))
""" % (SUMMARY, NOTE)


# The two real final messages from the P3-G rerun (appendix B, finding 67): J_API grouped claims
# under a bold heading with the label alone on its own line; J_UI put each label inside its line.
HANDOFFS = ROOT / "docs" / "plan" / "fixtures" / "pocket-todo" / "handoffs"
BARE = {"[verified]", "[inferred]", "[assumed]"}
# A grouped claim, as J_API wrote it, after a lone label with nothing above it to attach to.
GROUPED = """[verified]
**What I saw**
- **Browser safety:**
  - A Host of `evil.example` returns 403.
  - No CORS header is sent.
  [verified]
"""
GROUPED_CLAIM = ("- **Browser safety:** - A Host of `evil.example` returns 403. - No CORS header is sent. "
                 "[verified]")
# P3-T1d, finding 70: the label on the group's opening line, the substance nested under it, as
# J_API wrote it in run G3.
HEADING = """**Verified**
- [verified] Browser safety:
  - A Host of `evil.example` gives 403.
  - No CORS header is sent.
- [assumed] IPv6 binding works.
"""
HEADING_CLAIMS = ["- [verified] Browser safety: - A Host of `evil.example` gives 403. - No CORS header is sent.",
                  "- [assumed] IPv6 binding works."]


def names_no_note(test, text):
    lowered = text.lower()
    for word in NOTE_WORDS:
        test.assertNotIn(word, lowered)


class HandoffClaimsTests(unittest.TestCase):
    def test_the_reviewer_gets_the_hand_offs_labelled_claims_never_a_note(self):
        text = (NOTE + "\n## Summary\nRestored the check [verified: ran the gate].\nA plain line.\n"
                "- Old clients still work [Inferred from the unchanged route]\n- Fast enough [assumed]\n")
        self.assertEqual(handoff_claims(text), ["Restored the check [verified: ran the gate].",
                                                "- Old clients still work [Inferred from the unchanged route]",
                                                "- Fast enough [assumed]"])
        self.assertEqual(handoff_claims(NOTE), [])  # the note's own labels stay private
        self.assertEqual(handoff_claims("Done. Should work."), [])
        many = handoff_claims("\n".join(f"claim {n} [verified]" + "x" * 900 for n in range(200)))
        self.assertEqual(len(many), CLAIMS_LIMIT)
        self.assertTrue(all(len(line) <= 500 for line in many))

    def test_a_summary_without_a_heading_ends_the_note_at_its_last_field(self):
        # Review round 2 on PR #56: plain summary lines after the note.
        text = NOTE + "\nSummary: Restored the check [verified: ran checks/stale.py, exit 0].\n" \
                      "- Old clients still work [inferred from unchanged route]\n"
        self.assertEqual(handoff_claims(text), ["Summary: Restored the check [verified: ran checks/stale.py, exit 0].",
                                                "- Old clients still work [inferred from unchanged route]"])

    def test_a_note_in_another_form_never_reaches_the_reviewer(self):
        # Review round 2 on PR #56: a bold, #-level or "Reasoning note:" marker, or bare field lines.
        body = NOTE.split("\n", 1)[1]
        for marker in ("**Reasoning note**", "# Reasoning note", "Reasoning note:", "#### Reasoning Note", ""):
            with self.subTest(marker=marker):
                text = marker + "\n" + body + "\nDone [verified: ran tests].\n"
                self.assertEqual(handoff_claims(text), ["Done [verified: ran tests]."])
        stray = "Assumptions: the gate covers it [verified: read checks/a.py]\n  - and more [assumed]\n"
        self.assertEqual(handoff_claims(stray), [])  # an unfinished note runs to the end: nothing leaks

    def test_grouped_claims_reach_the_reviewer_whole(self):
        # P3-T1c, finding 67: J_API's real hand-off sent 5 of its 16 claims as a bare label.
        claims, left_out = labelled_claims((HANDOFFS / "j-api-grouped-claims.md").read_text())
        self.assertEqual(len(claims), 16)
        self.assertEqual(left_out, 0)
        self.assertFalse([claim for claim in claims if claim.strip() in BARE])
        safety = [claim for claim in claims if "Browser safety" in claim]
        self.assertEqual(len(safety), 1)
        self.assertIn("return 403", safety[0])
        self.assertTrue(safety[0].endswith("[verified]"))
        self.assertTrue(all(len(claim) <= CLAIM_LENGTH for claim in claims))
        inbox = next(claim for claim in claims if "Inbox and lists" in claim)
        self.assertIn("Deleting Inbox returns 400", inbox)
        self.assertNotIn("READY", inbox)  # the labelled claim above the group is not pulled in

    def test_inline_labels_give_the_same_claims_as_before(self):
        # P3-T1c Acceptance: J_UI's real hand-off, each label inside its line, is unchanged.
        text = (HANDOFFS / "j-ui-inline-claims.md").read_text()
        before = [line.strip()[:CLAIM_LENGTH] for line in text.splitlines() if CLAIM_LABEL.search(line)]
        self.assertEqual(len(before), 8)
        self.assertEqual(handoff_claims(text), before)

    def test_a_lone_label_with_nothing_above_it_is_left_out(self):
        self.assertEqual(labelled_claims(GROUPED), ([GROUPED_CLAIM], 1))
        self.assertEqual(labelled_claims("Done.\n[verified]\n"), ([], 1))  # a paragraph is not a list item
        self.assertEqual(labelled_claims("- Ran it [verified]\n[verified]\n"), (["- Ran it [verified]"], 1))
        nested = "- **Todos:**\n  - Add works.\n- [assumed]\n"
        self.assertEqual(handoff_claims(nested), ["- **Todos:** - Add works. - [assumed]"])

    def test_a_lone_label_takes_only_lines_nested_under_its_item(self):
        # Review round 1 on PR #69: text outside the item's nesting is never pulled into its claim.
        sections = "**Not checked**\n- I did not test IPv6.\n\n**What I saw**\n  [verified]\n"
        self.assertEqual(labelled_claims(sections), ([], 1))  # a bold section heading ends the group
        paragraph = "- Item A, never checked.\nI also refactored the cache layer without testing it.\n" \
                    "  - nested b\n  [verified]\n"
        self.assertEqual(handoff_claims(paragraph), ["- nested b [verified]"])  # the item directly above
        after = "- Cache-Control no-store is extra.\n- Uses HTTP/1.0.\n\nEverything above was checked by hand.\n" \
                "[verified]\n"
        self.assertEqual(labelled_claims(after), ([], 1))  # a paragraph is not a list item
        loose = "- **Todos:**\n\n  - Add works.\n\n  [verified]\n"
        self.assertEqual(handoff_claims(loose), ["- **Todos:** - Add works. [verified]"])  # blank lines are fine

    def test_a_lone_label_never_pulls_in_a_note(self):
        # Do not: no line of a note-shaped section reaches the claims (00-context, "One AI is enough").
        text = NOTE + "\n[verified]\n"
        self.assertEqual(labelled_claims(text), ([], 1))
        bulleted = "- Options considered: a lock or a column\n- How I'd know I'm wrong: an old write lands\n\n  [verified]\n"
        self.assertEqual(handoff_claims(bulleted), [])
        heading = "- Stale writes are refused\n## Summary\n[verified]\n"
        self.assertEqual(labelled_claims(heading), ([], 1))  # a heading ends the group

    def test_a_joined_claim_is_cut_to_the_claim_length(self):
        text = "- **Big:**\n" + "".join(f"  - item {n} {'x' * 60}\n" for n in range(20)) + "  [verified]\n"
        (claim,) = handoff_claims(text)
        self.assertEqual(len(claim), CLAIM_LENGTH)
        self.assertTrue(claim.startswith("- **Big:** - item 0"))
        # Finding 73 and PR #69's note: a cut claim says it was cut and keeps its label.
        self.assertTrue(claim.endswith(CUT_MARK + " [verified]"), claim[-40:])
        short = handoff_claims("- Ran it [verified]\n")
        self.assertNotIn(CUT_MARK, short[0])
        # Review round 1 on PR #89: a label longer than the room left keeps only its kind, and the
        # cap still holds.
        long_label = ("- Big:\n" + "".join(f"  - item {n} {'x' * 60}\n" for n in range(20))
                      + "[verified " + "y" * 600 + "]\n")
        (claim,) = handoff_claims(long_label)
        self.assertEqual(len(claim), CLAIM_LENGTH)
        self.assertTrue(claim.endswith(CUT_MARK + " [verified]"), claim[-40:])

    def test_heading_line_claims_reach_the_reviewer_whole(self):
        # P3-T1d, finding 70: run G3's J_API sent 4 of its 11 claims as the heading alone.
        claims, left_out = labelled_claims((HANDOFFS / "j-api-heading-claims.md").read_text())
        self.assertEqual((len(claims), left_out), (11, 0))
        self.assertTrue(all(len(claim) <= CLAIM_LENGTH for claim in claims))

        def claim(start):
            (found,) = [claim for claim in claims if claim.startswith(start)]
            return found
        self.assertIn("Inbox is created on first start", claim("- [verified] Lists:"))
        self.assertIn("A stale `rev` gives 409", claim("- [verified] The revision guard works:"))
        self.assertIn("Ids are not reused", claim("- [verified] Todos:"))
        self.assertIn("give 403", claim("- [verified] Browser safety:"))
        self.assertNotIn("20 parallel adds", claim("- [verified] Browser safety:"))  # its labelled sibling
        assumed = [claim for claim in claims if claim.startswith("- [assumed]")]
        self.assertEqual(len(assumed), 3)
        self.assertEqual(assumed, [line.strip() for line in (HANDOFFS / "j-api-heading-claims.md").read_text()
                                   .splitlines() if line.startswith("- [assumed]")])
        verified = " ".join(claim for claim in claims if "[verified]" in claim)
        for outside in ("Not checked", "heavier contention", "Choices the contract", "validate the body",
                        "case-sensitive", "Connection: close", "Changed path"):
            with self.subTest(outside=outside):
                self.assertNotIn(outside, verified)
        everything = " ".join(claims)
        for choice in ("validate the body", "case-sensitive", "Connection: close"):
            self.assertNotIn(choice, everything)  # unlabelled "Choices" bullets reach no claim

    def test_a_labelled_line_ending_in_a_colon_takes_the_list_below_it(self):
        # P3-T1d Change 1: a labelled line that is not a list item, ends in ":" and is followed by
        # an unindented list takes that list, with its nested lines, and stops where the list ends.
        text = ("[verified] Lists:\n- Inbox is created.\n  - with rev 1.\n- WORK gives 409.\n"
                "Then I refactored the cache without testing it.\n- Uses HTTP/1.0.\n")
        self.assertEqual(handoff_claims(text),
                         ["[verified] Lists: - Inbox is created. - with rev 1. - WORK gives 409."])
        bold = "**Lists** [verified]:\n- Inbox is created.\n"
        self.assertEqual(handoff_claims(bold), ["**Lists** [verified]: - Inbox is created."])
        strong = "[verified] **Lists:**\n- Inbox is created.\n"
        self.assertEqual(handoff_claims(strong), ["[verified] **Lists:** - Inbox is created."])
        no_colon = "Ran the server [verified].\n- Inbox is created.\n"
        self.assertEqual(handoff_claims(no_colon), ["Ran the server [verified]."])  # no ":" takes nothing
        gap = "[verified] Lists:\n\n- Inbox is created.\n"
        self.assertEqual(handoff_claims(gap), ["[verified] Lists:"])  # only a list on the next line
        heading = "[verified] Lists:\n## Next\n- Inbox is created.\n"
        self.assertEqual(handoff_claims(heading), ["[verified] Lists:"])
        # PR #73's note (owner, 5 Dec 2026): only a list at the line's depth or deeper joins it.
        shallower = "- Lists\n  [verified] all lists work:\n- unrelated A\n"
        self.assertEqual(handoff_claims(shallower), ["[verified] all lists work:"])
        level = "- Lists\n  [verified] all lists work:\n  - Inbox\n    - with rev 1\n- unrelated A\n"
        self.assertEqual(handoff_claims(level), ["[verified] all lists work: - Inbox - with rev 1"])

    def test_a_labelled_item_takes_only_its_nested_lines(self):
        self.assertEqual(handoff_claims(HEADING), HEADING_CLAIMS)
        loose = "- [verified] Todos:\n\n  - Add works.\n\n- Uses HTTP/1.0.\n"
        self.assertEqual(handoff_claims(loose), ["- [verified] Todos: - Add works."])  # blank lines are fine
        section = "- [verified] Todos:\n  - Add works.\n**Choices**\n  - Ids are strings.\n"
        self.assertEqual(handoff_claims(section), ["- [verified] Todos: - Add works."])  # a shallower line ends it
        heading = "- [verified] Todos:\n  - Add works.\n  ### Choices\n  - Ids are strings.\n"
        self.assertEqual(handoff_claims(heading), ["- [verified] Todos: - Add works."])  # a heading ends it
        numbered = "1. [verified] Todos:\n   - Add works.\n2. Ids are strings.\n"
        self.assertEqual(handoff_claims(numbered), ["1. [verified] Todos: - Add works."])

    def test_a_nested_line_with_its_own_label_stays_a_separate_claim(self):
        text = ("- [verified] Todos:\n  - Add works.\n  - [assumed] Ids are never reused.\n"
                "    - a deleted id stays gone.\n  - Done works.\n")
        self.assertEqual(handoff_claims(text), ["- [verified] Todos: - Add works.",
                                                "- [assumed] Ids are never reused. - a deleted id stays gone."])
        lone = "- [verified] Todos:\n  - Add works.\n- **Lists:**\n  - Inbox exists.\n  [verified]\n"
        self.assertEqual(handoff_claims(lone), ["- [verified] Todos: - Add works.",
                                                "- **Lists:** - Inbox exists. [verified]"])  # P3-T1c unchanged
        # Review round 1 on PR #73: an item a lone label labels is that label's claim, never also
        # joined into the labelled line above it.
        self.assertEqual(handoff_claims("- [verified] Todos:\n  - Add works.\n    [assumed]\n  - Done works.\n"),
                         ["- [verified] Todos:", "- Add works. [assumed]"])
        self.assertEqual(handoff_claims("- [verified] Todos:\n  - Add works.\n  - Done works.\n  [assumed]\n"),
                         ["- [verified] Todos: - Add works.", "- Done works. [assumed]"])
        self.assertEqual(handoff_claims("[verified] Lists:\n- Inbox.\n  [assumed]\n"),
                         ["[verified] Lists:", "- Inbox. [assumed]"])

    def test_a_labelled_line_never_takes_in_a_note(self):
        # Do not: no line of a note-shaped section reaches the claims, nested or not.
        nested = ("- [verified] Stale writes are refused:\n  - A stale rev gives 409.\n"
                  "  - Options considered: a lock or a column\n  - How I'd know I'm wrong: an old write lands\n")
        self.assertEqual(handoff_claims(nested), ["- [verified] Stale writes are refused: - A stale rev gives 409."])
        below = "[verified] Stale writes are refused:\n" + NOTE.split("\n", 1)[1]
        self.assertEqual(handoff_claims(below), ["[verified] Stale writes are refused:"])
        marked = "- [verified] Stale writes:\n  - 409 on a stale rev.\n  **Reasoning note**\n  Understanding: x\n"
        self.assertEqual(handoff_claims(marked), ["- [verified] Stale writes: - 409 on a stale rev."])

    def test_a_heading_line_claim_is_cut_to_the_claim_length(self):
        text = "- [verified] Big:\n" + "".join(f"  - item {n} {'x' * 60}\n" for n in range(20))
        (claim,) = handoff_claims(text)
        self.assertEqual(len(claim), CLAIM_LENGTH)
        self.assertTrue(claim.startswith("- [verified] Big: - item 0"))
        self.assertTrue(claim.endswith(CUT_MARK), claim[-40:])  # its label is already at the start
        many = "".join(f"- [verified] claim {n}:\n  - detail {n}\n" for n in range(200))
        self.assertEqual(len(handoff_claims(many)), CLAIMS_LIMIT)

    def test_the_brief_asks_for_one_claim_per_bullet(self):
        contract = {"title": "T", "delivery": "patch", "checks": [], "jobs": [],
                    "requirements": [{"id": "R", "description": "d", "checks": ["G"]}]}
        job = {"id": "J", "role": "backend", "goal": "Fix", "paths": ["a.py"], "checks": ["G"]}
        with mock.patch("builder.providers.reviewed_text", return_value=""):
            brief = worker_prompt(contract, job, None, {}, None)
        self.assertIn("one claim per bullet", brief)
        self.assertIn("on the same line", brief)

    def test_a_claude_code_log_with_stderr_lines_still_yields_the_claims(self):
        # The worker log holds stderr too (builder/process.py); review blocker on PR #56.
        from builder.brains import ADAPTERS
        result = json.dumps({"type": "result", "result": "## Summary\n" + SUMMARY})
        for log in (result, "(node:12) Warning: something\n" + result + "\n",
                    result + "\nnpm notice: update available\n"):
            with self.subTest(log=log[:20]):
                self.assertEqual(handoff_claims(ADAPTERS["claude-code"].summary(log)), [SUMMARY])
        self.assertEqual(ADAPTERS["claude-code"].summary("Error: not logged in"), "Error: not logged in")


class SharedSkillTests(unittest.TestCase):
    def test_critical_thinking_is_in_every_role_and_every_frozen_role(self):
        self.assertEqual(SHARED_SKILLS, ("critical-thinking",))
        for role in PROFILES:
            with self.subTest(role=role):
                skills = profile(role)["skills"]
                self.assertEqual(next(iter(skills)), "critical-thinking")
                self.assertIn("[verified]", skills["critical-thinking"])
                self.assertIn("## Self-critique", skills["critical-thinking"])
                self.assertIn("critical-thinking", catalog()[role]["core_skills"])
                self.assertIn("## Skill: critical-thinking", render(profile(role)))
        writers = [role for role, (access, *_) in PROFILES.items() if access == "write"]
        contract = {"team": 1, "jobs": [{"id": role, "role": role} for role in writers]}
        frozen = freeze_team(contract)
        for key, data in [*frozen["jobs"].items(), ("reviewer", frozen["reviewer"]),
                          ("security_reviewer", frozen["security_reviewer"])]:
            with self.subTest(frozen=key):
                self.assertIn("critical-thinking", data["skills"])

    def test_the_skill_asks_for_no_note(self):
        # P3-T1b: the skill every role loads names no note, by either name, and none of its fields.
        names_no_note(self, profile("backend")["skills"]["critical-thinking"])

    def test_the_shared_skill_cannot_be_selected_twice(self):
        with self.assertRaisesRegex(Exception, "unavailable"):
            profile("frontend", ["critical-thinking"])

    def test_the_brief_asks_for_labelled_claims_and_no_note(self):
        contract = {"title": "T", "delivery": "patch", "checks": [], "jobs": [],
                    "requirements": [{"id": "R", "description": "d", "checks": ["G"]}]}
        job = {"id": "J", "role": "backend", "goal": "Fix", "paths": ["a.py"], "checks": ["G"]}
        with mock.patch("builder.providers.reviewed_text", return_value=""):
            brief = worker_prompt(contract, job, None, {}, None)
            with_skill = worker_prompt(contract, job, None, {}, None, specialist=profile("backend"))
        self.assertIn("[verified], [inferred] or [assumed]", brief)
        names_no_note(self, brief)
        names_no_note(self, with_skill)  # the worker brief as launched, with its role's skills

    def test_the_reviewer_checks_verified_claims(self):
        packet = {"attempt_id": "a", "base_digest": "b", "candidate_digest": "c", "checks": [],
                  "claims": ["Restored the check [verified: ran the gate]."]}
        text = review_prompt(profile("reviewer"), packet)
        self.assertIn("[verified]", text)
        self.assertIn("advisory finding with category other", text)
        self.assertIn("review.json lists claims", text)
        self.assertNotIn("Restored the check", text)  # the claims are data in review.json
        none = review_prompt(profile("reviewer"), {**packet, "claims": []})
        self.assertIn("labelled no claims", none)
        manual = review_prompt(profile("reviewer"), {key: packet[key] for key in packet if key != "claims"})
        self.assertNotIn("review.json lists claims", manual)  # a manual attempt has no hand-off to read
        self.assertNotIn("labelled no claims", manual)


class HandoffRunTests(unittest.TestCase):
    """Launched workers at each depth, on a stand-in Claude Code CLI."""
    setUp = test_planning.PlanningTests.setUp
    full = test_planning.PlanningTests.full
    focused = test_planning.PlanningTests.focused
    write = test_planning.PlanningTests.write
    report = test_planning.PlanningTests.report

    def stand_in(self, note=False, claims=True):
        bin_dir = Path(self.temp.name) / "bin"
        bin_dir.mkdir(exist_ok=True)
        exe = bin_dir / "claude"
        exe.write_text(f"#!{sys.executable}\n" + STAND_IN)
        exe.chmod(0o700)
        if note:
            (bin_dir / "note").write_text("")
        if not claims:
            (bin_dir / "no-claims").write_text("")
        patcher = mock.patch.dict(os.environ, {"PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]})
        patcher.start()
        self.addCleanup(patcher.stop)
        return bin_dir

    def approve_full(self):
        self.full()
        review_plan(self.runner, report=self.report(), external_attested=True)
        self.runner.prove_checks()  # P3-T3: focused and full depth prove the checks
        self.runner.approve(self.runner.review()["digest"])

    def approve_skip(self):
        test_planning.narrow(self.root)
        self.runner.approve(self.runner.review()["digest"])

    def run_once(self):
        return self.runner.run(Selection(worker="claude-code", settings={}), trust_host=True, reserve=0)

    def test_full_depth_accepts_labelled_claims_without_a_note(self):
        bin_dir = self.stand_in()
        self.approve_full()
        self.assertEqual(self.run_once()["status"], "complete")
        attempts = self.runner.state()["attempts"]
        self.assertEqual(len(attempts), 1)  # no process rejection first
        attempt = attempts[0]
        self.assertEqual(attempt["outcome"], "accepted")
        self.assertNotIn("reasoning_note", attempt)
        self.assertNotIn("warnings", attempt)
        self.assertFalse((self.runner.attempt_dir(attempt) / "reasoning.md").exists())
        self.assertEqual(json.loads((bin_dir / "review.json").read_text())["claims"], [SUMMARY])
        self.assertIn("[verified]", (bin_dir / "review.md").read_text())
        names_no_note(self, (bin_dir / "brief.md").read_text())

    def test_a_note_shaped_section_stays_out_of_the_review(self):
        bin_dir = self.stand_in(note=True)
        self.approve_full()
        self.assertEqual(self.run_once()["status"], "complete")
        attempt = self.runner.state()["attempts"][-1]
        self.assertEqual(attempt["outcome"], "accepted")
        self.assertNotIn("reasoning_note", attempt)
        self.assertEqual(json.loads((bin_dir / "review.json").read_text())["claims"], [SUMMARY])
        for name in ("review.json", "review.md"):
            seen = (bin_dir / name).read_text()
            self.assertNotIn("blocks the second device", seen)
            self.assertNotIn("the gate fails on the seed", seen)

    def test_grouped_claims_reach_review_json_whole(self):
        # P3-T1c Acceptance: a launched stand-in worker's grouped claims reach review.json whole;
        # its lone label with nothing above it is left out with a warning.
        bin_dir = self.stand_in()
        (bin_dir / "said.md").write_text(GROUPED)
        self.approve_full()
        self.assertEqual(self.run_once()["status"], "complete")
        attempt = self.runner.state()["attempts"][-1]
        self.assertEqual(attempt["outcome"], "accepted")
        self.assertEqual(json.loads((bin_dir / "review.json").read_text())["claims"], [GROUPED_CLAIM])
        self.assertEqual(len(attempt["warnings"]), 1)
        self.assertIn("1 label", attempt["warnings"][0])
        self.assertIn("left out", attempt["warnings"][0])

    def test_a_cut_claim_gives_the_attempt_a_warning(self):
        # Finding 73: nothing told the reviewer or the owner that a claim was shortened.
        bin_dir = self.stand_in()
        (bin_dir / "said.md").write_text("- [verified] Big:\n" + "".join(f"  - item {n} {'x' * 60}\n" for n in range(20)))
        self.approve_full()
        self.assertEqual(self.run_once()["status"], "complete")
        attempt = self.runner.state()["attempts"][-1]
        self.assertEqual(len(attempt["warnings"]), 1)
        self.assertIn("1 claim", attempt["warnings"][0])
        self.assertIn(f"cut to {CLAIM_LENGTH} characters", attempt["warnings"][0])

    def test_heading_line_claims_reach_review_json_whole(self):
        # P3-T1d Acceptance: a launched stand-in worker's heading-line claims reach review.json whole.
        bin_dir = self.stand_in()
        (bin_dir / "said.md").write_text(HEADING)
        self.approve_full()
        self.assertEqual(self.run_once()["status"], "complete")
        attempt = self.runner.state()["attempts"][-1]
        self.assertEqual(attempt["outcome"], "accepted")
        self.assertEqual(json.loads((bin_dir / "review.json").read_text())["claims"], HEADING_CLAIMS)
        self.assertNotIn("warnings", attempt)

    def test_a_hand_off_without_labelled_claims_warns_at_full_depth(self):
        bin_dir = self.stand_in(claims=False)
        self.approve_full()
        self.assertEqual(self.run_once()["status"], "complete")
        attempt = self.runner.state()["attempts"][-1]
        self.assertEqual(attempt["outcome"], "accepted")
        self.assertEqual(len(attempt["warnings"]), 1)
        self.assertIn("labelled no claims", attempt["warnings"][0])
        self.assertEqual(json.loads((bin_dir / "review.json").read_text())["claims"], [])
        self.assertIn("labelled no claims", (bin_dir / "review.md").read_text())

    def test_a_hand_off_without_labelled_claims_warns_at_focused_depth(self):
        self.stand_in(claims=False)
        self.focused()
        review_plan(self.runner, report=self.report(), external_attested=True)
        self.runner.prove_checks()
        self.runner.approve(self.runner.review()["digest"])
        self.assertEqual(self.runner.review()["files"]["planning"]["depth"], "focused")
        self.assertEqual(self.run_once()["status"], "complete")
        self.assertIn("labelled no claims", self.runner.state()["attempts"][-1]["warnings"][0])

    def test_state_from_a_run_with_a_note_still_loads(self):
        # P3-T1b, Change 5: an attempt saved with reasoning_note and reasoning.md is read, not migrated.
        self.stand_in()
        self.approve_full()
        self.run_once()
        state_file = self.root / ".builder" / "state.json"
        state = json.loads(state_file.read_text())
        attempt = state["attempts"][-1]
        note = self.runner.attempt_dir(attempt) / "reasoning.md"
        note.write_text(NOTE)
        attempt["reasoning_note"] = str(note.relative_to(self.root))
        state_file.write_text(json.dumps(state))
        self.assertEqual(self.runner.status()["status"], "complete")
        self.assertEqual(self.runner.state()["attempts"][-1]["reasoning_note"], attempt["reasoning_note"])
        self.assertEqual(note.read_text(), NOTE)


if __name__ == "__main__":
    unittest.main()
