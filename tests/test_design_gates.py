"""Design gates (P4-T3).

gates/design/ is a reusable Playwright + TypeScript gate package that `draft-checks` copies into a
frontend run's checks/, run as five command gates: token compliance, the anti-pattern lint (the
rules in the designer's anti-patterns.md), accessibility (axe-core), reduced motion and visual
fidelity against the approved mocks. A fixture site passes every gate, and a broken copy fails
each one: a raw hex colour, the stock shadcn theme, a missing label, an animation that ignores
reduced motion and a screen that departs from its mock. The browser gates are skipped when
Playwright or axe-core is missing (set VESPER_DESIGN_MODULES to a node_modules folder that has
both to run them outside the sandbox image).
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
import test_prove_checks

from builder import design, qa, review_gate
from builder.brains import Selection
from builder.team import freeze_team, profile
from builder.usage import estimate

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "design-gates"
FONT = ROOT / "team" / "design-kit" / "fonts" / "PatrickHand-Regular.ttf"
NODE = shutil.which("node")


def node_runs_typescript():
    """True when node can run the gate package's .ts files (type stripping, Node 22.18+)."""
    if not NODE:
        return False
    result = subprocess.run([NODE, str(design.GATES / "gate.ts")], capture_output=True, text=True, timeout=60, check=False)
    return result.returncode == 2 and "usage:" in result.stderr


TYPESCRIPT = node_runs_typescript()


def browser_ready():
    if not TYPESCRIPT:
        return False
    script = ("const {createRequire} = require('node:module'), path = require('node:path');"
              "const places = [process.env.VESPER_DESIGN_MODULES && path.join(process.env.VESPER_DESIGN_MODULES, '..', 'x.js'),"
              " path.resolve(process.execPath, '..', '..', 'lib', 'x.js')].filter(Boolean);"
              "for (const name of ['playwright', 'axe-core']) {"
              " if (!places.some((p) => { try { createRequire(p).resolve(name); return true; } catch { return false; } }))"
              "  process.exit(1); }")
    return subprocess.run([NODE, "-e", script], capture_output=True, timeout=60, check=False).returncode == 0


BROWSER = browser_ready()


def gate(name, broken=None, artifacts=None, variant=None, mocks=None, screen=None, rules=None):
    """Run one design gate on a copy of the fixture site, with one broken (or passing) variant laid
    over it, the gate package's mocks replaced by a mock variant, and fields set on the home screen."""
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp) / "work"
        shutil.copytree(FIXTURE / "site", work)
        (work / "src" / "fonts").mkdir()
        shutil.copyfile(FONT, work / "src" / "fonts" / "display.ttf")
        if broken:
            shutil.copytree(FIXTURE / "broken" / broken, work, dirs_exist_ok=True)
        if variant:
            shutil.copytree(FIXTURE / "variants" / variant, work, dirs_exist_ok=True)
        package = work / design.GATE_MOUNT
        package.mkdir()
        for path in design.GATES.iterdir():
            if path.is_file() and path.name != "config.json":
                shutil.copyfile(path, package / path.name)
        shutil.copytree(FIXTURE / "package", package, dirs_exist_ok=True)
        if mocks:
            shutil.copytree(FIXTURE / "mock-variants" / mocks, package, dirs_exist_ok=True)
            if (package / "fonts").is_dir():
                shutil.copyfile(FONT, package / "fonts" / "display.ttf")
        if rules:
            data = json.loads((package / "rules.json").read_text())
            rules(data)
            (package / "rules.json").write_text(json.dumps(data))
        if screen:
            settings = json.loads((package / "config.json").read_text())
            settings["screens"]["home"].update(screen)
            (package / "config.json").write_text(json.dumps(settings))
        env = {**os.environ, **({"VESPER_ARTIFACTS": str(artifacts)} if artifacts else {})}
        result = subprocess.run([NODE, f"{design.GATE_MOUNT}/gate.ts", name], cwd=work, capture_output=True,
                                text=True, timeout=300, env=env, check=False)
        return result.returncode, result.stdout + result.stderr


class RulesTests(unittest.TestCase):
    def test_rules_json_is_the_designer_packs_anti_patterns(self):
        shipped = json.loads((design.GATES / "rules.json").read_text())
        self.assertEqual(shipped, design.designer_rules()[0])

    def test_every_dom_rule_has_a_browser_check(self):
        source = (design.GATES / "browser.ts").read_text()
        implemented = set(re.findall(r'^  "(AP-\d{2})": `', source, re.MULTILINE))
        wanted = {rule["id"] for rule in design.designer_rules()[0]["rules"] if rule["check"] == "dom"}
        self.assertTrue(wanted)
        self.assertEqual(implemented, wanted)

    def test_review_only_entries_stay_out_of_the_gate(self):
        rules, review = design.designer_rules()
        ids = {rule["id"] for rule in rules["rules"]}
        self.assertTrue(review)
        self.assertFalse(ids & {ident for ident, _, _ in review})

    def test_an_entry_without_a_rule_or_review_line_is_refused(self):
        text = "---\ntitle: t\ntags: [design]\nlast_checked: 2026-12-05\nsources: [https://example.org]\nlicence: x\n---\n## AP-01 Thing\n\nNo rule.\n"
        with self.assertRaisesRegex(Exception, "AP-01 needs one json rule"):
            design.antipattern_rules(text)


@unittest.skipUnless(TYPESCRIPT, "node with TypeScript type stripping (22.18+) is not available")
class SourceGateTests(unittest.TestCase):
    def test_tokens_fail_on_a_raw_hex_colour_and_pass_when_fixed(self):
        code, said = gate("tokens", "tokens")
        self.assertEqual(code, 1, said)
        self.assertIn("src/app.css:21: raw value #6b5d52", said)
        code, said = gate("tokens")
        self.assertEqual(code, 0, said)
        self.assertIn("design gate tokens: passed", said)

    def test_the_token_files_and_tests_may_hold_raw_values(self):
        code, said = gate("tokens")
        self.assertEqual(code, 0, said)

    def test_reduced_motion_fallbacks_allow_fades_and_colour_but_not_what_they_negate(self):
        module = json.dumps((design.GATES / "browser.ts").as_uri())
        script = (f"import {{allowance}} from {module}; "
                  "const read = (text) => allowance({interactions: {a: {reduced_motion: text}}});"
                  "console.log(JSON.stringify(['Fade only, 150ms', 'Colour change', 'none: it stops', 'No fade, instant',"
                  " 'without any colour, fade 0.3s'].map(read)));")
        result = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True,
                                timeout=60, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [
            {"properties": ["opacity"], "max_ms": 150},
            {"properties": ["color", "background-color", "border-color"], "max_ms": 200},
            {"properties": [], "max_ms": 0},
            {"properties": [], "max_ms": 0},
            {"properties": ["opacity"], "max_ms": 300}])

    def test_link_targets_with_hex_names_are_not_colours(self):
        # Review round 2: an anchor such as #add is a link target, not a colour.
        module = json.dumps((design.GATES / "source.ts").as_uri())
        samples = ['<a href="#add">Add</a>', "<Link to='#cafe'>Cafe</Link>", '<use href="#feed" />',
                   "fill: url(#fade);", ".a { color: #fade; }", '<div className="bg-[#fff]">',
                   "style={{ color: '#bad' }}"]
        script = (f"import {{rawValues}} from {module}; "
                  f"console.log(JSON.stringify({json.dumps(samples)}.map((t) => rawValues(t).map((v) => v.value))));")
        result = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True,
                                timeout=60, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [[], [], [], [], ["#fade"], ["#fff"], ["#bad"]])

    def test_a_screen_clock_must_be_a_time_with_its_offset(self):
        for clock in ("soon", "2026-06-11T10:40:00", 1781170800):
            code, said = gate("tokens", screen={"clock": clock})
            self.assertEqual(code, 2, said)
            self.assertIn("clock", said)
        code, said = gate("tokens", screen={"clock": "2026-06-11T10:40:00+01:00"})
        self.assertEqual(code, 0, said)
        for timezone in ("Mars/Olympus", "", 60):
            code, said = gate("tokens", screen={"timezone": timezone})
            self.assertEqual(code, 2, said)
            self.assertIn("timezone", said)
        code, said = gate("tokens", screen={"timezone": "Europe/London"})
        self.assertEqual(code, 0, said)

    def test_an_unknown_gate_is_a_usage_error(self):
        result = subprocess.run([NODE, str(design.GATES / "gate.ts"), "everything"], capture_output=True, text=True,
                                check=False)
        self.assertEqual(result.returncode, 2)


@unittest.skipUnless(BROWSER, "Playwright and axe-core for Node are not available (VESPER_DESIGN_MODULES)")
class BrowserGateTests(unittest.TestCase):
    def test_antipatterns_fail_on_the_stock_shadcn_theme_and_pass_when_fixed(self):
        code, said = gate("antipatterns", "antipatterns")
        self.assertEqual(code, 1, said)
        self.assertIn("AP-03 Stock shadcn theme: src/tokens.css:14", said)
        code, said = gate("antipatterns")
        self.assertEqual(code, 0, said)

    def test_a11y_fails_on_a_missing_label_and_passes_when_fixed(self):
        code, said = gate("a11y", "a11y")
        self.assertEqual(code, 1, said)
        self.assertIn("label", said)
        self.assertEqual(len(re.findall(r"^FAIL DESIGN_A11Y home at (375|1280)px (light|dark): label", said,
                                        re.MULTILINE)), 4, said)
        code, said = gate("a11y")
        self.assertEqual(code, 0, said)

    def test_motion_fails_on_an_animation_that_ignores_reduced_motion_and_passes_when_fixed(self):
        code, said = gate("motion", "motion")
        self.assertEqual(code, 1, said)
        self.assertIn("spin on span.spinner runs under prefers-reduced-motion: reduce; it repeats forever", said)
        code, said = gate("motion")
        self.assertEqual(code, 0, said)

    def test_fidelity_fails_on_a_mock_mismatch_and_passes_when_fixed(self):
        with tempfile.TemporaryDirectory() as temp:
            code, said = gate("fidelity", "fidelity", artifacts=Path(temp))
            self.assertEqual(code, 1, said)
            self.assertIn("differs from the approved mock", said)
            saved = sorted(path.name for path in Path(temp).iterdir())
            self.assertIn("home-1280-light-side-by-side.png", saved)
            self.assertIn("home-375-dark-diff.png", saved)
            self.assertIn("fidelity.txt", saved)
        code, said = gate("fidelity")
        self.assertEqual(code, 0, said)

    def test_nested_cards_fail_but_controls_inside_a_card_do_not(self):
        # P4-G finding 97: a button, a link styled as one and a radio tile's indicator disc each
        # have a border, a radius and their own fill; they are controls, not cards.
        code, said = gate("antipatterns", variant="controls")
        self.assertEqual(code, 0, said)
        code, said = gate("antipatterns", "nested-cards")
        self.assertEqual(code, 1, said)
        self.assertIn("AP-05 Nested cards: home at 375px light: div.card.inner inside section.card.outer", said)
        self.assertIn("AP-05 Nested cards: home at 375px light: div.card.tile inside section.card.outer", said)

    def test_a_screen_with_a_clock_is_checked_at_the_time_its_mock_shows(self):
        # P4-G finding 98: the page paints its band only at Thursday 11 June 2026, 10:40 London.
        clock = {"mock": "mocks/clock.html"}
        code, said = gate("fidelity", variant="clock", screen=clock)
        self.assertEqual(code, 1, said)
        code, said = gate("fidelity", variant="clock", screen={**clock, "clock": "2026-06-11T10:40:00+01:00"})
        self.assertEqual(code, 0, said)

    def test_a_screen_timezone_sets_the_local_time_a_page_reads(self):
        # Review note on PR #120: the clock fixes the instant; a page that reads local time also
        # needs the zone its mock was drawn in.
        clock = {"mock": "mocks/clock.html", "clock": "2026-06-11T10:40:00+01:00"}
        local_is_london = "process.exit(new Date('2026-06-11T10:40:00+01:00').getHours() === 10 ? 0 : 1)"
        if subprocess.run([NODE, "-e", local_is_london], check=False).returncode != 0:
            code, said = gate("fidelity", variant="clock-local", screen=clock)
            self.assertEqual(code, 1, said)
        code, said = gate("fidelity", variant="clock-local", screen={**clock, "timezone": "Europe/London"})
        self.assertEqual(code, 0, said)

    def test_a_mock_reads_the_approved_fonts_it_links_as_parent_fonts(self):
        # Re-staged P4-G critique: the screens link plan/design/fonts as ../fonts/; the gates must
        # serve the package's copy, not whatever the candidate has at /fonts/.
        code, said = gate("fidelity", "fidelity", mocks="linked-assets", screen={"mock": "mocks/linked.html"})
        self.assertEqual(code, 0, said)
        # The mocks gate too: AP-07 fails a heading whose face did not load.
        code, said = gate("mocks", mocks="linked-fonts")
        self.assertEqual(code, 0, said)

    def test_the_mocks_gate_runs_the_dom_rules_on_the_approved_screens(self):
        code, said = gate("mocks")
        self.assertEqual(code, 0, said)
        self.assertIn("design gate mocks: passed", said)
        code, said = gate("mocks", mocks="nested-cards")
        self.assertEqual(code, 1, said)
        self.assertIn("AP-05 Nested cards: home mock at 375px light: div.card.inner inside section.card.outer", said)

        def untrusted(data):
            first = next(rule for rule in data["rules"] if rule["check"] == "source")
            first["passes"].append(first["fails"][0])

        code, said = gate("mocks", rules=untrusted)
        self.assertEqual(code, 2, said)
        self.assertIn("rule catches its own passing example", said)


class SandboxImageTests(unittest.TestCase):
    def test_the_image_has_node_playwright_and_axe_core_for_the_gates(self):
        text = (ROOT / "sandbox" / "Dockerfile").read_text()
        self.assertIn('"playwright@${PLAYWRIGHT_VERSION}"', text)
        self.assertIn('"axe-core@${AXE_CORE_VERSION}"', text)
        self.assertRegex(text, r"ARG AXE_CORE_VERSION=\d+\.\d+\.\d+")
        self.assertRegex(text, r"ARG NODE_VERSION=(2[3-9]|[3-9]\d)\.")  # runs .ts directly

    def test_ci_runs_the_browser_gates_with_the_images_axe_core(self):
        pinned = re.search(r"ARG AXE_CORE_VERSION=(\S+)", (ROOT / "sandbox" / "Dockerfile").read_text()).group(1)
        workflow = (ROOT / ".github" / "workflows" / "checks.yml").read_text()
        self.assertIn(f"axe-core@{pinned}", workflow)
        self.assertIn("python -m unittest tests/test_design_gates.py", workflow)


class DraftChecksTests(test_design.Base):
    """`draft-checks` copies the gate package in for a frontend job and adds the design checks."""

    stand_in = test_prove_checks.DraftChecksTests.stand_in
    brain = test_prove_checks.DraftChecksTests.brain

    def test_a_frontend_run_gets_the_gate_package_and_the_design_checks(self):
        # The run's one frontend job is J_COMPONENTS with no page job, so it takes every design gate (P4-T4).
        test_design.write_design(self.root)
        (self.root / "plan" / "design" / "fonts").mkdir()
        (self.root / "plan" / "design" / "fonts" / "display.woff2").write_bytes(b"wOF2 font")
        bin_dir = self.stand_in()
        result = qa.draft_checks(self.runner, self.brain(), None, True, timeout=60)
        package = self.root / "checks" / design.GATE_FOLDER
        for name in ("gate.ts", "source.ts", "browser.ts", "package.json", "README.md", "rules.json",
                     "config.json", "motion.json", "components.json", "mocks/ledger.html", "fonts/display.woff2"):
            with self.subTest(file=name):
                self.assertIn(f"checks/{design.GATE_FOLDER}/{name}", result["changed"])
        self.assertIn("plan/contract.json", result["changed"])
        self.assertEqual(json.loads((package / "rules.json").read_text()), design.designer_rules()[0])
        self.assertEqual((package / "mocks" / "ledger.html").read_text(), test_design.SCREEN)
        self.assertEqual(json.loads((package / "motion.json").read_text()), test_design.MOTION)
        config = json.loads((package / "config.json").read_text())
        self.assertEqual(config["screens"], {"ledger": {"path": "/ledger", "mock": "mocks/ledger.html",
                                                        "threshold": 0.05}})
        contract = json.loads((self.root / "plan" / "contract.json").read_text())
        gates = {item["id"]: item for item in contract["checks"] if item["id"].startswith("DESIGN_")}
        self.assertEqual(list(gates), ["DESIGN_TOKENS", "DESIGN_ANTIPATTERNS", "DESIGN_A11Y", "DESIGN_MOTION",
                                       "DESIGN_FIDELITY", "DESIGN_STORIES"])
        self.assertEqual(gates["DESIGN_A11Y"]["command"], ["node", ".vesper-design/gate.ts", "a11y"])
        self.assertEqual(gates["DESIGN_A11Y"]["overlay"], {"from": "design-gates", "to": ".vesper-design"})
        self.assertEqual(contract["jobs"][0]["checks"], ["G", *gates])
        brief = (bin_dir / "brief.md").read_text()
        for words in ("checks/design-gates/config.json", "DESIGN_FIDELITY", "an input without a label"):
            self.assertIn(words, brief)
        # QA's config survives a second draft; the gates, rules and mocks are refreshed.
        config["serve"] = "dist"
        (package / "config.json").write_text(json.dumps(config))
        (package / "gate.ts").write_text("changed")
        again = qa.draft_checks(self.runner, self.brain(), None, True, timeout=60)
        self.assertEqual(json.loads((package / "config.json").read_text())["serve"], "dist")
        self.assertEqual((package / "gate.ts").read_text(), (design.GATES / "gate.ts").read_text())
        self.assertNotIn("plan/contract.json", again["changed"])
        contract = json.loads((self.root / "plan" / "contract.json").read_text())
        self.assertEqual(len([item for item in contract["checks"] if item["id"].startswith("DESIGN_")]), 6)

    def test_a_frontend_job_outside_a_build_or_design_run_gets_no_design_gates(self):
        # A feature, bug or frontend run has no approved screens to compare with (review finding on PR #90).
        for path in (self.root / ".vesper.json", self.root / "plan/intake.json"):
            value = json.loads(path.read_text())
            value.get("intake", value)["mode"] = "feature"
            path.write_text(json.dumps(value))
        bin_dir = self.stand_in()
        qa.draft_checks(self.runner, self.brain(), None, True, timeout=60)
        self.assertFalse((self.root / "checks" / design.GATE_FOLDER).exists())
        self.assertNotIn("DESIGN_", (self.root / "plan" / "contract.json").read_text())
        self.assertNotIn("design-gates", (bin_dir / "brief.md").read_text())

    def test_a_run_without_a_frontend_job_gets_no_design_gates(self):
        contract = json.loads((self.root / "plan" / "contract.json").read_text())
        contract["jobs"][0]["role"] = "backend"
        (self.root / "plan" / "contract.json").write_text(json.dumps(contract))
        bin_dir = self.stand_in()
        qa.draft_checks(self.runner, self.brain(), None, True, timeout=60)
        self.assertFalse((self.root / "checks" / design.GATE_FOLDER).exists())
        self.assertNotIn("DESIGN_", (self.root / "plan" / "contract.json").read_text())
        self.assertNotIn("design-gates", (bin_dir / "brief.md").read_text())


# A stand-in `claude` CLI. As a worker it writes server.py. As a reviewer it records which review
# it is (the design lens, one of the four code lenses or a combined one) and what it was shown; the
# designer blocks when a marker file sits beside it, and otherwise approves with one advisory.
DESIGN_STAND_IN = r'''
import json, sys
from pathlib import Path
HERE = Path(sys.argv[0]).parent
prompt = sys.stdin.read()
if not Path('review.json').is_file():
    Path('server.py').write_text('VERSION = 2\n')
    print(json.dumps({'type': 'result', 'result': 'Wrote server.py [verified: gate passed].'}))
    raise SystemExit(0)
packet = json.loads(Path('review.json').read_text())
lens = next((name for name in ('design', 'correctness', 'security', 'performance', 'readability')
             if f'Lens: {name}' in prompt), 'combined')
with open(HERE / 'lenses.txt', 'a') as seen:
    seen.write(lens + '\n')
findings = []
if lens == 'design':
    (HERE / 'design-prompt.md').write_text(prompt)
    (HERE / 'design-screens.json').write_text(json.dumps(packet.get('design_screens')))
    blocking = (HERE / 'block').exists()
    findings.append({'severity': 'blocking' if blocking else 'advisory', 'category': 'design', 'path': 'server.py',
                     'confidence': 'high', 'evidence': 'The ledger region stacks where the mock shows a table.',
                     'recommendation': 'Lay the ledger out as the mock does.',
                     'repro': 'artifacts/G/home-1280-light-side-by-side.png, data-region ledger' if blocking else ''})
report = {key: packet[key] for key in ('attempt_id', 'base_digest', 'candidate_digest')}
areas = ('requirements', 'correctness', 'scope', 'tests', 'maintainability', 'security', 'design')
report.update(verdict='request_changes' if any(f['severity'] == 'blocking' for f in findings) else 'approve',
              summary=f'{lens} review.', findings=findings, evidence={key: f'{lens}: {key}.' for key in areas})
print(json.dumps({'type': 'result', 'result': json.dumps(report)}))
'''
# The job's gate saves a side-by-side screenshot, as the fidelity gate does.
SCREENSHOT_GATE = ("import os, pathlib\n"
                   "pathlib.Path(os.environ['VESPER_ARTIFACTS'], 'home-1280-light-side-by-side.png')"
                   ".write_bytes(b'\\x89PNG\\r\\n\\x1a\\n')\n")


class DesignReviewTests(test_design.Base):
    """For a frontend job the designer reviews after the gates and before the code reviewer, and a
    design blocker returns the job (P4-T3)."""

    def stand_in(self, block=False):
        bin_dir = Path(self.temp.name) / "bin"
        bin_dir.mkdir(exist_ok=True)
        exe = bin_dir / "claude"
        exe.write_text(f"#!{sys.executable}\n" + DESIGN_STAND_IN)
        exe.chmod(0o700)
        if block:
            (bin_dir / "block").write_text("")
        patcher = mock.patch.dict(os.environ, {"PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]})
        patcher.start()
        self.addCleanup(patcher.stop)
        return bin_dir

    def run_job(self, block=False, settings=None):
        bin_dir = self.stand_in(block)
        test_design.write_design(self.root)
        (self.root / "checks" / "gate.py").write_text(SCREENSHOT_GATE)
        contract = json.loads((self.root / "plan" / "contract.json").read_text())
        contract["jobs"][0]["max_attempts"] = 1
        (self.root / "plan" / "contract.json").write_text(json.dumps(contract))
        self.approve()
        self.runner.run(Selection(worker="claude-code", settings=settings or {}), trust_host=True, reserve=0)
        return bin_dir, self.runner.state()["attempts"][-1]

    def test_a_design_blocker_returns_the_job_before_the_code_reviewer_runs(self):
        bin_dir, attempt = self.run_job(block=True)
        self.assertEqual((bin_dir / "lenses.txt").read_text().split(), ["design"])
        self.assertEqual(attempt["outcome"], "rejected")
        self.assertEqual(attempt["failure_kind"], "review")
        review = attempt["review"]
        self.assertEqual(review["verdict"], "request_changes")
        self.assertEqual(review["design"]["verdict"], "request_changes")
        self.assertNotIn("lenses", review)
        [blocker] = review["findings"]
        self.assertEqual((blocker["category"], blocker["lenses"]), ("design", ["design"]))
        self.assertIn("Lay the ledger out as the mock does", attempt["reason"])
        # No code review ran, so there is nothing to say about what one covered (P5-T28).
        self.assertTrue(review["sources"])
        self.assertNotIn("warnings", attempt)

    def test_an_approving_design_review_comes_first_and_its_findings_join_the_code_review(self):
        bin_dir, attempt = self.run_job()
        self.assertEqual((bin_dir / "lenses.txt").read_text().split(), ["design", *review_gate.LENSES])
        self.assertEqual(attempt["outcome"], "accepted")
        review = attempt["review"]
        self.assertEqual(review["design"]["verdict"], "approve")
        self.assertEqual(review["evidence"]["design"], "design: design.")
        self.assertIn("[design] design review.", review["summary"])
        [advisory] = [item for item in review["findings"] if item.get("lenses") == ["design"]]
        self.assertEqual((advisory["severity"], advisory["category"]), ("advisory", "design"))
        self.assertEqual(json.loads((bin_dir / "design-screens.json").read_text()),
                         ["artifacts/G/home-1280-light-side-by-side.png"])
        prompt = (bin_dir / "design-prompt.md").read_text()
        for words in ("# Product designer", "Lens: design", "side-by-side", "data-region",
                      "AP-14 Announcement pill", "the design rule replaces the blocking rule"):
            self.assertIn(words, prompt)

    def test_the_design_review_runs_on_the_designer_brain_else_the_reviewer_brain(self):
        # Owner, 5 Dec 2026 (after PR #90): roles.designer drives the designer's review.
        settings = {"roles.designer": "looks", "brains.looks.use": "claude-code", "brains.looks.model": "opus-test"}
        _, attempt = self.run_job(settings=settings)
        review = attempt["review"]
        self.assertEqual((review["design"]["provider"], review["design"]["model"]), ("looks", "opus-test"))
        self.assertEqual(review["provider"], "claude-code")

    def test_without_a_designer_brain_the_reviewer_brain_reviews_the_design(self):
        _, attempt = self.run_job()
        self.assertEqual(attempt["review"]["design"]["provider"], "claude-code")

    def test_the_plan_sheet_names_the_design_review_brain(self):
        from builder.brains import resolve
        test_design.write_design(self.root)
        brains = {"frontend": resolve("claude-code", {}), "reviewer": resolve("codex", {}),
                  "design-review": resolve("claude-code", {})}
        with mock.patch("builder.sheets.job_brains", return_value=brains.get):
            sheet = self.runner.review_sheet()
        self.assertIn("  Reviews: brain: codex", sheet)
        self.assertIn("  Design review: brain: claude-code", sheet)
        contract = json.loads((self.root / "plan" / "contract.json").read_text())
        contract["jobs"][0]["role"] = "backend"
        self.assertNotIn("Design review:", self.sheet_for(contract, brains))

    def sheet_for(self, contract, brains):
        from builder.contracts import review_bundle
        from builder.sheets import plan_sheet
        bundle = review_bundle(self.root)[1]
        bundle["team"] = freeze_team(contract)
        with mock.patch("builder.sheets.job_brains", return_value=brains.get):
            return plan_sheet(self.root, contract, bundle, "digest", Path(self.temp.name) / "store").full

    def test_the_designer_is_frozen_only_for_a_run_with_a_frontend_job(self):
        test_design.write_design(self.root)
        frozen = self.runner.review()["files"]["team"]["designer"]
        self.assertEqual(frozen, profile("designer"))
        contract = json.loads((self.root / "plan" / "contract.json").read_text())
        contract["jobs"][0]["role"] = "backend"
        self.assertNotIn("designer", freeze_team(contract))


class SelectionTests(unittest.TestCase):
    def test_the_designer_brain_is_roles_designer_else_the_fallback(self):
        mapped = Selection(settings={"roles.designer": "codex"}).designer(lambda: None)
        self.assertEqual(mapped.name, "codex")
        self.assertEqual(Selection(settings={}).designer(lambda: "reviewer brain"), "reviewer brain")


class EstimateTests(unittest.TestCase):
    def test_a_frontend_job_with_design_review_counts_the_designers_review(self):
        contract = {"jobs": [{"id": "J", "role": "frontend", "max_attempts": 2}]}
        bundle = {"team": {"designer": {}}, "design_review": True, "planning": {"depth": "focused"},
                  "plan_critique": True}
        calls = lambda bundle: estimate(contract, bundle, [], brains=lambda role: None)["calls"]
        self.assertEqual(calls(bundle), [3, 6])  # worker, the designer's review and one code review
        self.assertEqual(calls({**bundle, "design_review": False}), [2, 4])

    def test_the_reserve_guard_counts_the_designers_review_on_its_own_brain(self):
        from builder.brains import resolve
        from builder.usage import attempt_calls
        bundle = {"team": {"designer": {}}, "design_review": True, "planning": {"depth": "full"}}
        brains = {"frontend": resolve("claude-code", {}), "reviewer": resolve("claude-code", {}),
                  "design-review": resolve("codex", {})}
        calls = attempt_calls(bundle, {"id": "J", "role": "frontend"}, brains.get)
        self.assertEqual([(kind, brain.name, count) for kind, brain, count in calls],
                         [("worker", "claude-code", 1), ("reviewer", "claude-code", 4), ("reviewer", "codex", 1)])

    def test_the_designers_review_is_charged_to_the_designer_brain(self):
        from builder.brains import resolve
        contract = {"jobs": [{"id": "J", "role": "frontend", "max_attempts": 1}]}
        bundle = {"team": {"designer": {}}, "design_review": True, "planning": {"depth": "focused"},
                  "plan_critique": True}
        brains = {"frontend": resolve("claude-code", {}), "reviewer": resolve("claude-code", {}),
                  "design-review": resolve("codex", {})}
        accounts = estimate(contract, bundle, [], brains=brains.get)["accounts"]
        self.assertEqual({name: entry["calls"] for name, entry in accounts.items()},
                         {"claude": [2, 2], "chatgpt": [1, 1]})


if __name__ == "__main__":
    unittest.main()
