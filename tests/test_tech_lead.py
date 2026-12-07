"""Technical lead (System Design Engineer): templates, decision records, hosting pack, spike (P4-T7).

The tech lead's pack (team/knowledge/technical-lead/) holds the templates: an options memo with
back-of-envelope numbers, the component decision table, the decision record (ADR), a library
rubric, a light threat model, an operations plan with its CI/CD section, data modelling, the
hosting and free-database limits (hosting.md) and the one CI rule set (ci.md). At full depth the
architecture artifact must follow the options-memo and component-table templates. Decision
records live in plan/adr/ and are delivered to docs/adr/ (export and the Git patch). The hosting
pack warns when a design keeps data on local disk. `spike` runs a throwaway prototype only after
the owner confirms its plan-limit estimate.
"""
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
import test_approvals
import test_builder
import test_planning
import test_vesper

from builder import knowledge, planning
from builder.brains import Selection
from builder.contracts import BuilderError, inventory
from builder.runner import Runner
from builder.team import profile

ROOT = Path(__file__).resolve().parents[1]
TEAM = ROOT / "team"
PACK = TEAM / "knowledge" / "technical-lead"
FIXTURE = ROOT / "docs" / "plan" / "fixtures" / "pocket-todo"
PACK_FILES = {"options-memo.md", "component-table.md", "decision-record.md", "library-rubric.md",
              "threat-model.md", "operations-plan.md", "hosting.md", "data-modelling.md", "ci.md",
              "capabilities.md"}  # P4-T14
MEMO = test_planning.FULL_ARCHITECTURE


def record(number, title, *, status="accepted", supersedes="none", options=True):
    sections = ["## Context\nThe owner wants data to survive a redeploy.\n"]
    if options:
        sections.append("## Options\n| Option | Limits |\n| --- | --- |\n| Neon Free | 1 GB |\n"
                        "| Supabase Free | 500 MB, paused after a week |\n\nRecommendation: Neon Free.\n")
    sections += ["## Decision\nThe owner chose Neon Free on 2026-12-06.\n",
                 "## Consequences\nA cold first query after 5 idle minutes.\n"]
    return (f"# ADR-{number:04d}: {title}\n\nStatus: {status}\nDate: 2026-12-06\nDecided by: the owner\n"
            f"Supersedes: {supersedes}\n\n" + "\n".join(sections))


def flat(path):
    return " ".join(Path(path).read_text(encoding="utf-8").split())


class PackTests(unittest.TestCase):
    def test_the_pack_holds_every_template_with_valid_front_matter(self):
        files = knowledge.pack("technical-lead")
        self.assertEqual(set(files), PACK_FILES)
        for name in PACK_FILES:
            with self.subTest(name=name):
                meta, _ = knowledge.front_matter((PACK / name).read_text(encoding="utf-8"), name)
                self.assertTrue(meta["sources"])
        found = knowledge.search(files, "options memo back-of-envelope users requests storage hosting", 3)
        self.assertEqual(found[0]["file"], "options-memo.md")

    def test_the_templates_say_what_review_checks(self):
        self.assertIn("## Options memo", flat(PACK / "options-memo.md"))
        for words in ("Users:", "Requests:", "Storage:", "Hosting fit:"):
            self.assertIn(words, flat(PACK / "options-memo.md"))
        table = flat(PACK / "component-table.md")
        for words in ("## Components", "now", "later", "trigger", "Simple now, scale later"):
            self.assertIn(words, table)
        for component in ("Cache", "Queue", "CDN", "Realtime", "Search", "Storage"):
            self.assertIn(f"| {component} |", table)
        adr = flat(PACK / "decision-record.md")
        for words in ("plan/adr/NNNN-short-title.md", "docs/adr/", "seed/docs/adr/", "Supersedes: ADR-NNNN",
                      "Status:", "## Context", "## Options", "## Decision", "## Consequences",
                      "Silence is never a choice"):
            self.assertIn(words, adr)
        rubric = flat(PACK / "library-rubric.md")
        for words in ("Maturity", "Maintenance", "Licence", "Size", "Security history", "Lock-in"):
            self.assertIn(words, rubric)
        operations = flat(PACK / "operations-plan.md")
        for words in ("Logs:", "Alerts:", "Backups:", "Migrations:", "Recovery:", "### CI/CD", "Jobs:",
                      "Triggers:", "Caches:", "Gates:"):
            self.assertIn(words, operations)
        self.assertIn("STRIDE", flat(PACK / "threat-model.md"))

    def test_hosting_lists_at_least_three_free_databases_with_limits_and_sources(self):
        text = (PACK / "hosting.md").read_text(encoding="utf-8")
        meta, _ = knowledge.front_matter(text, "hosting.md")
        self.assertEqual(str(meta["last_checked"]), "2026-12-06")
        section = text.split("## Free hosted databases", 1)[1].split("\n## ", 1)[0]
        rows = [line for line in section.splitlines() if re.match(r"^\| \[[^\]]+\]\(https://", line)]
        self.assertGreaterEqual(len(rows), 3)
        for name in ("Neon", "Supabase", "Turso"):
            self.assertTrue(any(f"[{name}" in row for row in rows), name)
        for row in rows:
            cells = [cell.strip() for cell in row.strip("|").split("|")]
            self.assertEqual(len(cells), 8, row)  # database, engine, storage, pausing, connections, backups, regions, use
            self.assertTrue(all(cells), row)
            source = re.search(r"\((https://[^)]+)\)", cells[0]).group(1)
            self.assertIn(source, meta["sources"])
        flat_text = " ".join(text.split())
        for words in ("Expires 30 days after creation", "Never the default", "No persistent disk",
                      "Personal or non-commercial use only", "names no default database provider"):
            self.assertIn(words.lower(), flat_text.lower())

    def test_ci_md_covers_the_one_rule_set(self):
        text = flat(PACK / "ci.md").lower()
        for words in ("fresh", "lockfile", "type=gha,mode=max", "parallel", "shard", "shallow checkout",
                      "path filters", "required checks", "cancel-in-progress", "one trigger per event",
                      "timeout-minutes", "least permissions", "pinned to commit shas", "trivy", "actionlint"):
            self.assertIn(words, text)
        workflow = (ROOT / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8")
        self.assertIn("team/knowledge/technical-lead/ci.md", workflow)

    def test_data_modelling_is_named_by_the_backend(self):
        text = flat(PACK / "data-modelling.md")
        for words in ("Entities and keys", "Constraints hold the invariants", "Indexes from the queries",
                      "Tenancy and ownership", "Time zones and money", "Soft delete and retention",
                      "How each choice migrates later", "migrations.md"):
            self.assertIn(words, text)
        self.assertIn("/knowledge/technical-lead/data-modelling.md", flat(TEAM / "roles" / "backend.md"))


class RoleTextTests(unittest.TestCase):
    def test_the_role_names_its_templates_stance_records_and_spike(self):
        role = flat(TEAM / "roles" / "technical-lead.md")
        for words in ("simple now, scale later", "Boring technology", "options-memo.md", "## Options memo",
                      "component-table.md", "## Components", "library-rubric.md", "threat-model.md",
                      "operations-plan.md", "ci.md", "data-modelling.md", "decision-record.md", "plan/adr/",
                      "docs/adr/", "seed/docs/adr/", "Supersedes: ADR-NNNN", "hosting.md",
                      "never take silence as a choice", "spike --question", "never promoted"):
            with self.subTest(words=words):
                self.assertIn(words, role)

    def test_the_skill_ties_seams_to_the_data_model_and_records(self):
        skill = flat(TEAM / "skills" / "interface-coordination" / "SKILL.md")
        for words in ("data-modelling.md", "plan/adr/", "seed/docs/adr/", "decision-record.md"):
            self.assertIn(words, skill)

    def test_the_fixture_revision_follows_the_role(self):
        manifest = json.loads((FIXTURE / "plan" / "planning.json").read_text())
        self.assertEqual(manifest["architecture"]["revision"], profile("technical-lead")["revision"])


class ArchitectureTemplateTests(unittest.TestCase):
    setUp = test_planning.PlanningTests.setUp
    full = test_planning.PlanningTests.full
    focused = test_planning.PlanningTests.focused
    write = test_planning.PlanningTests.write
    def write_architecture(self, text):
        (self.root / "plan" / "architecture.md").write_text(text)

    def test_full_depth_architecture_follows_the_memo_and_component_templates(self):
        self.full()
        self.write_architecture(MEMO)
        self.runner.review()
        cases = {"no memo": (MEMO.replace("## Options memo", "## Thoughts"), "## Options memo"),
                 "no numbers": (MEMO.replace("- Requests: about 20 a minute at peak.\n", ""), "requests"),
                 "no table": (MEMO.split("## Components")[0], "## Components"),
                 "a component left out": (MEMO.replace("| Search | no | Short lists |\n", ""), "search"),
                 "a component undecided": (MEMO.replace("| Cache | no | Reads are cheap |", "| Cache | | |"),
                                           "must decide cache"),
                 "a decision only in the reason": (MEMO.replace("| Cache | no | Reads are cheap |",
                                                                "| Cache | | not needed now |"), "must decide cache")}
        for label, (text, words) in cases.items():
            with self.subTest(label):
                self.write_architecture(text)
                with self.assertRaisesRegex(BuilderError, f"(?i)architecture.md.*{re.escape(words)}"):
                    self.runner.review()

    def test_a_decision_may_be_bold_or_carry_its_trigger(self):
        self.full()
        self.write_architecture(MEMO.replace("| Cache | no |", "| Cache | **no** |")
                                .replace("| Realtime | no |", "| Realtime | later: when two people edit |"))
        self.runner.review()
        self.write_architecture(MEMO.replace("| Cache | no | Reads are cheap |", "| Cache | maybe | no |"))
        with self.assertRaisesRegex(BuilderError, "must decide cache"):
            self.runner.review()

    def test_a_table_without_outer_pipes_counts(self):
        # GitHub-flavoured Markdown allows rows without a leading or trailing | (review note on #98).
        head, table = MEMO.split("## Components\n", 1)
        bare = "\n".join(line.strip().strip("|").strip() if line.startswith("|") else line
                         for line in table.splitlines())
        self.full()
        self.write_architecture(head + "## Components\n" + bare + "\n")
        self.runner.review()
        self.write_architecture(head + "## Components\n" + bare.replace("Cache | no |", "Cache | |") + "\n")
        with self.assertRaisesRegex(BuilderError, "must decide cache"):
            self.runner.review()
        # Prose with a | is not a table row (round-1 note on #100).
        prose = MEMO.replace("| Cache | no | Reads are cheap |\n", "") + "\nCache | no, we said so above.\n"
        self.write_architecture(prose)
        with self.assertRaisesRegex(BuilderError, "must decide cache"):
            self.runner.review()

    def test_focused_depth_needs_no_memo(self):
        self.focused()
        self.write_architecture("Restore the existing version check.")
        self.runner.review()


class DecisionRecordTests(unittest.TestCase):
    setUp = test_planning.PlanningTests.setUp
    full = test_planning.PlanningTests.full
    focused = test_planning.PlanningTests.focused
    write = test_planning.PlanningTests.write
    def adr(self, name, text):
        folder = self.root / "plan" / "adr"
        folder.mkdir(exist_ok=True)
        (folder / name).write_text(text)

    def test_records_follow_the_template(self):
        test_planning.narrow(self.root)
        self.adr("0001-database.md", record(1, "Database: Neon Postgres"))
        self.adr("0002-hosting.md", record(2, "Hosting", status="proposed"))
        self.adr(".DS_Store", "Finder's folder settings")  # a dotfile is not a record
        self.runner.review()
        cases = {"0003-Bad Name.md": (record(3, "x"), "NNNN-short-title"),
                 "0003-title.md": (record(4, "Title"), "ADR-0003"),
                 "0004-status.md": (record(4, "Status").replace("Status: accepted", "Status: maybe"), "Status"),
                 "0005-options.md": (record(5, "Options", options=False), "## Options"),
                 "0006-ghost.md": (record(6, "Ghost", supersedes="ADR-0042"), "ADR-0042")}
        for name, (text, words) in cases.items():
            with self.subTest(name):
                self.adr(name, text)
                with self.assertRaisesRegex(BuilderError, re.escape(words)):
                    self.runner.review()
                (self.root / "plan" / "adr" / name).unlink()

    def test_a_new_record_continues_after_the_seed_and_may_supersede_it(self):
        test_planning.narrow(self.root)
        earlier = self.root / "seed" / "docs" / "adr"
        earlier.mkdir(parents=True)
        (earlier / "0001-database.md").write_text(record(1, "Database: SQLite on the laptop"))
        self.adr("0001-database.md", record(1, "Database: Neon Postgres"))
        with self.assertRaisesRegex(BuilderError, "ADR-0001 is already in seed/docs/adr"):
            self.runner.review()
        (self.root / "plan" / "adr" / "0001-database.md").unlink()
        self.adr("0002-database.md", record(2, "Database: Neon Postgres", supersedes="ADR-0001"))
        self.runner.review()


class HostingWarningTests(unittest.TestCase):
    setUp = test_planning.PlanningTests.setUp
    full = test_planning.PlanningTests.full
    focused = test_planning.PlanningTests.focused
    write = test_planning.PlanningTests.write
    def test_local_disk_storage_warns_and_hosted_storage_does_not(self):
        data = self.full()
        self.assertEqual(data["components"]["storage"]["reason"], "SQLite holds the records")
        warnings = self.runner.review()["warnings"]
        self.assertEqual(len(warnings), 1)
        for words in ("local disk", "SQLite holds the records", "Render", "Vercel", "hosting.md",
                      "hosted database", "never hosted"):
            self.assertIn(words, warnings[0])
        for reason in ("Turso, a hosted SQLite", "Neon Postgres chosen by the owner"):
            with self.subTest(reason):
                data["components"]["storage"]["reason"] = reason
                self.write(data)
                self.assertEqual(self.runner.review()["warnings"], [])
        data["components"]["storage"] = {"decision": "no"}
        data["stack"] = {"choice": "Go and a JSON file on disk", "reason": "One owner"}
        self.write(data)
        self.assertIn("json file", self.runner.review()["warnings"][0].lower())

    def test_the_rule_is_read_from_the_hosting_pack(self):
        rule = planning.hosting_rule()
        self.assertIn("sqlite", rule["local_disk"])
        self.assertIn("turso", rule["hosted"])


class PocketTodoTests(unittest.TestCase):
    """The full-depth fixture: options memo, component table and decision records, the database
    choice among them with the options shown."""
    setUp = test_vesper.VesperTests.setUp
    cli = test_vesper.VesperTests.cli
    git = test_vesper.VesperTests.git
    run_with_fixture = test_approvals.PocketTodoSheetTests.run_with_fixture
    text = test_approvals.PocketTodoSheetTests.text

    def test_the_fixture_follows_the_templates_and_records_the_database_choice(self):
        architecture = (FIXTURE / "plan" / "architecture.md").read_text()
        self.assertIn("## Options memo", architecture)
        self.assertIn("## Components", architecture)
        records = sorted((FIXTURE / "plan" / "adr").glob("*.md"))
        self.assertTrue(records)
        database = [path for path in records if "database" in path.name]
        self.assertEqual(len(database), 1)
        text = database[0].read_text()
        options = text.split("## Options", 1)[1].split("\n## ", 1)[0]
        for name in ("SQLite", "Neon", "Supabase", "Turso"):
            self.assertIn(name, options)
        self.assertIn("Recommendation:", options)
        self.assertRegex(text.split("## Decision", 1)[1], r"The owner")
        project = self.run_with_fixture()
        review = self.cli("--project", project, "review", "--json")
        self.assertEqual(len(review["warnings"]), 1, review["warnings"])  # SQLite on the laptop, never hosted
        self.assertIn("Hosting:", self.text(project, "review"))


class DeliveryTests(unittest.TestCase):
    setUp = test_builder.BuilderTests.setUp
    write_plan = test_builder.BuilderTests.write_plan
    args = test_builder.BuilderTests.args
    command = test_builder.BuilderTests.command
    approve = test_builder.BuilderTests.approve
    candidate = test_builder.BuilderTests.candidate

    def test_export_writes_the_plan_records_to_docs_adr(self):
        (self.project / "plan" / "adr").mkdir()
        (self.project / "plan" / "adr" / "0001-file-layout.md").write_text(record(1, "File layout"))
        (self.project / "plan" / "adr" / ".DS_Store").write_text("Finder's folder settings")
        self.approve()
        for job, name, value in (("J1", "first.txt", "one"), ("J2", "second.txt", "two")):
            attempt, workspace = self.candidate(job)
            (workspace / name).write_text(value)
            self.command("submit", attempt["id"])
        export = self.project.parent / "export"
        self.command("export", str(export))
        self.assertEqual(sorted(str(path.relative_to(export)) for path in export.rglob("*") if path.is_file()),
                         ["docs/adr/0001-file-layout.md", "first.txt", "second.txt"])
        self.assertEqual((export / "docs/adr/0001-file-layout.md").read_text(), record(1, "File layout"))
        self.assertFalse((self.project / ".builder" / "delivery").exists() and
                         any((self.project / ".builder" / "delivery").iterdir()))

    def finished(self, records, read_only=(), **written):
        """A run whose J1 may also write docs/, with ``records`` in plan/adr/, both jobs done. J1's
        folders named in ``read_only`` lose their write permission before it is submitted."""
        self.plan["jobs"][0]["paths"] = ["first.txt", "docs"]
        self.write_plan()
        (self.project / "plan" / "adr").mkdir()
        for name, text in records.items():
            (self.project / "plan" / "adr" / name).write_text(text)
        self.approve()
        for job, files in (("J1", {"first.txt": "one", **written}), ("J2", {"second.txt": "two"})):
            attempt, workspace = self.candidate(job)
            for name, value in files.items():
                (workspace / name).parent.mkdir(parents=True, exist_ok=True)
                (workspace / name).write_text(value)
            for folder in read_only if job == "J1" else ():
                (workspace / folder).chmod(0o555)
            self.command("submit", attempt["id"])

    def test_a_cleanup_that_fails_never_hides_the_export_error(self):
        # Round-1 note on #100: removing the delivery copy is best effort.
        self.finished({"0001-file-layout.md": record(1, "File layout")})

        def busy(path):  # fails only on the cleanup, once the delivery copy exists
            if path.exists():
                raise OSError("busy")
        with mock.patch("pathlib.Path.rename", side_effect=OSError("disk full")), \
                mock.patch("builder.runner.remove_tree", side_effect=busy), \
                self.assertRaisesRegex(OSError, "disk full"):
            Runner(self.project).export(self.project.parent / "export")

    def test_a_failed_export_leaves_no_delivery_copy(self):
        # Review note on #98: the copy in .builder/delivery/ was removed only when export succeeded.
        self.finished({"0001-file-layout.md": record(1, "File layout")})
        delivery = self.project / ".builder" / "delivery"
        with mock.patch("pathlib.Path.rename", side_effect=OSError("disk full")), \
                self.assertRaisesRegex(OSError, "disk full"):
            Runner(self.project).export(self.project.parent / "export")
        self.assertEqual(list(delivery.iterdir()) if delivery.exists() else [], [])

    def test_a_read_only_docs_folder_still_gets_the_records(self):
        # Review note on #98: a snapshot whose docs/ has no write permission raised a raw OSError.
        self.finished({"0001-file-layout.md": record(1, "File layout")}, **{"docs/notes.md": "Notes"},
                      read_only=["docs"])
        snapshot = self.project / ".builder" / "snapshots"
        self.assertTrue(any(stat.S_IMODE(path.stat().st_mode) == 0o555 for path in snapshot.glob("*/docs")))
        export = self.project.parent / "export"
        self.command("export", str(export))
        self.addCleanup((export / "docs").chmod, 0o755)
        self.assertEqual((export / "docs/adr/0001-file-layout.md").read_text(), record(1, "File layout"))
        self.assertEqual(stat.S_IMODE((export / "docs").stat().st_mode), 0o555)  # kept as approved
        delivery = self.project / ".builder" / "delivery"
        self.assertEqual(list(delivery.iterdir()) if delivery.exists() else [], [])

    def test_an_unmanaged_run_checks_its_records_before_delivering_them(self):
        self.finished({"notes.txt": "not a record"})
        self.assertIn("NNNN-short-title", self.command("export", str(self.project.parent / "export"), code=2))

    def test_a_file_where_the_records_go_is_refused(self):
        self.finished({"0001-file-layout.md": record(1, "File layout")}, docs="a file, not a folder")
        self.assertIn("file at docs", self.command("export", str(self.project.parent / "export"), code=2))

    def test_a_worker_record_with_the_same_number_is_refused(self):
        self.finished({"0001-file-layout.md": record(1, "File layout")},
                      **{"docs/adr/0001-other.md": record(1, "Other")})
        self.assertIn("renumber", self.command("export", str(self.project.parent / "export"), code=2))


class GitDeliveryTests(unittest.TestCase):
    setUp = test_vesper.VesperTests.setUp
    cli = test_vesper.VesperTests.cli
    git = test_vesper.VesperTests.git

    def test_the_reviewed_patch_carries_the_records_and_apply_writes_them(self):
        original = test_planning.narrow

        def narrow_with_record(root, version=2):
            data = original(root, version)
            (root / "plan" / "adr").mkdir(exist_ok=True)
            (root / "plan" / "adr" / "0001-spinner.md").write_text(record(1, "Spinner stops on failure"))
            return data
        with mock.patch.object(test_vesper, "narrow", narrow_with_record):
            _, command = test_vesper.VesperTests.build(self)
        patch = command("patch", binary=True)
        self.assertIn(b"+++ b/after/docs/adr/0001-spinner.md", patch)
        result = command("review-change")
        self.assertEqual(result["files"], ["app.js", "docs/adr/0001-spinner.md"])
        command("apply", "--digest", result["digest"])
        self.assertEqual((self.repo / "docs/adr/0001-spinner.md").read_text(), record(1, "Spinner stops on failure"))
        sheet = max((self.root / "sheets").glob("*-apply-patch.txt")).read_text()
        self.assertIn("docs/adr/0001-spinner.md: +", sheet)


class SpikeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "run"
        from build_local import initialize
        initialize(self.root, "Pocket Todo")
        (self.root / "seed" / "app.js").write_text("export {};\n")
        self.runner = Runner(self.root)
        self.sheets = Path(self.temp.name) / "sheets"
        # A private config: never the owner's (whose confirmer may open a real dialog).
        environ = mock.patch.dict(os.environ, {"VESPER_TEST_SHEETS": str(self.sheets),
                                               "VESPER_CONFIG": test_builder.host_config(self.temp.name)})
        environ.start()
        self.addCleanup(environ.stop)

    def stand_in(self):
        bin_dir = Path(self.temp.name) / "bin"
        bin_dir.mkdir(exist_ok=True)
        exe = bin_dir / "claude"
        exe.write_text(f"#!{sys.executable}\n" + SPIKE_STAND_IN)
        exe.chmod(0o700)
        patcher = mock.patch.dict(os.environ, {"PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]})
        patcher.start()
        self.addCleanup(patcher.stop)
        return bin_dir

    def brain(self):
        return Selection(worker="claude-code", settings={}).worker("technical-lead")

    def spike(self, **kwargs):
        from builder.spike import spike
        return spike(self.runner, self.brain(), None, True, question="Can SQLite take 20 parallel writes?",
                     timeout=60, **kwargs)

    def test_a_spike_refuses_to_run_without_the_owners_confirmation(self):
        bin_dir = self.stand_in()
        before = {name: inventory(self.root / name) for name in ("plan", "seed")}
        with mock.patch.dict(os.environ, {"VESPER_TEST_CONFIRM_ANSWER": "no"}), \
                self.assertRaisesRegex(BuilderError, "Running this spike was not confirmed by a human"):
            self.spike()
        self.assertFalse((bin_dir / "brief.md").exists(), "the brain must not start")
        sheet = max(self.sheets.glob("*-run-spike.txt")).read_text()
        for words in ("Vesper Relay: run this spike", "Question: Can SQLite take 20 parallel writes?",
                      "Time box: 1 min", "Estimate: 1 spike, 1–1 AI calls", "never promoted"):
            self.assertIn(words, sheet)
        # With the default tty confirmer and no terminal (an AI's tool call), it is refused too.
        with open(os.devnull) as no_terminal, mock.patch.dict(os.environ, {"VESPER_TEST_CONFIRMER": ""}), \
                mock.patch("sys.stdin", no_terminal), \
                self.assertRaisesRegex(BuilderError, "Running this spike needs a human at a terminal"):
            self.spike()
        self.assertFalse((bin_dir / "brief.md").exists(), "the brain must not start")
        self.assertEqual({name: inventory(self.root / name) for name in ("plan", "seed")}, before)
        self.assertFalse((self.root / ".builder" / "spikes").exists() and any((self.root / ".builder" / "spikes").iterdir()))

    def test_a_confirmed_spike_keeps_its_report_and_never_its_prototype(self):
        bin_dir = self.stand_in()
        before = {name: inventory(self.root / name) for name in ("plan", "seed")}
        result = self.spike()
        prompt = (bin_dir / "brief.md").read_text()
        for words in ("# Technical lead", "Can SQLite take 20 parallel writes?", "spike/", "report/spike.md",
                      "never promoted"):
            self.assertIn(words, prompt)
        self.assertEqual((bin_dir / "layout.txt").read_text(), "plan report seed spike")
        report = self.root / result["report"]
        self.assertEqual(report.read_text(), "# Spike\n\nYes: 20 writes in 0.4 s with a busy timeout.\n")
        self.assertEqual(sorted(path.name for path in report.parent.iterdir()), ["spike.log", "spike.md"])
        self.assertIn("Yes: 20 writes", result["answer"])
        self.assertEqual({name: inventory(self.root / name) for name in ("plan", "seed")}, before)
        confirmations = json.loads((self.root / ".builder" / "confirmations.json").read_text())
        self.assertEqual(confirmations[-1]["action"], "run-spike")

    def test_a_spike_without_a_report_says_so(self):
        self.stand_in()
        (Path(self.temp.name) / "bin" / "no-report").write_text("")
        with self.assertRaisesRegex(BuilderError, "report/spike.md"):
            self.spike()

    def test_a_spike_that_fails_keeps_the_report_it_wrote(self):
        self.stand_in()
        (Path(self.temp.name) / "bin" / "fail").write_text("")
        with self.assertRaisesRegex(BuilderError, r"exited 1 \(its report so far is kept in \.builder/spikes/"):
            self.spike()
        kept = list((self.root / ".builder" / "spikes").glob("*/spike.md"))
        self.assertEqual(len(kept), 1)
        self.assertIn("Yes: 20 writes", kept[0].read_text())

    @staticmethod
    def report_disk_full():
        """copy_file that fails only when it keeps the spike's report."""
        from builder.runner import copy_file

        def copy(source, destination):
            if Path(destination).name == "spike.md":
                raise OSError("disk full")
            return copy_file(source, destination)
        return copy

    def test_a_report_that_cannot_be_kept_still_names_the_exit_code(self):
        # Review note on #98: an OSError while keeping the report replaced the "exited N" message.
        self.stand_in()
        (Path(self.temp.name) / "bin" / "fail").write_text("")
        with mock.patch("builder.runner.copy_file", side_effect=self.report_disk_full()), \
                self.assertRaisesRegex(BuilderError, r"exited 1\n") as failed:
            self.spike()
        self.assertNotIn("kept in", str(failed.exception))
        self.assertEqual(list((self.root / ".builder" / "spikes").glob("*/spike.md")), [])  # no partial copy

    def test_a_finished_spike_whose_report_cannot_be_kept_says_why(self):
        self.stand_in()
        with mock.patch("builder.runner.copy_file", side_effect=self.report_disk_full()), \
                self.assertRaisesRegex(BuilderError, "report/spike.md could not be kept: disk full"):
            self.spike()

    def test_the_cli_names_spike(self):
        usage = (ROOT / "docs" / "USAGE.md").read_text()
        self.assertIn("spike --question", usage)
        result = subprocess.run([sys.executable, "-B", str(ROOT / "vesper.py"), "spike", "--help"],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--question", result.stdout)


SPIKE_STAND_IN = """import json, sys
from pathlib import Path
HERE = Path(sys.argv[0]).parent
(HERE / 'brief.md').write_text(sys.stdin.read())
(HERE / 'layout.txt').write_text(' '.join(sorted(p.name for p in Path('.').iterdir())))
Path('spike/bench.py').write_text('print(1)')
if not (HERE / 'no-report').exists():
    Path('report/spike.md').write_text('# Spike\\n\\nYes: 20 writes in 0.4 s with a busy timeout.\\n')
print(json.dumps({'type': 'result', 'result': 'Spike done [verified: ran bench.py].'}))
if (HERE / 'fail').exists():
    raise SystemExit(1)
"""


if __name__ == "__main__":
    unittest.main()
