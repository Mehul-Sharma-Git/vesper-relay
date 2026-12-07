"""Planner role, owner decisions and estimates (P4-T6).

The user decides; Vesper facilitates (00-context.md, owner, 5 Dec 2026). Every decision that is
the project owner's (stack, a framework exception, database, hosting, auth, deployment) runs
through the owner-decisions skill, a core skill of the planner and the tech lead, and ends in a
decision record. plan/planning.json lists them as `decisions`: each with an id, its record
(ADR-NNNN, or "open") and the jobs that depend on it. `approve` refuses while a decision a job
depends on is open, and the plan sheet shows each one. The plan critique checks the discovery
checklist.
"""
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
import test_approvals
import test_planning
import test_tech_lead
import test_vesper

from builder.brains import ADAPTERS, Brain
from builder.contracts import BuilderError
from builder.team import PROFILES, catalog, profile, render

ROOT = Path(__file__).resolve().parents[1]
TEAM = ROOT / "team"
SKILL = TEAM / "skills" / "owner-decisions" / "SKILL.md"
FIXTURE = test_tech_lead.FIXTURE
# P4-T14: the framework is always the owner's, and the API style and libraries joined the kinds.
KINDS = ("stack", "framework", "API style", "libraries", "database", "hosting", "auth", "deployment")


def flat(path):
    return " ".join(Path(path).read_text(encoding="utf-8").split())


class SkillTests(unittest.TestCase):
    def test_the_skill_says_how_to_run_each_kind_of_owner_decision(self):
        text = SKILL.read_text(encoding="utf-8")
        self.assertRegex(text, r"\A---\nname: owner-decisions\ndescription: Use when .+\n---\n")
        words = " ".join(text.split())
        for kind in KINDS:
            with self.subTest(kind=kind):
                self.assertIn(f"### {kind[0].upper()}{kind[1:]}", text)
        for phrase in ("two to four", "Recommendation:", "decision-record.md", "last_checked",
                       "never take silence as a choice", "\"record\": \"open\"", "plan/adr/",
                       "plan/planning.json", "vesper kb search", "needs table", "Vite + React",
                       "| Native mobile | Out of scope for now |"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, words)

    def test_its_database_section_asks_the_questions_then_compares_the_free_databases(self):
        database = flat(SKILL).split("### Database", 1)[1].split("### ", 1)[0]
        for phrase in ("shape and size", "users and regions", "commercial", "backups",
                       "how long the free tier must last", "hosting.md"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, database)
        for provider in ("Neon", "Supabase", "Turso"):
            self.assertIn(provider, database)


class ProfileTests(unittest.TestCase):
    def test_every_core_slot_is_a_tuple_and_its_first_skill_stays_the_default(self):
        for role, (_, core, *_) in PROFILES.items():
            with self.subTest(role=role):
                self.assertIsInstance(core, tuple)
                self.assertTrue(core)
                self.assertEqual(catalog()[role]["default_skill"], core[0])
                self.assertEqual(catalog()[role]["core_skills"], ["critical-thinking", *core])

    def test_owner_decisions_loads_for_the_planner_and_the_tech_lead(self):
        for role, first in (("planner", "discovery"), ("technical-lead", "interface-coordination")):
            with self.subTest(role=role):
                self.assertEqual(PROFILES[role][1], (first, "owner-decisions"))
                skills = profile(role)["skills"]
                self.assertEqual(list(skills), ["critical-thinking", first, "owner-decisions"])
                self.assertIn("## Skill: owner-decisions", render(profile(role)))
                self.assertIn("owner-decisions", flat(TEAM / "roles" / f"{role}.md"))

    def test_one_skill_roles_load_what_they_loaded_before(self):
        for role, (_, core, *_) in PROFILES.items():
            if role in ("planner", "technical-lead"):
                continue
            with self.subTest(role=role):
                self.assertEqual(len(core), 1)
                self.assertEqual(list(profile(role)["skills"]), ["critical-thinking", core[0]])


class RoleTextTests(unittest.TestCase):
    def test_the_planner_frames_the_problem_and_scales_discovery(self):
        role = flat(TEAM / "roles" / "planner.md")
        for words in ("why", "success measure", "non-goals", "build, buy or don't build", "2–3 questions",
                      "10–15", "language and stack", "users and auth", "cache, queue, CDN, realtime, search",
                      "privacy", "accessibility", "running cost", "needs table", "options memo",
                      "pre-mortem", "assumption", "phases", "400 changed lines", "vesper review-plan",
                      "estimate", "owner-decisions", "decisions"):
            with self.subTest(words=words):
                self.assertIn(words, role)

    def test_discovery_follows_the_planning_depth(self):
        skill = flat(TEAM / "skills" / "discovery" / "SKILL.md")
        for words in ("skip", "2–3 questions", "full", "10–15", "language and stack", "owner-decisions"):
            with self.subTest(words=words):
                self.assertIn(words, skill)

    def test_planner_md_documents_the_decisions_section(self):
        guide = flat(ROOT / "docs" / "PLANNER.md")
        for words in ("`decisions`", "\"record\": \"ADR-0002\"", "\"open\"", "`approve` refuses",
                      "owner-decisions", "At `focused` depth `decisions` is optional"):
            with self.subTest(words=words):
                self.assertIn(words, guide)


class DecisionTests(unittest.TestCase):
    """plan/planning.json `decisions` and the approval that waits for them."""

    def setUp(self):
        case = test_planning.PlanningTests("test_canonical_contract_reaches_worker")
        case.setUp()
        self.addCleanup(case.doCleanups)
        self.case, self.root, self.runner = case, case.root, case.runner

    def plan(self, decisions):
        data = self.case.full()
        data["decisions"] = decisions
        self.case.write(data)
        return data

    def adr(self, number, title, status="accepted", where="plan/adr"):
        folder = self.root / where
        folder.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        (folder / f"{number:04d}-{slug}.md").write_text(test_tech_lead.record(number, title, status=status))

    def critique(self):
        from builder.planning import review_plan
        review_plan(self.runner, report=self.case.report(), external_attested=True)
        self.runner.prove_checks()

    def test_full_depth_needs_the_decisions_section(self):
        self.assertIn("decisions", test_planning.FULL_SECTIONS)
        data = self.plan([])
        data.pop("decisions")
        self.case.write(data)
        with self.assertRaisesRegex(BuilderError, r"full depth.*: decisions\b"):
            self.runner.review()

    def test_each_decision_names_its_record_and_the_jobs_that_depend_on_it(self):
        self.adr(1, "Database: Neon Postgres")
        self.adr(2, "Hosting: Render", status="proposed")
        self.adr(3, "Auth: none", status="superseded by ADR-0001")
        good = {"id": "database", "record": "ADR-0001", "jobs": ["J"]}
        self.plan([good, {"id": "hosting", "record": "open", "jobs": []}])
        self.runner.review()
        cases = (("not a list", {"id": "x"}, "list"),
                 ("no id", [{"record": "open", "jobs": []}], "id"),
                 ("same id twice", [good, {**good}], "database.*twice"),
                 ("unknown record", [{**good, "record": "ADR-0009"}], "ADR-0009"),
                 ("not a record", [{**good, "record": "Neon"}], "open.*ADR-NNNN"),
                 ("unknown job", [{**good, "jobs": ["J_X"]}], "J_X"),
                 ("job twice", [{**good, "jobs": ["J", "J"]}], "names J twice"),
                 ("jobs missing", [{"id": "database", "record": "open"}], "jobs"),
                 ("proposed record", [{**good, "record": "ADR-0002"}], "ADR-0002 is proposed"),
                 ("superseded record", [{**good, "record": "ADR-0003"}], "ADR-0003 is superseded"))
        for label, decisions, message in cases:
            with self.subTest(label), self.assertRaisesRegex(BuilderError, "decisions.*" + message):
                self.plan(decisions)
                self.runner.review()

    def test_a_version_1_manifest_keeps_its_rules(self):
        data = self.case.full(version=1)  # runs started before P2-T5: decisions are not read
        data["decisions"] = [{"id": ["not", "checked"], "record": "open", "jobs": ["J"]}, "junk"]
        self.case.write(data)
        self.runner.review()
        self.assertNotIn("Owner decisions", self.runner.review_sheet())
        with self.assertRaisesRegex(BuilderError, "plan critique"):
            self.runner.approve(self.runner.review()["digest"])

    def test_a_decision_may_follow_a_record_an_earlier_run_delivered(self):
        self.adr(1, "Stack: Go and React", where="seed/docs/adr")
        self.plan([{"id": "stack", "record": "ADR-0001", "jobs": ["J"]}])
        self.runner.review()

    def test_a_record_a_later_one_supersedes_is_no_longer_the_answer(self):
        # Accepted records are never edited: the old one keeps "Status: accepted" (review note on #99).
        self.adr(1, "Database: SQLite", where="seed/docs/adr")
        folder = self.root / "plan" / "adr"
        folder.mkdir(parents=True)
        (folder / "0002-database-neon.md").write_text(
            test_tech_lead.record(2, "Database: Neon", supersedes="ADR-0001"))
        self.plan([{"id": "database", "record": "ADR-0001", "jobs": ["J"]}])
        with self.assertRaisesRegex(BuilderError, "decisions: database: ADR-0001 is superseded by ADR-0002"):
            self.runner.review()
        self.plan([{"id": "database", "record": "ADR-0002", "jobs": ["J"]}])
        self.runner.review()

    def test_a_proposed_record_does_not_supersede_the_answer_yet(self):
        # Round-2 note on #99: a draft the owner has not answered leaves the accepted record standing.
        self.adr(1, "Database: SQLite", where="seed/docs/adr")
        folder = self.root / "plan" / "adr"
        folder.mkdir(parents=True)
        (folder / "0002-database-neon.md").write_text(
            test_tech_lead.record(2, "Database: Neon", status="proposed", supersedes="ADR-0001"))
        self.plan([{"id": "database", "record": "ADR-0001", "jobs": ["J"]}])
        self.runner.review()

    def test_a_record_superseded_in_turn_still_replaces_the_one_it_names(self):
        # Round-1 blocker on #100: ADR-0002 was itself replaced, but it still replaced ADR-0001.
        self.adr(1, "Database: SQLite", where="seed/docs/adr")
        folder = self.root / "plan" / "adr"
        folder.mkdir(parents=True)
        (folder / "0002-database-neon.md").write_text(test_tech_lead.record(
            2, "Database: Neon", status="superseded by ADR-0003", supersedes="ADR-0001"))
        (folder / "0003-database-turso.md").write_text(
            test_tech_lead.record(3, "Database: Turso", supersedes="ADR-0002"))
        for number, later in (("ADR-0001", "ADR-0002"), ("ADR-0002", "ADR-0003")):
            with self.subTest(number), self.assertRaisesRegex(BuilderError, f"{number} is superseded by {later}"):
                self.plan([{"id": "database", "record": number, "jobs": ["J"]}])
                self.runner.review()
        self.plan([{"id": "database", "record": "ADR-0003", "jobs": ["J"]}])
        self.runner.review()

    def test_the_records_are_read_once_per_review(self):
        # Round-2 note on #99: find_record read every record once per decision.
        from builder import planning
        self.adr(1, "Database: Neon Postgres")
        self.adr(2, "Hosting: Render")
        self.plan([{"id": "database", "record": "ADR-0001", "jobs": ["J"]},
                   {"id": "hosting", "record": "ADR-0002", "jobs": ["J"]}])
        with mock.patch.object(planning, "all_records", wraps=planning.all_records) as read:
            self.runner.review()
        self.assertEqual(read.call_count, 1)

    def test_approve_refuses_an_open_decision_a_job_depends_on_until_it_is_recorded_and_reviewed(self):
        data = self.plan([{"id": "database", "record": "open", "jobs": ["J"]},
                          {"id": "hosting", "record": "open", "jobs": []}])
        self.critique()
        with self.assertRaises(BuilderError) as refused:
            self.runner.approve(self.runner.review()["digest"])
        self.assertIn("database", str(refused.exception))
        self.assertIn("J", str(refused.exception))
        self.assertNotIn("hosting", str(refused.exception))  # no job waits for it
        from builder import planning
        self.assertFalse(hasattr(planning, "open_decisions"))  # builder/decisions.py has its own
        self.assertFalse(self.runner.state_file.exists())
        # The owner answers: a decision record, then the changed plan is critiqued again.
        self.adr(1, "Database: Neon Postgres")
        data["decisions"][0]["record"] = "ADR-0001"
        self.case.write(data)
        with self.assertRaisesRegex(BuilderError, "plan critique"):
            self.runner.approve(self.runner.review()["digest"])
        self.critique()
        self.runner.approve(self.runner.review()["digest"])
        decisions = self.runner.state()["bundle"]["planning"]["manifest"]["decisions"]
        self.assertEqual(decisions[0]["record"], "ADR-0001")

    def test_the_plan_sheet_shows_each_decision_and_what_waits(self):
        self.adr(1, "Database: Neon Postgres")
        self.plan([{"id": "database", "record": "ADR-0001", "jobs": ["J"]},
                   {"id": "hosting", "record": "open", "jobs": ["J"]}])
        sheet = " ".join(self.runner.review_sheet().split())
        self.assertIn("Owner decisions:", sheet)
        self.assertIn("database: ADR-0001 (plan/adr/0001-database-neon-postgres.md), for J", sheet)
        self.assertIn("hosting: open, approval waits for your answer (J)", sheet)


class CritiquePromptTests(unittest.TestCase):
    def test_a_version_1_plan_is_not_asked_for_decisions(self):
        from builder.contracts import review_bundle
        from builder.planning import discovery_note
        case = test_planning.PlanningTests("test_canonical_contract_reaches_worker")
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.full(version=1)
        note = discovery_note(review_bundle(case.root, include_critique=False)[1])
        self.assertIn("language and stack", note)
        self.assertNotIn("plan/planning.json decisions", note)

    def test_the_critic_checks_the_discovery_checklist(self):
        from builder.planning import review_plan
        case = test_planning.PlanningTests("test_canonical_contract_reaches_worker")
        case.setUp()
        self.addCleanup(case.doCleanups)
        data = case.full()
        data["decisions"] = [{"id": "hosting", "record": "open", "jobs": []}]
        case.write(data)
        template = case.report()
        seen = {}

        def fake_run(command, *, cwd, input_text, env, log, timeout, **_):
            identity = re.search(r'"reviewer": "(reviewer-[0-9a-f]+)"', input_text).group(1)
            seen["prompt"] = input_text
            log.write_text(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "",
                                       "structured_output": {**template, "reviewer": identity}}))
            return 0

        with mock.patch("builder.brains.base.shutil.which", return_value="/usr/local/bin/claude"), \
                mock.patch("builder.process.run_process", fake_run):
            review_plan(case.runner, brain=Brain("claude-code", ADAPTERS["claude-code"]), trust_host=True)
        prompt = " ".join(seen["prompt"].split())
        for words in ("Discovery checklist (P4-T6)", "why, a success measure and non-goals",
                      "build, buy or don't build", "language and stack", "users and auth",
                      "data, cache, queue, CDN, realtime, search and storage",
                      "speed, security, privacy, accessibility, hosting and running cost",
                      "needs table", "native mobile: out of scope for now", "decision record",
                      "about 400 changed lines", "plan/planning.json decisions",
                      "Open decisions in this plan: hosting"):
            with self.subTest(words=words):
                self.assertIn(words, prompt)


class PocketTodoTests(unittest.TestCase):
    """The full-depth fixture records each owner decision with the options shown and the answer."""
    setUp = test_vesper.VesperTests.setUp
    cli = test_vesper.VesperTests.cli
    git = test_vesper.VesperTests.git
    run_with_fixture = test_approvals.PocketTodoSheetTests.run_with_fixture
    text = test_approvals.PocketTodoSheetTests.text
    critique = test_approvals.PocketTodoSheetTests.critique

    def test_the_fixture_records_stack_database_and_hosting_with_options_and_answers(self):
        manifest = json.loads((FIXTURE / "plan" / "planning.json").read_text())
        decisions = {item["id"]: item for item in manifest["decisions"]}
        self.assertLessEqual({"stack", "database", "hosting"}, set(decisions))
        jobs = {job["id"] for job in json.loads((FIXTURE / "plan" / "contract.json").read_text())["jobs"]}
        for name in ("stack", "database", "hosting"):
            with self.subTest(decision=name):
                item = decisions[name]
                self.assertLessEqual(set(item["jobs"]), jobs)
                number = re.fullmatch(r"ADR-(\d{4})", item["record"]).group(1)
                [path] = (FIXTURE / "plan" / "adr").glob(f"{number}-*.md")
                text = path.read_text()
                self.assertIn("Status: accepted", text)
                options = text.split("## Options", 1)[1].split("\n## ", 1)[0]
                rows = [line for line in options.splitlines() if line.startswith("|")]
                self.assertGreaterEqual(len(rows) - 2, 2, path.name)  # header, rule, two or more options
                self.assertIn("Recommendation:", options)
                self.assertRegex(text.split("## Decision", 1)[1], r"The owner chose")

    def test_the_fixture_passes_review_and_the_critique_and_review_shows_the_estimate(self):
        project = self.run_with_fixture()
        sheet = " ".join(self.text(project, "review").split())
        self.assertIn("Estimate:", sheet)
        self.assertIn("Owner decisions:", sheet)
        # P4-T14: each line opens with the option, then its record.
        self.assertIn("hosting: Not hosted: the laptop runs server.py (your answer, the recommended option); "
                      "ADR-0003", sheet)
        self.assertNotIn("approval waits", sheet)
        self.critique(project)
        review = self.cli("--project", project, "review", "--json")
        self.assertEqual(review["files"]["plan_critique"]["report"]["verdict"], "approve")
        self.assertEqual(review["files"]["planning"]["depth"], "full")


if __name__ == "__main__":
    unittest.main()
