"""Frontend role, skills and the designer contract (P4-T4).

The frontend role builds strictly from the approved design system (tokens, the component map, the
motion spec), adds only dependencies the approved spec lists, works components first, renders its
own work and meets Core Web Vitals. Four new skills cover the default stack's app shapes. A
build or design run with frontend jobs starts with a J_COMPONENTS job that every other frontend
job depends on: `review` refuses the plan otherwise, and `draft-checks` gives that job the
DESIGN_STORIES gate, which builds Storybook statically, checks every component and state in
components.json has a story, runs axe-core on each story and saves its screenshots for the
designer's review. A worker's `## Design deviations` section becomes design backlog items that
the designer's review decides.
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
import test_design
import test_design_gates

from builder import design, review_gate
from builder.brains import Selection
from builder.contracts import BuilderError, inventory, validate
from builder.decisions import designer_decides, owner_follows, record_deviations
from builder.decisions import load as backlog
from builder.providers import design_deviations
from builder.team import PROFILES, profile

ROOT = Path(__file__).resolve().parents[1]
TEAM = ROOT / "team"
FIXTURE = ROOT / "tests" / "fixtures" / "frontend-build" / "contract.json"
STORIES = ROOT / "tests" / "fixtures" / "design-gates" / "storybook"
NEW_SKILLS = ("vite-app", "astro-site", "storybook-components", "web-performance")


def text(path):
    return (TEAM / path).read_text(encoding="utf-8")


def flat(path):
    """The file's text on one line, so a phrase may wrap."""
    return " ".join(text(path).split())


class RoleTextTests(unittest.TestCase):
    def test_the_frontend_builds_strictly_from_the_approved_design_system(self):
        role = flat("roles/frontend.md")
        self.assertNotIn("Do not add a new dependency", role)
        for words in ("only dependencies listed in the approved spec", "tokens.json", "components.json",
                      "motion.json", "Storybook", "vesper render", "Vitest", "Testing Library", "Playwright",
                      "LCP ≤ 2.5 s", "INP ≤ 200 ms", "CLS ≤ 0.1", "bundle budget", "sitemap", "favicon",
                      "social card", "Content-Security-Policy", "dangerouslySetInnerHTML", "typecheck", "lint",
                      "format", "## Design deviations", "J_COMPONENTS"):
            with self.subTest(words=words):
                self.assertIn(words, role)

    def test_the_react_skill_covers_the_default_stack(self):
        skill = flat("skills/react/SKILL.md")
        for words in ("Redux Toolkit", "RTK Query", "@rtk-query/codegen-openapi", "api/openapi.yaml",
                      "data router", "loader", "errorElement", "React Hook Form", "Zod", "error boundar",
                      "useState", "URL", "store"):
            with self.subTest(words=words):
                self.assertIn(words, skill)

    def test_the_new_skills_load_for_the_frontend_role(self):
        selected = profile("frontend", list(NEW_SKILLS))
        for name in NEW_SKILLS:
            with self.subTest(skill=name):
                head = re.match(r"---\nname: (.+)\ndescription: (Use when .+)\n---\n", text(f"skills/{name}/SKILL.md"))
                self.assertTrue(head, f"{name} needs name and description front matter")
                self.assertEqual(head.group(1), name)
                self.assertIn(name, selected["skills"])
                self.assertIn(name, PROFILES["frontend"][2])

    def test_astro_islands_that_share_state_wrap_the_same_store_module(self):
        skill = flat("skills/astro-site/SKILL.md")
        for words in ("React islands", "Provider", "same store module", "client:visible"):
            with self.subTest(words=words):
                self.assertIn(words, skill)

    def test_the_storybook_and_performance_skills_name_their_gates(self):
        self.assertIn("DESIGN_STORIES", flat("skills/storybook-components/SKILL.md"))
        self.assertIn("build-storybook", flat("skills/storybook-components/SKILL.md"))
        for words in ("LCP", "INP", "CLS", "bundle budget"):
            self.assertIn(words, flat("skills/web-performance/SKILL.md"))

    def test_the_planner_puts_the_components_job_first(self):
        planner = flat("roles/planner.md")
        self.assertIn("J_COMPONENTS", planner)
        self.assertIn("depend on J_COMPONENTS", planner)


def run_order(contract):
    """The order the runner takes jobs in: the first job in contract order whose dependencies are done."""
    done, order = set(), []
    while len(order) < len(contract["jobs"]):
        job = next(job for job in contract["jobs"] if job["id"] not in done and set(job["depends_on"]) <= done)
        done.add(job["id"])
        order.append(job)
    return [job["id"] for job in order]


class ComponentsFirstTests(unittest.TestCase):
    """A planner's contract for a frontend build starts with J_COMPONENTS (P4-T4 step 4)."""

    def contract(self):
        return json.loads(FIXTURE.read_text())

    def test_the_planner_fixture_runs_j_components_first(self):
        contract = self.contract()
        validate(contract, {name: ("digest", 0o600) for name in ("api.py", "stories.py", "browser.py")})
        design.components_first(contract)
        self.assertEqual(contract["jobs"][0]["id"], "J_COMPONENTS")
        order = run_order(contract)
        self.assertEqual(order[0], "J_COMPONENTS")
        frontend = [name for name in order if name in {job["id"] for job in contract["jobs"]
                                                       if job["role"] == "frontend"}]
        self.assertEqual(frontend, ["J_COMPONENTS", "J_PAGES"])

    def refused(self, change, words):
        contract = self.contract()
        change(contract)
        with self.assertRaisesRegex(BuilderError, words):
            design.components_first(contract)

    def test_a_frontend_build_without_j_components_is_refused(self):
        def drop(contract):
            contract["jobs"] = [job for job in contract["jobs"] if job["id"] != "J_COMPONENTS"]
            contract["jobs"][-1]["depends_on"] = ["J_API"]
        self.refused(drop, "J_COMPONENTS")

    def test_a_page_job_that_does_not_wait_for_the_components_is_refused(self):
        def early(contract):
            contract["jobs"][2]["depends_on"] = ["J_API"]
        self.refused(early, "J_PAGES must depend on J_COMPONENTS")

    def test_waiting_through_another_job_counts(self):
        contract = self.contract()
        contract["jobs"].append({"id": "J_SETTINGS", "role": "frontend", "goal": "Settings screen",
                                 "paths": ["web/src/settings"], "depends_on": ["J_PAGES"], "checks": ["G_BROWSER"]})
        design.components_first(contract)

    def test_j_components_must_be_a_frontend_job(self):
        def backend(contract):
            contract["jobs"][0]["role"] = "backend"
        self.refused(backend, "J_COMPONENTS must be a frontend job")


class ReviewTests(test_design.Base):
    """`review` applies the rule to a build or design run with a frontend job."""

    def test_review_refuses_a_frontend_build_whose_first_frontend_job_is_not_j_components(self):
        test_design.write_design(self.root)
        self.runner.review()
        contract = json.loads((self.root / "plan" / "contract.json").read_text())
        contract["jobs"][0]["id"] = "J_HOME"
        (self.root / "plan" / "contract.json").write_text(json.dumps(contract))
        self.refused("components first: a build with frontend jobs needs a J_COMPONENTS job")

    def test_a_frontend_job_outside_a_build_or_design_run_needs_no_components_job(self):
        for path in (self.root / ".vesper.json", self.root / "plan/intake.json"):
            value = json.loads(path.read_text())
            value.get("intake", value)["mode"] = "feature"
            path.write_text(json.dumps(value))
        contract = json.loads((self.root / "plan" / "contract.json").read_text())
        contract["jobs"][0]["id"] = "J_FIX"
        (self.root / "plan" / "contract.json").write_text(json.dumps(contract))
        self.runner.review()


class GateAssignmentTests(unittest.TestCase):
    """`draft-checks` gives J_COMPONENTS the token and stories gates, the page jobs the page gates."""

    def workspace(self, jobs):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "plan").mkdir()
        test_design.write_design(root)
        contract = json.loads(FIXTURE.read_text())
        contract["jobs"] = [job for job in contract["jobs"] if job["id"] in jobs]
        (root / "plan" / "contract.json").write_text(json.dumps(contract))
        return root

    def test_the_components_job_gets_the_stories_gate_and_the_pages_the_page_gates(self):
        root = self.workspace(("J_COMPONENTS", "J_API", "J_PAGES"))
        added = design.install_gates(root)
        self.assertEqual(added, [ident for ident, *_ in design.DESIGN_GATES])
        contract = json.loads((root / "plan" / "contract.json").read_text())
        jobs = {job["id"]: job["checks"] for job in contract["jobs"]}
        self.assertEqual(jobs["J_COMPONENTS"], ["G_STORIES", "DESIGN_TOKENS", "DESIGN_STORIES"])
        self.assertEqual(jobs["J_PAGES"], ["G_BROWSER", "DESIGN_TOKENS", "DESIGN_ANTIPATTERNS", "DESIGN_A11Y",
                                           "DESIGN_MOTION", "DESIGN_FIDELITY"])
        self.assertEqual(jobs["J_API"], ["G_API"])
        stories = next(item for item in contract["checks"] if item["id"] == "DESIGN_STORIES")
        self.assertEqual(stories["command"], ["node", ".vesper-design/gate.ts", "stories"])
        package = root / "checks" / design.GATE_FOLDER
        self.assertEqual(json.loads((package / "components.json").read_text()), test_design.COMPONENTS)
        config = json.loads((package / "config.json").read_text())
        self.assertEqual(config["storybook"], {"build": ["pnpm", "build-storybook"], "out": "storybook-static"})
        self.assertIn("DESIGN_STORIES", design.GATES_TASK)
        for name in ("api.py", "stories.py", "browser.py"):
            (root / "checks" / name).write_text("assert True\n")
        validate(contract, inventory(root / "checks"))

    def test_a_components_job_with_no_page_job_also_carries_the_page_gates(self):
        root = self.workspace(("J_COMPONENTS",))
        design.install_gates(root)
        contract = json.loads((root / "plan" / "contract.json").read_text())
        self.assertEqual(contract["jobs"][0]["checks"],
                         ["G_STORIES", *(ident for ident, *_ in design.DESIGN_GATES)])

    def test_the_packaged_config_names_the_storybook(self):
        self.assertIn('"storybook"', (design.GATES / "README.md").read_text())


def stories_gate(broken=None, artifacts=None, out="storybook-static"):
    """Run the stories gate on a copy of the fixture Storybook build (one broken variant laid over it)."""
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp) / "work"
        shutil.copytree(STORIES / "site", work)
        if broken:
            shutil.copytree(STORIES / "broken" / broken, work, dirs_exist_ok=True)
        package = work / design.GATE_MOUNT
        package.mkdir()
        for path in design.GATES.iterdir():
            if path.is_file() and path.name != "config.json":
                shutil.copyfile(path, package / path.name)
        shutil.copytree(test_design_gates.FIXTURE / "package", package, dirs_exist_ok=True)
        config = json.loads((package / "config.json").read_text())
        config["storybook"] = {"build": None, "out": out}
        (package / "config.json").write_text(json.dumps(config))
        (package / "components.json").write_text(json.dumps(test_design.COMPONENTS))
        env = {**os.environ, **({"VESPER_ARTIFACTS": str(artifacts)} if artifacts else {})}
        result = subprocess.run([test_design_gates.NODE, f"{design.GATE_MOUNT}/gate.ts", "stories"], cwd=work,
                                capture_output=True, text=True, timeout=300, env=env, check=False)
        return result.returncode, result.stdout + result.stderr


@unittest.skipUnless(test_design_gates.BROWSER, "Playwright and axe-core for Node are not available (VESPER_DESIGN_MODULES)")
class StoriesGateTests(unittest.TestCase):
    def test_every_component_and_state_has_a_story_that_passes_axe_and_is_saved(self):
        with tempfile.TemporaryDirectory() as temp:
            code, output = stories_gate(artifacts=Path(temp))
            self.assertEqual(code, 0, output)
            saved = sorted(path.name for path in Path(temp).iterdir())
            self.assertIn("button--disabled-375-light-story.png", saved)
            self.assertIn("stock-chart--empty-1280-dark-story.png", saved)
            self.assertEqual(len([name for name in saved if name.endswith("-story.png")]), 7 * 4)
            listing = (Path(temp) / "stories.txt").read_text()
            self.assertIn("Components/Button: Disabled (button--disabled)", listing)

    def test_a_state_without_a_story_fails(self):
        code, output = stories_gate("missing-state")
        self.assertEqual(code, 1, output)
        self.assertIn("FAIL DESIGN_STORIES Button: no story shows state loading", output)
        self.assertIn("FAIL DESIGN_STORIES StockChart: no story", output)

    def test_a_story_with_an_accessibility_violation_fails(self):
        code, output = stories_gate("a11y")
        self.assertEqual(code, 1, output)
        self.assertRegex(output, r"FAIL DESIGN_STORIES stock-chart--empty at 375px light: label")

    def test_a_story_that_fails_to_render_fails(self):
        code, output = stories_gate("error")
        self.assertEqual(code, 1, output)
        self.assertIn("FAIL DESIGN_STORIES button--loading at 375px light: the story failed to render", output)

    def test_a_storybook_without_stories_fails(self):
        code, output = stories_gate("empty")
        self.assertEqual(code, 1, output)
        self.assertIn("FAIL DESIGN_STORIES the Storybook build has no stories", output)

    def test_a_storybook_with_no_build_output_cannot_run(self):
        code, output = stories_gate(out="missing")
        self.assertEqual(code, 2, output)
        self.assertIn("missing/index.json", output)


class DeviationTests(unittest.TestCase):
    """A worker's `## Design deviations` section (P4-T4 step 5)."""

    def test_each_item_of_the_section_is_one_deviation(self):
        said = ("Built the ledger. [verified: gate passed]\n\n"
                "## Design deviations\n\n"
                "- The ledger stacks at 768px instead of a table: six columns do not fit.\n"
                "  The mock shows only 375 and 1280.\n"
                "* Used `--space-3` for the toolbar gap; the mock's 14px has no token.\n\n"
                "## Checks run\n- pnpm test [verified]\n")
        self.assertEqual(design_deviations(said), [
            "The ledger stacks at 768px instead of a table: six columns do not fit. The mock shows only 375 and 1280.",
            "Used `--space-3` for the toolbar gap; the mock's 14px has no token."])

    def test_a_paragraph_is_one_deviation_and_none_is_none(self):
        self.assertEqual(design_deviations("### design deviations\nThe footer is one column.\n"),
                         ["The footer is one column."])
        for said in ("No section here.", "## Design deviations\nNone.\n", "## Design deviations\n- none\n",
                     "## Design deviations\n\n## Next\n"):
            with self.subTest(said=said):
                self.assertEqual(design_deviations(said), [])

    def test_only_the_lists_introduction_is_dropped(self):
        said = ("## Design deviations\nTwo deviations:\n- The footer is one column:\n  six links do not fit.\n"
                "- The toolbar wraps at 375px, as follows:\n")
        self.assertEqual(design_deviations(said), ["The footer is one column: six links do not fit.",
                                                   "The toolbar wraps at 375px, as follows:"])
        said = "## Design deviations\nThe header is one row.\nAlso:\n- The footer is one column.\n"
        self.assertEqual(design_deviations(said), ["The header is one row.", "The footer is one column."])

    def test_prose_after_a_list_wrapped_introductions_and_uneven_indents(self):
        # Round 3 on PR #92.
        for body, expected in (("- A\n\nThat is all.", ["A", "That is all."]),
                               ("We made the following\ndeviations:\n- A", ["A"]),
                               ("  - A\n- B", ["A", "B"]),
                               ("- A\n  - nested\n\n  more of A\n- B", ["A - nested more of A", "B"])):
            with self.subTest(body=body):
                self.assertEqual(design_deviations("## Design deviations\n" + body), expected)

    def test_deviations_are_cut_and_capped(self):
        said = "## Design deviations\n" + "".join(f"- {'x' * 900} {n}\n" for n in range(30))
        found = design_deviations(said)
        self.assertEqual(len(found), 20)
        self.assertTrue(all(len(item) <= 600 for item in found))


class DeviationRunTests(test_design.Base):
    """A deviation lands in the backlog with category design, and the designer's review decides it."""

    def test_a_deviation_section_lands_in_the_backlog_and_reaches_the_designer(self):
        said = ("Wrote server.py [verified: gate passed].\n\n## Design deviations\n"
                "- The ledger stacks at 768px: six columns do not fit.\n")
        script = (test_design_gates.DESIGN_STAND_IN
                  .replace("'Wrote server.py [verified: gate passed].'", repr(said))
                  .replace("(HERE / 'design-screens.json').write_text(json.dumps(packet.get('design_screens')))",
                           "(HERE / 'design-screens.json').write_text(json.dumps(packet.get('design_screens')))\n"
                           "    (HERE / 'deviations.json').write_text(json.dumps(packet.get('deviations')))\n"
                           "    (HERE / 'omitted.json').write_text(json.dumps(packet.get('design_screens_omitted')))"))
        bin_dir = Path(self.temp.name) / "bin"
        bin_dir.mkdir()
        exe = bin_dir / "claude"
        exe.write_text(f"#!{sys.executable}\n" + script)
        exe.chmod(0o700)
        patcher = mock.patch.dict(os.environ, {"PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]})
        patcher.start()
        self.addCleanup(patcher.stop)
        test_design.write_design(self.root)
        (self.root / "checks" / "gate.py").write_text(test_design_gates.SCREENSHOT_GATE)
        contract = json.loads((self.root / "plan" / "contract.json").read_text())
        contract["jobs"][0]["max_attempts"] = 1
        (self.root / "plan" / "contract.json").write_text(json.dumps(contract))
        self.approve()
        with mock.patch("builder.runner.DESIGN_SCREENS_LIMIT", 0):
            self.runner.run(Selection(worker="claude-code"), trust_host=True, reserve=0)
        attempt = self.runner.state()["attempts"][-1]
        # More screenshots than the review lists: the designer is told which it cannot see.
        self.assertEqual(json.loads((bin_dir / "omitted.json").read_text()),
                         ["artifacts/G/home-1280-light-side-by-side.png"])
        self.assertEqual(attempt["deviations"], ["The ledger stacks at 768px: six columns do not fit."])
        items = [item for item in backlog(self.root)["items"] if item["source"] == "design-deviation"]
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual((item["category"], item["job"], item["attempt"], item["status"]),
                         ("design", "J_COMPONENTS", attempt["id"], "noted"))
        self.assertEqual(item["deviation"], "The ledger stacks at 768px: six columns do not fit.")
        shown = json.loads((bin_dir / "deviations.json").read_text())
        self.assertEqual(shown, [{"id": item["id"], "deviation": item["deviation"]}])
        prompt = (bin_dir / "design-prompt.md").read_text()
        self.assertIn("deviations", prompt)

    def test_the_designers_verdict_is_written_back_to_each_deviation(self):
        attempt = {"id": "A1", "job": "J_COMPONENTS"}
        ids = record_deviations(self.root, attempt, ["Stacks at 768px", "No token for 14px", "Footer one column"])
        deviations = [{"id": name, "deviation": "x"} for name in ids]
        findings = [{"severity": "blocking", "category": "design", "path": "src/Ledger.tsx", "evidence": "",
                     "recommendation": f"{ids[0]}: lay the ledger out as a table, as the mock does."},
                    {"severity": "advisory", "category": "design", "path": "src/Toolbar.tsx", "evidence": "",
                     "recommendation": f"Accept {ids[1]}; the nearest token reads the same."}]
        # The review's findings reach designer_decides after downgrade: a blocker without repro
        # becomes a suspected advisory, and still blocks the deviation (round 2 on PR #92).
        findings, _ = review_gate.downgrade({"verdict": "request_changes", "summary": "", "evidence": {},
                                             "findings": findings})
        findings = findings["findings"]
        self.assertTrue(findings[0].get("suspected"))
        designer_decides(self.root, deviations, findings, "A1")
        decided = {item["id"]: item["decision"] for item in backlog(self.root)["items"]}
        self.assertEqual(decided[ids[0]], {"kind": "designer", "verdict": "blocked", "attempt": "A1"})
        self.assertEqual(decided[ids[1]], {"kind": "designer", "verdict": "accepted", "attempt": "A1"})
        self.assertIsNone(decided[ids[2]])

    def test_the_owners_decision_on_the_blocking_finding_decides_the_deviation(self):
        # Round 3 on PR #92: a dismissed or accepted finding accepts the deviation it blocked, and
        # one sent back to fix blocks it.
        ids = record_deviations(self.root, {"id": "A1", "job": "J_COMPONENTS"}, ["Stacks at 768px", "No token"])
        finding = {"severity": "advisory", "suspected": True, "category": "design", "path": "src/Ledger.tsx",
                   "evidence": "Suspected blocker (no repro given, so it does not block): ",
                   "recommendation": f"{ids[0]}: lay the ledger out as a table."}
        attempt = {"id": "A1", "job": "J_COMPONENTS", "deviation_ids": ids, "finding_ids": ["F9"],
                   "review": {"findings": [finding]}}
        owner_follows(self.root, attempt, ["F9"], "accepted")
        decided = {item["id"]: item["decision"] for item in backlog(self.root)["items"]}
        self.assertEqual(decided[ids[0]], {"kind": "owner", "verdict": "accepted", "attempt": "A1", "finding": "F9"})
        self.assertIsNone(decided[ids[1]])
        owner_follows(self.root, attempt, ["F9"], "blocked")
        self.assertEqual(next(item for item in backlog(self.root)["items"] if item["id"] == ids[0])["decision"]["verdict"],
                         "blocked")

    def test_an_acceptance_leaves_a_deviation_another_undecided_finding_blocks(self):
        # Review of PR #93: accepting one finding does not clear a block another still holds.
        ids = record_deviations(self.root, {"id": "A1", "job": "J_COMPONENTS"}, ["Stacks at 768px"])
        finding = {"severity": "advisory", "suspected": True, "category": "design", "path": "src/Ledger.tsx",
                   "evidence": "", "recommendation": f"{ids[0]}: lay the ledger out as a table."}
        attempt = {"id": "A1", "job": "J_COMPONENTS", "deviation_ids": ids, "finding_ids": ["F9", "F10"],
                   "review": {"findings": [finding, dict(finding, path="src/Row.tsx")]},
                   "awaiting_decision": ["F9", "F10"], "decisions": {}}
        # decide_job records the owner's decision before owner_follows runs.
        attempt["decisions"]["F9"] = {"kind": "accept-risk"}
        owner_follows(self.root, attempt, ["F9"], "accepted")
        self.assertIsNone(next(item for item in backlog(self.root)["items"] if item["id"] == ids[0])["decision"])
        attempt["decisions"]["F10"] = {"kind": "accept-risk"}
        owner_follows(self.root, attempt, ["F10"], "accepted")
        self.assertEqual(next(item for item in backlog(self.root)["items"] if item["id"] == ids[0])["decision"]["verdict"],
                         "accepted")

    def test_the_design_prompt_reviews_the_story_screenshots(self):
        prompt = review_gate.design_prompt()
        for words in ("-story.png", "stories.txt", "every component and state", "deviations",
                      "design_screens_omitted", "put the ID in the finding's recommendation"):
            self.assertIn(words, prompt)


if __name__ == "__main__":
    unittest.main()
