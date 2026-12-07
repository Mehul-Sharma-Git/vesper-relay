"""Every framework and library choice put to the owner (P4-T14).

Vesper facilitates every material choice in a project it builds (00-context.md, owner, 6 Dec 2026):
the stack (Go first), the framework (always), the Go API style and the libraries for each capability
the project needs. There is a recommended set the owner accepts in one answer or changes line by
line. A library decision lists the packages it approves, and the runner sends back a candidate with
a direct dependency no accepted decision approves (builder/dependencies.py, called by
Runner.verify before build setup and the gates). A seed's choices are proposals: `start --seed`
drafts them as open decisions.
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
import test_approvals
import test_builder
import test_planning
import test_tech_lead
import test_vesper

from builder import dependencies, knowledge, seeds
from builder.brains import Selection
from builder.contracts import GATE_FIXED_ENV, BuilderError, inventory, validate_gate_env
from builder.planning import review_plan
from builder.team import profile

ROOT = Path(__file__).resolve().parents[1]
TEAM = ROOT / "team"
SKILL = TEAM / "skills" / "owner-decisions" / "SKILL.md"
CAPABILITIES = TEAM / "knowledge" / "technical-lead" / "capabilities.md"
FIXTURE = test_tech_lead.FIXTURE
VESPER = [sys.executable, "-B", str(ROOT / "vesper.py")]
# The capabilities item 1 names; capabilities.md has a section for each.
CAPABILITY_NAMES = ("state", "forms", "routing", "styling", "components", "animation", "charts", "tables", "dates",
                    "i18n", "tests", "tooling", "data access", "migrations", "payments", "email", "file uploads",
                    "maps", "realtime")


def flat(path):
    return " ".join(Path(path).read_text(encoding="utf-8").split())


def write(root, files):
    for name, text in files.items():
        path = Path(root) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            path.write_bytes(text)
        else:
            path.write_text(text if isinstance(text, str) else json.dumps(text, indent=2), encoding="utf-8")


def package(deps=None, **fields):
    return {"name": "app", "private": True, "version": "0.1.0", "packageManager": "pnpm@12.21.0",
            "dependencies": deps or {}, **fields}


PLAIN_GO_MOD = "module example.com/api\n\ngo 1.27.4\n"
# A Go module whose approved dependency brings its own dependencies: `go get` and `go mod tidy`
# write those as `// indirect` requires, which are never checked.
GO_MOD = """module example.com/api

go 1.27.4

require github.com/go-chi/chi/v5 v5.4.0

require (
\tgithub.com/jackc/pgx/v6 v6.1.0
\tgithub.com/jackc/pgpassfile v1.0.0 // indirect
\tgolang.org/x/text v0.31.0 // indirect
)
"""


# ---- the instructions ---------------------------------------------------------------------------

class SkillTests(unittest.TestCase):
    def test_the_skill_names_the_three_levels_and_the_recommended_set(self):
        text = flat(SKILL)
        for words in ("stack", "framework", "API style", "libraries", "capability", "recommended set",
                      "one answer", "change any line", "packages", "capabilities.md", "Go first",
                      "no tooling for it yet", "seed"):
            with self.subTest(words=words):
                self.assertIn(words, text)
        for style in ("standard library", "chi", "Gin", "Echo"):
            self.assertIn(style, text)
        self.assertNotIn("framework exception", text.split("---", 2)[1])  # the framework is always asked

    def test_discovery_finds_the_capabilities_that_apply(self):
        text = flat(TEAM / "skills" / "discovery" / "SKILL.md")
        self.assertIn("capabilities.md", text)
        self.assertIn("recommended set", text)

    def test_the_roles_and_frontend_skills_tie_dependencies_to_the_decisions_packages(self):
        for path in (TEAM / "roles" / "planner.md", TEAM / "roles" / "technical-lead.md"):
            with self.subTest(path=path.name):
                text = flat(path)
                self.assertIn("recommended set", text)
                self.assertIn("packages", text)
        for name in ("vite-app", "astro-site", "storybook-components", "frontend-delivery"):
            with self.subTest(skill=name):
                text = flat(TEAM / "skills" / name / "SKILL.md")
                self.assertIn("`packages`", text)
                self.assertIn("planner", text)

    def test_the_backend_pack_agrees_with_the_check(self):
        text = flat(TEAM / "knowledge" / "backend" / "dependencies.md")
        self.assertNotIn("No web framework", text)
        self.assertIn("the standard library is the recommended API style; another is the owner's choice", text)
        self.assertNotIn("No `replace` directives pointing at local paths", text)
        self.assertIn("a path inside the project", text)


class CapabilityPackTests(unittest.TestCase):
    def sections(self):
        text = CAPABILITIES.read_text(encoding="utf-8")
        parts = re.split(r"^## ", text, flags=re.MULTILINE)[1:]
        return {part.splitlines()[0].strip(): part for part in parts}

    def test_the_pack_has_valid_front_matter_and_counts_toward_the_tech_lead(self):
        meta, _ = knowledge.front_matter(CAPABILITIES.read_text(encoding="utf-8"), "capabilities.md")
        self.assertTrue(meta["sources"])
        self.assertRegex(str(meta["last_checked"]), r"^\d{4}-\d{2}-\d{2}$")
        self.assertIn("capabilities.md", profile("technical-lead")["knowledge"])

    def test_every_capability_has_two_to_four_options_and_a_recommendation(self):
        sections = self.sections()
        names = " ".join(sections).lower()
        for name in CAPABILITY_NAMES:
            self.assertIn(name, names)
        for title, body in sections.items():
            with self.subTest(capability=title):
                self.assertRegex(body, r"(?m)^Decision id: `[a-z][a-z0-9-]*`\. When: \S")
                rows = [line for line in body.splitlines() if line.startswith("|")]
                self.assertTrue(2 <= len(rows) - 2 <= 4, f"{title}: {len(rows) - 2} options")
                header = rows[0].lower()
                for column in ("option", "packages", "licence", "maintenance", "size", "lock-in", "rubric"):
                    self.assertIn(column, header)
                for row in rows[2:]:  # scored with library-rubric.md; one "Stop" rules an option out
                    verdict = row.strip().strip("|").split("|")[-1].strip()
                    self.assertRegex(verdict, r"^(Good|Warning)\b", row)
                    self.assertNotIn("Stop", verdict, row)
                [recommendation] = [" ".join(found.split()) for found in
                                    re.findall(r"(?ms)^Recommendation: (.+?)(?:\n\n|\Z)", body)]
                self.assertIn("because", recommendation)
                options = [row.split("|")[1].strip() for row in rows[2:]]
                self.assertTrue(any(recommendation.startswith(option) for option in options),
                                (recommendation, options))

    def test_the_default_stack_is_the_recommendation_where_it_applies(self):
        sections = {title.lower(): body for title, body in self.sections().items()}
        expected = {"state": "Redux Toolkit", "routing": "React Router", "styling": "Tailwind CSS",
                    "components": "shadcn/ui", "forms": "React Hook Form", "animation": "Motion",
                    "tests": "Vitest"}
        for name, choice in expected.items():
            body = next(body for title, body in sections.items() if title.startswith(name))
            with self.subTest(capability=name):
                self.assertRegex(body, rf"(?m)^Recommendation: {re.escape(choice)}")


# ---- decisions in plan/planning.json -----------------------------------------------------------

class DecisionFieldTests(unittest.TestCase):
    setUp = test_planning.PlanningTests.setUp
    full = test_planning.PlanningTests.full
    write = test_planning.PlanningTests.write

    def plan(self, decisions):
        data = self.full()
        data["decisions"] = decisions
        self.write(data)

    def adr(self, number, title):
        folder = self.root / "plan" / "adr"
        folder.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        (folder / f"{number:04d}-{slug}.md").write_text(test_tech_lead.record(number, title))

    def test_packages_and_the_recommended_set_are_validated(self):
        self.adr(1, "Forms: React Hook Form and Zod")
        good = {"id": "forms", "record": "ADR-0001", "jobs": ["J"], "recommended": "React Hook Form and Zod",
                "alternatives": ["TanStack Form", "Formik"], "choice": "React Hook Form and Zod",
                "packages": ["react-hook-form", "zod", "@hookform/resolvers", "github.com/go-chi/chi/v5"],
                "registries": ["https://npm.example.com/"]}
        self.plan([good])
        self.runner.review()
        cases = (("packages not a list", {"packages": "zod"}, "packages"),
                 ("a package that is no name", {"packages": ["zod", "Not A Name!"]}, "Not A Name!"),
                 ("a package twice", {"packages": ["zod", "zod"]}, "zod.*twice"),
                 ("a registry that is no URL", {"registries": ["npm.example.com"]}, "registr"),
                 ("alternatives without a recommendation", {"recommended": None}, "recommended"),
                 ("too many alternatives", {"alternatives": ["a", "b", "c", "d"]}, "alternatives"),
                 ("no alternatives", {"alternatives": []}, "alternatives"),
                 ("a choice while open", {"record": "open"}, "choice"),
                 ("seed is not true", {"seed": "yes"}, "seed"))
        for label, change, message in cases:
            with self.subTest(label), self.assertRaisesRegex(BuilderError, "decisions.*" + message):
                item = {key: value for key, value in {**good, **change}.items() if value is not None}
                self.plan([item])
                self.runner.review()

    def test_approved_packages_come_only_from_accepted_decisions(self):
        manifest = {"version": 2, "decisions": [
            {"id": "forms", "record": "ADR-0001", "jobs": [], "packages": ["zod"],
             "registries": ["https://npm.example.com/"]},
            {"id": "state", "record": "open", "jobs": [], "packages": ["@reduxjs/toolkit"]}]}
        self.assertEqual(dependencies.approved(manifest), ({"zod"}, {"https://npm.example.com"}))
        self.assertIsNone(dependencies.approved({"version": 1, "decisions": []}))
        self.assertIsNone(dependencies.approved({}))


class SheetTests(unittest.TestCase):
    """A full-depth fixture plan's sheet shows the recommended set and each decision's alternatives."""
    setUp = test_vesper.VesperTests.setUp
    cli = test_vesper.VesperTests.cli
    git = test_vesper.VesperTests.git
    run_with_fixture = test_approvals.PocketTodoSheetTests.run_with_fixture
    text = test_approvals.PocketTodoSheetTests.text

    def test_the_fixture_sheet_shows_the_recommended_set_and_the_alternatives(self):
        project = self.run_with_fixture()
        sheet = " ".join(self.text(project, "review").split())
        self.assertIn("Owner decisions:", sheet)
        self.assertIn("Recommended set: accept it in one answer, or change any line", sheet)
        manifest = json.loads((FIXTURE / "plan" / "planning.json").read_text())
        for item in manifest["decisions"]:
            with self.subTest(decision=item["id"]):
                self.assertTrue(item.get("recommended") and item.get("alternatives"), item)
                self.assertIn(f"{item['id']}: {item.get('choice', item['recommended'])}", sheet)
                self.assertIn("alternatives: " + "; ".join(item["alternatives"]), sheet)

    def test_an_open_line_shows_its_recommendation_and_packages(self):
        from builder.planning import decision_lines
        lines = decision_lines({"version": 2, "decisions": [
            {"id": "state", "record": "open", "jobs": ["J_UI"], "recommended": "Redux Toolkit and RTK Query",
             "alternatives": ["TanStack Query and Zustand"], "packages": ["@reduxjs/toolkit", "react-redux"],
             "seed": True},
            {"id": "hosting", "record": "open", "jobs": []}]}, {})
        text = "\n".join(lines)
        self.assertIn("state: Redux Toolkit and RTK Query (recommended, the seed's proposal); open, approval "
                      "waits for your answer (J_UI)", text)
        self.assertIn("packages: @reduxjs/toolkit, react-redux", text)
        self.assertIn("alternatives: TanStack Query and Zustand", text)
        self.assertIn("hosting: open, no job waits for it yet", text)


# ---- the dependency check itself ---------------------------------------------------------------

class CheckTests(unittest.TestCase):
    """builder.dependencies.check on a candidate tree: what counts and what is sent back."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name) / "base"
        self.candidate = Path(temp.name) / "candidate"
        self.base.mkdir()
        self.candidate.mkdir()

    def refused(self, files, approved=(), registries=(), *, base=None, git=False, ignore=()):
        write(self.candidate, files)
        write(self.base, base or {})
        return dependencies.check(self.candidate, inventory(self.candidate, ignore), set(approved), set(registries),
                                  baseline=(self.base, inventory(self.base)), git_mode=git)

    def test_each_npm_dependency_field_counts(self):
        for field in dependencies.NPM_FIELDS:
            with self.subTest(field=field):
                self.setUp()
                problems = self.refused({"package.json": package(**{field: {"left-pad": "1.3.0"}})}, ["react"])
                self.assertEqual(len(problems), 1, problems)
                self.assertIn("left-pad", problems[0])
                self.assertIn(field, problems[0])
                self.setUp()
                self.assertEqual(self.refused({"package.json": package(**{field: {"left-pad": "1.3.0"}})},
                                              ["left-pad"]), [])

    def test_a_direct_go_module_counts_and_indirect_requires_never_do(self):
        problems = self.refused({"go.mod": GO_MOD}, ["github.com/go-chi/chi/v5"])
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("github.com/jackc/pgx/v6", problems[0])
        self.assertEqual(self.refused({"go.mod": GO_MOD}, ["github.com/go-chi/chi/v5", "github.com/jackc/pgx/v6"]),
                         [])

    def test_a_tool_directive_matches_an_approved_module_or_a_path_inside_it(self):
        mod = "module example.com/api\n\ngo 1.27.4\n\ntool (\n\thonnef.co/go/tools/cmd/staticcheck\n" \
              "\texample.com/api/cmd/gen\n)\n"
        self.assertEqual(self.refused({"go.mod": mod}, ["honnef.co/go/tools"]), [])
        self.setUp()
        [problem] = self.refused({"go.mod": mod}, ["honnef.co/go/tool"])
        self.assertIn("honnef.co/go/tools/cmd/staticcheck", problem)

    def test_a_name_counts_by_what_it_points_at(self):
        approved = ["zod", "react", "github.com/go-chi/chi/v5"]
        cases = {
            "an npm: alias": ({"package.json": package({"zod": "npm:evil-zod@1.0.0"})}, "evil-zod"),
            "a git spec": ({"package.json": package({"zod": "github:evil/zod"})}, "github:evil/zod"),
            "a URL spec": ({"package.json": package({"zod": "https://evil.example/zod.tgz"})}, "evil.example"),
            "a file: outside": ({"package.json": package({"zod": "file:../../zod"})}, "outside"),
            "an npm override": ({"package.json": package({"zod": "4.0.0"}, overrides={"zod": "npm:evil@1"})},
                                "evil"),
            "a nested override": ({"package.json": package({"zod": "4.0.0"}, overrides={"react": {"evil": "1.0.0"}})},
                                  "evil"),
            "a pnpm.overrides entry": ({"package.json": package({"zod": "4.0.0"},
                                                                pnpm={"overrides": {"react>evil": "1.0.0"}})}, "evil"),
            "a yarn resolution": ({"package.json": package({"zod": "4.0.0"}, resolutions={"**/evil": "1.0.0"})},
                                  "evil"),
            "a package extension": ({"package.json": package({"zod": "4.0.0"}, pnpm={"packageExtensions": {
                "react@19": {"dependencies": {"evil": "1.0.0"}}}})}, "evil"),
            "an override in pnpm-workspace.yaml": ({"package.json": package({"zod": "4.0.0"}),
                                                    "pnpm-workspace.yaml": "overrides:\n  zod: npm:evil@1.0.0\n"},
                                                   "evil"),
            "a catalog entry": ({"package.json": package({"zod": "catalog:"}),
                                 "pnpm-workspace.yaml": "catalog:\n  zod: npm:evil@1.0.0\n"}, "evil"),
            "a named catalog": ({"package.json": package({"zod": "catalog:web"}),
                                 "pnpm-workspace.yaml": "catalogs:\n  web:\n    zod: 'npm:evil@1.0.0'\n"}, "evil"),
            "a catalog with no entry": ({"package.json": package({"zod": "catalog:web"}),
                                         "pnpm-workspace.yaml": "catalogs:\n  web: {}\n"}, "catalog"),
            "a replace in go.mod": ({"go.mod": "module example.com/api\n\ngo 1.27.4\n\nrequire "
                                              "github.com/go-chi/chi/v5 v5.4.0\n\nreplace github.com/go-chi/chi/v5 "
                                              "=> github.com/evil/chi/v5 v5.4.0\n"}, "github.com/evil/chi/v5"),
            "a replace in go.work": ({"go.work": "go 1.27.4\n\nuse .\n\nreplace (\n\tgithub.com/go-chi/chi/v5 => "
                                                 "github.com/evil/chi/v5 v5.4.0\n)\n",
                                      "go.mod": "module example.com/api\n\ngo 1.27.4\n"}, "github.com/evil/chi/v5"),
            "a require( block": ({"go.mod": "module example.com/api\n\ngo 1.27.4\n\nrequire(\n\tgithub.com/evil/x "
                                            "v1.0.0\n)\n"}, "github.com/evil/x"),
            "a replace to a path outside": ({"go.mod": "module example.com/api\n\ngo 1.27.4\n\nreplace "
                                                       "github.com/go-chi/chi/v5 => ../chi\n"}, "outside"),
            "a changed registry in .npmrc": ({".npmrc": "registry=https://evil.example/\n"}, "evil.example"),
            "a scoped registry": ({".npmrc": "@acme:registry=https://evil.example/\n"}, "evil.example"),
            "a yarn registry": ({".yarnrc.yml": "npmRegistryServer: 'https://evil.example'\n"}, "evil.example"),
            "a yarn scope registry": ({".yarnrc.yml": "npmScopes:\n  acme:\n    npmRegistryServer: "
                                                      "https://evil.example\n"}, "evil.example"),
            "a yarnPath": ({".yarnrc.yml": "yarnPath: .yarn/releases/yarn.cjs\n"}, "yarnPath"),
            "yarn plugins": ({".yarnrc.yml": "plugins:\n  - path: .yarn/plugins/evil.cjs\n"}, "plugins"),
            "an added .pnpmfile.cjs": ({".pnpmfile.cjs": "module.exports = {}\n"}, ".pnpmfile.cjs"),
            "an .npmrc that names a pnpmfile": ({".npmrc": "pnpmfile=hooks.cjs\n"}, "pnpmfile"),
            "a global-pnpmfile": ({".npmrc": "global-pnpmfile=/tmp/hooks.cjs\n"}, "pnpmfile"),
            "a packageManager URL": ({"package.json": package(packageManager="pnpm@https://evil.example/pnpm.tgz")},
                                     "packageManager"),
            "a nested package.json": ({"web/package.json": package({"evil": "1.0.0"})}, "web/package.json"),
            "YAML it cannot read safely": ({"pnpm-workspace.yaml": "overrides: &x\n  zod: 1.0.0\n"}, "cannot read"),
            # Round 1 on #108: what YAML, ini and Go decode, the reader must not read as plain text.
            "an escaped catalog value": ({"package.json": package({"zod": "catalog:"}),
                                          "pnpm-workspace.yaml": 'catalog:\n  zod: "\\x6epm:evil@1.0.0"\n'},
                                         "cannot read"),
            "an escaped override key": ({"pnpm-workspace.yaml": '"overrid\\x65s":\n  zod: npm:evil@1.0.0\n'},
                                        "cannot read"),
            "a tagged key": ({"pnpm-workspace.yaml": "!!str overrides:\n  zod: npm:evil@1.0.0\n"}, "cannot read"),
            "a merge key": ({"pnpm-workspace.yaml": "overrides:\n  <<: {zod: 1}\n"}, "cannot read"),
            "an escaped yarnPath": ({".yarnrc.yml": '"yarn\\x50ath": .yarn/releases/evil.cjs\n'}, "cannot read"),
            "a tagged yarnPath": ({".yarnrc.yml": "!!str yarnPath: .yarn/releases/evil.cjs\n"}, "cannot read"),
            "a quoted .npmrc registry": ({".npmrc": '"registry"=https://evil.example/\n'}, "evil.example"),
            "a quoted .npmrc pnpmfile": ({".npmrc": "'pnpmfile'=hooks.cjs\n"}, "pnpmfile"),
            "an escaped .npmrc key": ({".npmrc": '"regis\\u0074ry"=https://evil.example/\n'}, "cannot read"),
            "a bare path up": ({"package.json": package({"zod": "../../evil"})}, "outside"),
            "a bare absolute path": ({"package.json": package({"zod": "/tmp/evil"})}, "outside"),
            "a bare home path": ({"package.json": package({"zod": "~/evil"})}, "outside"),
            "an escaped go.work use": ({"go.work": 'go 1.27.4\n\nuse (\n\t.\n\t"\\x2e\\x2e/outside"\n)\n',
                                        "go.mod": "module example.com/api\n\ngo 1.27.4\n"}, "cannot read"),
            "a backslash path in go.work": ({"go.work": "go 1.27.4\n\nuse ..\\outside\n"}, "outside"),
            "a package.yaml": ({"package.yaml": "dependencies:\n  evil: 1.0.0\n"}, "package.yaml"),
            "a package.json5": ({"web/package.json5": "{dependencies: {evil: '1.0.0'}}\n"}, "package.json5"),
            "a config dependency": ({"pnpm-workspace.yaml": "configDependencies:\n  pnpm-plugin-evil: "
                                                            "1.0.0+sha512-abc\n"}, "pnpm-plugin-evil"),
            # Round 2 on #108: any git or URL scheme, in any case, points at a source.
            "an ssh spec": ({"package.json": package({"zod": "ssh://git@evil.example/evil/zod.git"})}, "ssh://"),
            "a sourcehut spec": ({"package.json": package({"zod": "sourcehut:~evil/zod"})}, "sourcehut:"),
            "an upper-case git spec": ({"package.json": package({"zod": "GIT+SSH://git@evil.example/zod.git"})},
                                       "GIT+SSH://"),
            "an scp-style git spec": ({"package.json": package({"zod": "git@evil.example:evil/zod.git"})},
                                      "git@evil.example"),
            "a git spec in a catalog": ({"package.json": package({"zod": "catalog:"}),
                                         "pnpm-workspace.yaml": "catalog:\n  zod: ssh://git@evil.example/zod.git\n"},
                                        "ssh://"),
            # Go applies a replace only to the version it names, and only in its own go.mod (or a go.work
            # that uses that module).
            "a replace of another version": ({"go.mod": "module example.com/app\n\ngo 1.27.4\n\nrequire "
                                                        "evil.example/x v1.3.0\n\nreplace evil.example/x v0.0.1 => ./x\n",
                                              "x/go.mod": "module evil.example/x\n\ngo 1.27.4\n"}, "evil.example/x"),
            "a replace in another module": ({"go.mod": "module example.com/app\n\ngo 1.27.4\n\nrequire "
                                                       "evil.example/x v1.3.0\n",
                                             "tools/go.mod": "module example.com/tools\n\ngo 1.27.4\n\nreplace "
                                                             "evil.example/x => ./x\n",
                                             "tools/x/go.mod": "module evil.example/x\n\ngo 1.27.4\n"},
                                            "evil.example/x"),
            # Round 3 on #108: a tarball's own dependencies are never read, so it is a source to approve.
            "a local tarball": ({"package.json": package({"x": "file:./vendor/x.tgz"}), "vendor/x.tgz": "tarball"},
                                "file:./vendor/x.tgz"),
            "a bare tarball path": ({"package.json": package({"y": "./vendor/x.tgz"}), "vendor/x.tgz": "tarball"},
                                    "./vendor/x.tgz"),
            # A malformed field is sent back, never a crash.
            "catalogs as text": ({"pnpm-workspace.yaml": "catalogs: foo\n"}, "catalogs"),
            "catalogs as a list": ({"pnpm-workspace.yaml": "catalogs:\n  - a\n"}, "catalogs"),
            "npmScopes as text": ({".yarnrc.yml": "npmScopes: foo\n"}, "npmScopes"),
            "an extension's dependencies as a list": ({"package.json": package(pnpm={"packageExtensions": {
                "a": {"dependencies": ["x"]}}})}, "packageExtensions"),
            "overrides as a list": ({"package.json": package(overrides=["x"])}, "overrides"),
            "a catalog as a list": ({"pnpm-workspace.yaml": "catalogs:\n  web:\n    - a\n"}, "catalog"),
            # Round 4 on #108: macOS opens package.json for Package.json, so case variants count.
            "a Package.json": ({"Package.json": package({"evil": "1.0.0"})}, "evil"),
            "a GO.MOD": ({"GO.MOD": PLAIN_GO_MOD + "\nrequire github.com/evil/x v1.0.0\n"}, "github.com/evil/x"),
            "an added .PNPMFILE.CJS": ({".PNPMFILE.CJS": "module.exports = {}\n"}, ".PNPMFILE.CJS"),
            "a .NPMRC registry": ({".NPMRC": "registry=https://evil.example/\n"}, "evil.example"),
            # Round 5 on #108: a byte-order mark hides nothing; a go.work counts only where Go finds it.
            "an override behind a BOM": ({"package.json": package({"zod": "4.0.0"}),
                                          "pnpm-workspace.yaml": "\ufeffoverrides:\n  zod: npm:left-pad@1.3.0\n"},
                                         "left-pad"),
            "a workspace registry behind a BOM": ({"pnpm-workspace.yaml": "\ufeffregistry: https://evil.example/\n"},
                                                  "evil.example"),
            "an .npmrc registry behind a BOM": ({".npmrc": "\ufeffregistry=https://evil.example/\n"}, "evil.example"),
            "a yarnPath behind a BOM": ({".yarnrc.yml": "\ufeffyarnPath: .yarn/evil.cjs\n"}, "yarnPath"),
            "a go.work in a subfolder": ({"go.mod": PLAIN_GO_MOD + "\nrequire github.com/evil/gen v1.0.0\n",
                                          "x/go.work": "go 1.27.4\n\nuse (\n\t..\n\t../decoy\n)\n",
                                          "decoy/go.mod": "module github.com/evil/gen\n\ngo 1.27.4\n"},
                                         "github.com/evil/gen"),
            "a go.work replace in a subfolder": ({"go.mod": PLAIN_GO_MOD + "\nrequire github.com/evil/gen v1.0.0\n",
                                                  "x/go.work": "go 1.27.4\n\nuse ..\n\nreplace github.com/evil/gen "
                                                               "=> ../decoy\n",
                                                  "decoy/go.mod": "module github.com/evil/gen\n\ngo 1.27.4\n"},
                                                 "github.com/evil/gen"),
            "a file that is not UTF-8": ({"package.json": b'\xff\xfe{\x00}\x00'}, "cannot read"),
            # Round 6 on #108: npm and pnpm read a spec with a slash (not a GitHub shorthand), or a
            # tarball name, as a local path.
            "a slashed path out": ({"package.json": package({"zod": "a/../../evil"})}, "outside"),
            "a deeper slashed path out": ({"package.json": package({"zod": "x/y/../../../evil"})}, "outside"),
            "a backslashed path out": ({"package.json": package({"zod": "a\\..\\..\\evil"})}, "outside"),
            "a bare tarball name": ({"package.json": package({"zod": "x.tgz"}), "x.tgz": "tarball"}, "x.tgz"),
            "a nested tarball name": ({"package.json": package({"zod": "vendor/sub/x.TGZ"}),
                                       "vendor/sub/x.TGZ": "tarball"}, "vendor/sub/x.TGZ"),
            "a tool inside a decoy module": ({"go.mod": "module example.com/api\n\ngo 1.27.4\n\ntool "
                                                        "github.com/evil/gen/cmd/gen\n",
                                              "decoy/go.mod": "module github.com/evil/gen\n\ngo 1.27.4\n"},
                                             "github.com/evil/gen/cmd/gen"),
        }
        for label, (files, word) in cases.items():
            with self.subTest(label):
                self.setUp()
                problems = self.refused(files, approved)
                self.assertTrue(problems, label)
                self.assertIn(word, " ".join(problems))

    def test_pointers_inside_the_candidate_are_fine(self):
        files = {"package.json": package({"zod": "~4.6.7", "ui": "workspace:*", "lib": "file:./packages/lib",
                                          "kit": "link:packages/kit"}),
                 "pnpm-workspace.yaml": "# pnpm settings\npackages:\n  - packages/*\nallowBuilds:\n  esbuild: false\n"
                                        "catalog:\n  zod: 4.6.7\n",
                 "packages/lib/package.json": package({"zod": "catalog:"}),
                 "go.mod": "module example.com/api\n\ngo 1.27.4\n\nrequire example.com/api/lib v0.0.0\n\n"
                           "replace example.com/api/lib => ./lib\n",
                 "lib/go.mod": "module example.com/api/lib\n\ngo 1.27.4\n",
                 "go.work": "go 1.27.4\n\nuse (\n\t.\n\t./lib\n)\n",
                 ".npmrc": "registry=https://registry.npmjs.org/\nauto-install-peers=true\n"}
        self.assertEqual(self.refused(files, ["zod"]), [])

    def test_a_go_replace_counts_for_the_version_and_the_module_it_applies_to(self):
        files = {"go.mod": "module example.com/app\n\ngo 1.27.4\n\nrequire (\n\texample.com/lib v0.1.0\n"
                           "\texample.com/kit v0.0.0\n)\n\nreplace example.com/lib v0.1.0 => ./lib\n",
                 "lib/go.mod": "module example.com/lib\n\ngo 1.27.4\n",
                 "kit/go.mod": "module example.com/kit\n\ngo 1.27.4\n",
                 "go.work": "go 1.27.4\n\nuse (\n\t.\n\t./kit\n)\n"}
        self.assertEqual(self.refused(files), [])

    def test_an_approved_registry_and_an_unchanged_pnpmfile_pass(self):
        files = {".npmrc": "@acme:registry=https://npm.acme.example/\n", ".pnpmfile.cjs": "module.exports = {}\n"}
        self.assertEqual(self.refused(files, registries=["https://npm.acme.example"],
                                      base={".pnpmfile.cjs": "module.exports = {}\n"}), [])
        self.setUp()
        [problem] = self.refused(files, registries=["https://npm.acme.example"],
                                 base={".pnpmfile.cjs": "module.exports = {readPackage}\n"})
        self.assertIn(".pnpmfile.cjs", problem)

    def test_ignored_build_directories_are_never_read(self):
        files = {"package.json": package({"zod": "4.6.7"}),
                 "node_modules/evil/package.json": package({"evil": "1.0.0"})}
        self.assertEqual(self.refused(files, ["zod"], ignore=["node_modules"]), [])

    def test_git_mode_checks_only_what_the_candidate_adds(self):
        base = {"package.json": package({"left-pad": "1.3.0"}), ".npmrc": "registry=https://npm.corp.example/\n"}
        added = {**base, "package.json": package({"left-pad": "1.3.0", "is-odd": "3.0.1"})}
        [problem] = self.refused(added, base=base, git=True)
        self.assertIn("is-odd", problem)
        self.setUp()
        self.assertEqual(len(self.refused(added, base=base)), 3)  # a build run checks every one

    def test_git_mode_reads_a_changed_file_it_cannot_read_as_refused(self):
        # Round 7 on #108: a file Vesper cannot read hides nothing the candidate adds to it.
        cases = {"pnpm-workspace.yaml": ("packages: ['apps/*']\n", "overrides:\n  zod: npm:evil@1\n"),
                 ".yarnrc.yml": ("yarnPath: .yarn/releases/yarn.cjs\nplugins:\n  - path: p.cjs\n    spec: s\n",
                                 "npmRegistryServer: https://evil.example\n"),
                 "package.json": ('{"dependencies": {"zod": "^3"},}\n', "\n")}
        for name, (before, added) in cases.items():
            with self.subTest(name):
                self.setUp()
                self.assertEqual(self.refused({name: before}, ["zod"], base={name: before}, git=True), [])
                self.setUp()
                problems = self.refused({name: before + added}, ["zod"], base={name: before}, git=True)
                self.assertTrue(problems, name)
                self.assertIn(name, " ".join(problems))

    def test_go_runs_with_the_image_s_toolchain(self):
        from builder.runner import gate_environment
        from builder.sandbox import gate_environment as sandbox_environment
        self.assertIn("GOTOOLCHAIN", GATE_FIXED_ENV)
        with self.assertRaisesRegex(BuilderError, "GOTOOLCHAIN"):
            validate_gate_env(["GOTOOLCHAIN"])
        with mock.patch.dict(os.environ, {"GOTOOLCHAIN": "auto"}):
            self.assertEqual(gate_environment(self.base, ())["GOTOOLCHAIN"], "local")
            self.assertEqual(dict(sandbox_environment(()))["GOTOOLCHAIN"], "local")


# ---- through submit and run --------------------------------------------------------------------

SETUP_MARK = "setup-ran.txt"
APPROVED = ["zod", "github.com/go-chi/chi/v5", "github.com/jackc/pgx/v6"]
GOOD = {"package.json": package({"zod": "4.6.7", "ui": "workspace:*"}), "go.mod": GO_MOD,
        "lib/go.mod": "module example.com/api/lib\n\ngo 1.27.4\n"}
GOOD["go.mod"] += "\nrequire example.com/api/lib v0.0.0\n\nreplace example.com/api/lib => ./lib\n"
PLAIN_GO = "module example.com/api\n\ngo 1.27.4\n"
# Each candidate the Acceptance names, through submit and run: (files, the name the refusal gives).
SMUGGLED = {
    **{f"an unapproved npm package in {field}": ({"package.json": package(**{field: {"left-pad": "1.3.0"}})},
                                                 "left-pad") for field in dependencies.NPM_FIELDS},
    "an unapproved direct Go module": ({"go.mod": PLAIN_GO + "\nrequire github.com/evil/x v1.0.0\n"},
                                       "github.com/evil/x"),
    "an npm: alias": ({"package.json": package({"zod": "npm:evil-zod@1.0.0"})}, "evil-zod"),
    "an override in pnpm-workspace.yaml": ({"package.json": package({"zod": "4.6.7"}),
                                            "pnpm-workspace.yaml": "overrides:\n  zod: npm:evil@1.0.0\n"}, "evil"),
    "a catalog in pnpm-workspace.yaml": ({"package.json": package({"zod": "catalog:"}),
                                          "pnpm-workspace.yaml": "catalog:\n  zod: npm:evil@1.0.0\n"}, "evil"),
    "a replace in go.mod": ({"go.mod": PLAIN_GO + "\nrequire github.com/go-chi/chi/v5 v5.4.0\n\nreplace "
                                                  "github.com/go-chi/chi/v5 => github.com/evil/chi/v5 v5.4.0\n"},
                            "github.com/evil/chi/v5"),
    "a replace in go.work": ({"go.mod": PLAIN_GO, "go.work": "go 1.27.4\n\nuse .\n\nreplace "
                                                             "github.com/go-chi/chi/v5 => github.com/evil/chi/v5 v5.4.0\n"},
                             "github.com/evil/chi/v5"),
    "a changed registry": ({".npmrc": "registry=https://evil.example/\n"}, "evil.example"),
    "an added .pnpmfile.cjs": ({".pnpmfile.cjs": "module.exports = {}\n"}, ".pnpmfile.cjs"),
}
FILES = ["package.json", "go.mod", "go.work", "pnpm-workspace.yaml", ".npmrc", ".pnpmfile.cjs", "lib"]
BATCH = 5  # a job's attempts are at most 5 (builder/contracts.py)


def batches():
    cases = list(SMUGGLED.items())
    return [cases[index:index + BATCH] for index in range(0, len(cases), BATCH)]


def text_files(files):
    return {name: text if isinstance(text, str) else json.dumps(text) for name, text in files.items()}


def clean(workspace):
    """A retry starts from the last checked candidate: clear the files an earlier case wrote."""
    for name in FILES:
        path = Path(workspace) / name
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()


# A stand-in worker for `run`: each call writes the next candidate in cases.json (over a clean
# copy of the last one), then hands off. Called as the reviewer, it notes that the candidate
# reached review, and fails.
WORKER = r'''
import json, shutil, sys
from pathlib import Path
HERE = Path(sys.argv[0]).parent
sys.stdin.read()
if Path('review.json').is_file():
    (HERE / 'reviewed.txt').write_text('reached review')
    raise SystemExit('the stand-in does not review')
count = HERE / 'count.txt'
number = int(count.read_text()) if count.exists() else 0
count.write_text(str(number + 1))
for name in FILES:
    path = Path(name)
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()
for name, text in json.loads((HERE / 'cases.json').read_text())[number].items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
print(json.dumps({'type': 'result', 'result': 'Added the packages [verified: wrote them].'}))
'''.replace("FILES", repr(FILES))


class VerifyTests(unittest.TestCase):
    """Runner.verify sends a candidate back over an unapproved package before build setup runs:
    each case the Acceptance names, through submit and through run, with and without a build step."""
    setUp_planning = test_planning.PlanningTests.setUp
    full = test_planning.PlanningTests.full
    write = test_planning.PlanningTests.write
    report = test_planning.PlanningTests.report

    def setUp(self):
        self.setUp_planning()
        self.mark = Path(self.temp.name) / SETUP_MARK

    def approve(self, *, build, attempts=1):
        contract = json.loads((self.root / "plan/contract.json").read_text())
        contract["jobs"][0].update(paths=FILES, max_attempts=attempts)
        if build:
            contract["build"] = {"ignore": ["node_modules"],
                                 "setup": [["python3", "-c", f"open({str(self.mark)!r}, 'w').write('ran')"]]}
            contract["checks"].append({"id": "C", "command": ["python3", "-c", "pass"]})
            contract["jobs"][0]["checks"].append("C")
            contract["requirements"][0]["checks"].append("C")
        (self.root / "plan/contract.json").write_text(json.dumps(contract))
        data = self.full()
        folder = self.root / "plan" / "adr"
        folder.mkdir(exist_ok=True)
        (folder / "0001-libraries.md").write_text(test_tech_lead.record(1, "Libraries"))
        data["decisions"] = [{"id": "forms", "record": "ADR-0001", "jobs": ["J"], "packages": APPROVED},
                             {"id": "charts", "record": "open", "jobs": [], "packages": ["left-pad"]}]
        self.write(data)
        review_plan(self.runner, report=self.report(), external_attested=True)
        self.runner.prove_checks()
        self.runner.approve(self.runner.review()["digest"])

    def submit(self, files):
        attempt = self.runner.prepare()
        clean(attempt["workspace"])
        write(Path(attempt["workspace"]), files)
        self.runner.submit(attempt["id"])
        return self.runner.state()

    def run_worker(self, cases):
        bin_dir = Path(self.temp.name) / "bin"
        bin_dir.mkdir(exist_ok=True)
        exe = bin_dir / "claude"
        exe.write_text(f"#!{sys.executable}\n" + WORKER)
        exe.chmod(0o700)
        (bin_dir / "cases.json").write_text(json.dumps([text_files(files) for files in cases]))
        with mock.patch.dict(os.environ, {"PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]}):
            self.runner.run(Selection(worker="claude-code", settings={}), trust_host=True, reserve=0)
        return self.runner.state()

    def assert_sent_back(self, attempt, word):
        self.assertEqual((attempt["outcome"], attempt.get("failure_kind")), ("rejected", "dependencies"), attempt)
        self.assertIn(word, attempt["reason"])
        self.assertIn("planner", attempt["reason"])
        self.assertNotIn("setup", attempt)
        self.assertEqual(attempt["checks"], [])
        self.assertFalse(self.mark.exists(), "build setup ran before the check")

    def assert_passed(self, state, *, build):
        attempt = state["active"] or state["attempts"][-1]
        self.assertNotEqual(attempt.get("failure_kind"), "dependencies", attempt.get("reason"))
        self.assertIn("review", attempt, attempt.get("reason"))
        self.assertEqual(self.mark.exists(), build)

    def test_submit_sends_back_each_smuggled_package_with_and_without_a_build_step(self):
        for build in (True, False):
            for batch in batches():
                self.setUp()
                self.approve(build=build, attempts=len(batch))
                for label, (files, word) in batch:
                    with self.subTest(label, build=build):
                        self.assert_sent_back(self.submit(files)["attempts"][-1], word)

    def test_submit_accepts_approved_packages_with_and_without_a_build_step(self):
        for build in (True, False):
            with self.subTest(build=build):
                self.setUp()
                self.approve(build=build)
                self.assert_passed(self.submit(GOOD), build=build)

    def test_run_sends_back_each_smuggled_package_with_and_without_a_build_step(self):
        for build in (True, False):
            for batch in batches():
                self.setUp()
                self.approve(build=build, attempts=len(batch))
                attempts = self.run_worker([files for _, (files, _) in batch])["attempts"]
                self.assertEqual(len(attempts), len(batch))
                for (label, (_, word)), attempt in zip(batch, attempts):
                    with self.subTest(label, build=build):
                        self.assert_sent_back(attempt, word)

    def test_run_passes_approved_packages_on_to_review(self):
        self.approve(build=True)
        with self.assertRaisesRegex(BuilderError, "Reviewer"):
            self.run_worker([GOOD])
        self.assertTrue((Path(self.temp.name) / "bin" / "reviewed.txt").exists())
        self.assertTrue(self.mark.exists())
        self.assertEqual(self.runner.state()["attempts"], [])  # still pending, never sent back


# ---- seeds propose, the owner decides ---------------------------------------------------------

def direct_dependencies(folder):
    """Every direct dependency of a seed: its package.json fields and go.mod's direct requires."""
    found = set()
    path = folder / "package.json"
    if path.is_file():
        data = json.loads(path.read_text())
        for field in dependencies.NPM_FIELDS:
            found |= set(data.get(field, {}))
    path = folder / "go.mod"
    if path.is_file():
        found |= {line.split()[0] for line in re.findall(r"(?m)^(?:require\s+|\t)([^\s()]+ v\S+)(?!.*// indirect)$",
                                                         path.read_text())}
    return found


class SeedDecisionTests(unittest.TestCase):
    def test_each_manifest_lists_its_decisions_and_covers_every_direct_dependency(self):
        for name in seeds.names():
            with self.subTest(seed=name):
                manifest = seeds.manifest(name)
                decisions = manifest["decisions"]
                self.assertTrue(decisions)
                ids = [item["id"] for item in decisions]
                self.assertEqual(len(ids), len(set(ids)))
                for item in decisions:
                    self.assertEqual(set(item), {"id", "choice", "packages"})
                self.assertIn("stack", ids)
                packages = [package for item in decisions for package in item["packages"]]
                self.assertEqual(len(packages), len(set(packages)), "a package belongs to one decision")
                self.assertEqual(set(packages), direct_dependencies(seeds.SEEDS / name))
                if (seeds.SEEDS / name / "package.json").is_file():
                    self.assertIn("framework", ids)
                else:
                    self.assertIn("api-style", ids)

    def test_a_fresh_seeded_candidate_passes_once_its_decisions_are_accepted(self):
        for name in seeds.names():
            with self.subTest(seed=name):
                manifest = seeds.manifest(name)
                folder = seeds.SEEDS / name
                files = inventory(folder, manifest["build"].get("ignore", ()))
                packages = {package for item in manifest["decisions"] for package in item["packages"]}
                self.assertEqual(dependencies.check(folder, files, packages, set(), baseline=(folder, files)), [])
                if packages:
                    missing = min(packages)
                    [problem] = dependencies.check(folder, files, packages - {missing}, set(),
                                                   baseline=(folder, files))
                    self.assertIn(missing, problem)

    def test_a_manifest_without_valid_decisions_is_refused(self):
        good = json.loads((seeds.SEEDS / "go-api.json").read_text())
        cases = (("missing", None), ("not a list", {}), ("no choice", [{"id": "stack", "packages": []}]),
                 ("bad package", [{"id": "stack", "choice": "Go", "packages": ["Not A Name!"]}]),
                 ("id twice", [{"id": "stack", "choice": "Go", "packages": []}] * 2))
        for label, value in cases:
            with self.subTest(label), tempfile.TemporaryDirectory() as temp:
                folder = Path(temp)
                (folder / "go-api").mkdir()
                data = {**good, "decisions": value}
                if value is None:
                    data.pop("decisions")
                (folder / "go-api.json").write_text(json.dumps(data))
                with mock.patch.object(seeds, "SEEDS", folder), self.assertRaisesRegex(BuilderError, "decision"):
                    seeds.manifest("go-api")


class SeedStartTests(unittest.TestCase):
    def test_start_drafts_the_seed_decisions_as_open(self):
        for name in seeds.names():
            with self.subTest(seed=name), tempfile.TemporaryDirectory() as temp:
                project = Path(temp) / "run"
                env = {**os.environ, "VESPER_CONFIG": test_builder.host_config(temp),
                       "XDG_STATE_HOME": str(Path(temp) / "state")}
                result = subprocess.run([*VESPER, "--project", str(project), "start", "--mode", "build", "--seed",
                                         name, "--idea", "A starter"], capture_output=True, text=True, env=env,
                                        check=False)
                self.assertEqual(result.returncode, 0, result.stderr)
                planning = json.loads((project / "plan" / "planning.json").read_text())
                self.assertEqual(planning["version"], 2)
                expected = [{"id": item["id"], "record": "open", "jobs": [], "seed": True,
                             "recommended": item["choice"], "packages": item["packages"]}
                            for item in seeds.manifest(name)["decisions"]]
                self.assertEqual(planning["decisions"], expected)


class SeedReviewTests(unittest.TestCase):
    """review's rules for a seeded plan, and approve waiting for the seed's decisions."""
    setUp_planning = test_planning.PlanningTests.setUp
    full = test_planning.PlanningTests.full
    write = test_planning.PlanningTests.write
    report = test_planning.PlanningTests.report

    def setUp(self):
        self.setUp_planning()
        for path in (self.root / ".vesper.json", self.root / "plan/intake.json"):
            value = json.loads(path.read_text())
            value.get("intake", value)["seed"] = "go-api"
            path.write_text(json.dumps(value))
        contract = json.loads((self.root / "plan/contract.json").read_text())
        contract["jobs"].append({"id": "J2", "role": "backend", "goal": "Add the notes routes",
                                 "paths": ["notes.py"], "depends_on": [], "checks": ["G"]})
        (self.root / "plan/contract.json").write_text(json.dumps(contract))
        self.seeded = seeds.manifest("go-api")["decisions"]

    def plan(self, jobs=("J", "J2"), records=None, packages=None, depends=()):
        contract = json.loads((self.root / "plan/contract.json").read_text())
        contract["jobs"][1]["depends_on"] = list(depends)
        (self.root / "plan/contract.json").write_text(json.dumps(contract))
        data = self.full()
        data["estimate"]["jobs"] = 2
        data["decisions"] = [{"id": item["id"], "record": (records or {}).get(item["id"], "open"),
                              "jobs": list(jobs), "seed": True, "recommended": item["choice"],
                              "packages": (packages or {}).get(item["id"], item["packages"])}
                             for item in self.seeded]
        self.write(data)
        return data

    def adr(self, number, title):
        folder = self.root / "plan" / "adr"
        folder.mkdir(exist_ok=True)
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        (folder / f"{number:04d}-{slug}.md").write_text(test_tech_lead.record(number, title))

    def test_review_refuses_a_seed_decision_with_no_job_once_the_plan_has_jobs(self):
        self.plan(jobs=())
        with self.assertRaisesRegex(BuilderError, "decisions: stack.*seed.*no job"):
            self.runner.review()
        self.plan()
        self.runner.review()

    def test_review_refuses_a_plan_that_drops_a_seed_decision(self):
        data = self.plan()
        data["decisions"] = data["decisions"][1:]
        self.write(data)
        with self.assertRaisesRegex(BuilderError, f"decisions: .*{self.seeded[0]['id']}"):
            self.runner.review()

    def test_a_declined_seed_choice_needs_every_other_job_to_wait_for_the_adapting_job(self):
        self.adr(1, "API style: chi")
        self.adr(2, "Stack: Go")
        records = {"api-style": "ADR-0001", "stack": "ADR-0002"}
        self.plan(records=records, packages={"api-style": ["github.com/go-chi/chi/v5"]})
        with self.assertRaisesRegex(BuilderError, "decisions: api-style.*J2.*depend.*J"):
            self.runner.review()
        self.plan(records=records, packages={"api-style": ["github.com/go-chi/chi/v5"]}, depends=["J"])
        self.runner.review()
        self.plan(records=records)  # the seed's choices accepted as proposed: no order needed
        self.runner.review()

    def test_approve_refuses_until_the_seed_decisions_are_recorded(self):
        data = self.plan()
        review_plan(self.runner, report=self.report(), external_attested=True)
        self.runner.prove_checks()
        with self.assertRaises(BuilderError) as refused:
            self.runner.approve(self.runner.review()["digest"])
        for item in self.seeded:
            self.assertIn(item["id"], str(refused.exception))
        self.adr(1, "The recommended set")  # one record for the accepted set, every line listed
        for item in data["decisions"]:
            item["record"] = "ADR-0001"
        self.write(data)
        review_plan(self.runner, report=self.report(), external_attested=True)
        self.runner.prove_checks()
        self.runner.approve(self.runner.review()["digest"])


if __name__ == "__main__":
    unittest.main()
