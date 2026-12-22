"""Designer tools and design artifacts (P4-T2).

A build or design run with a frontend job needs the designer's artifacts under plan/design/
(brief, references, two to four directions with wireframe, mock and renders, W3C design tokens,
a component inventory with known sources, a motion spec and hi-fi screens with data-region ids),
and `review` refuses the plan without them. `draft-design` runs the designer as a writer over a
copy of plan/ before approval; each role gets its MCP servers from the personal config, only
inside a sandbox; `vesper render` writes one PNG per width and theme; the sketch kit turns a
small spec into hand-drawn wireframes with a bundled OFL font.
"""
import copy
import importlib.util
import json
import os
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
import test_rc1
import test_sandbox

from builder import design
from builder.brains import ADAPTERS, Brain, Selection, arguments, job
from builder.brains import command as brain_command
from builder.brains.mcp import BUILTIN, Server, servers_for
from builder.config import load_config
from builder.contracts import BuilderError

ROOT = Path(__file__).resolve().parents[1]
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 16

DESIGN = {
    "audience": "Two warehouse operators", "primary_task": "Find a pending shipment",
    "representative_content": "Order 42 and a failed save",
    "chosen": "Ledger", "reason": "Promotes quick comparison",
    "avoid": "Interchangeable dashboard cards", "narrow": "Labeled rows",
    "wide": "A compact table", "focus": "Return to the failed row",
    "motion": "Short fades", "browser_evidence": "Keyboard-only retry at 320px",
    "states": {"error": "Retry next to the affected row"},
    "directions": [
        {"name": "Ledger", "composition": "Grouped rows", "benefit": "Scan", "tradeoff": "Dense"},
        {"name": "Timeline", "composition": "A single ordered timeline", "benefit": "Focus", "tradeoff": "Tall"},
    ],
}
BRIEF = {"adjectives": ["calm", "exact", "warm"],
         "sites_loved": ["https://linear.app", "https://stripe.com/docs"],
         "sites_disliked": ["https://example.com/template"],
         "audience": "Warehouse operators on shared laptops",
         "must_avoid": ["purple gradients", "three identical cards"], "brand_assets": []}
TOKENS = {
    "color": {"$type": "color", "ink": {"$value": "#1d1a17"},
              "accent": {"$value": {"colorSpace": "oklch", "components": [0.62, 0.17, 45]}},
              "text": {"$value": "{color.ink}"}},
    "type": {"family": {"body": {"$type": "fontFamily", "$value": ["Source Serif 4", "serif"]}},
             "body": {"$type": "typography", "$value": {
                 "fontFamily": "{type.family.body}", "fontSize": {"value": 16, "unit": "px"},
                 "fontWeight": 400, "lineHeight": 1.5, "letterSpacing": "0px"}}},
    "spacing": {"$type": "dimension", "2": {"$value": "8px"}, "4": {"$value": "1rem"}},
    "radius": {"$type": "dimension", "sm": {"$value": {"value": 4, "unit": "px"}}},
    "shadow": {"raised": {"$type": "shadow", "$value": {
        "color": "#0000001f", "offsetX": "0px", "offsetY": "1px", "blur": "2px", "spread": "0px"}}},
    "motion": {"duration": {"$type": "duration", "fast": {"$value": "120ms"}},
               "ease": {"$type": "cubicBezier", "out": {"$value": [0.2, 0, 0, 1]}}},
}
COMPONENTS = {"components": {
    "Button": {"source": "shadcn", "variants": ["primary", "ghost"], "sizes": ["sm", "md"],
               "states": ["default", "hover", "focus", "disabled", "loading"]},
    "StockChart": {"source": "bklit", "variants": ["line"], "sizes": ["md"], "states": ["loading", "empty"]},
}}
MOTION = {"interactions": {"dialog-open": {"duration": "{motion.duration.fast}", "easing": "{motion.ease.out}",
                                           "reduced_motion": "Fade only, no movement"}}}
SCREEN = '<!doctype html><main data-region="ledger"><nav data-region="filters"></nav></main>'


def write_design(root, *, skip=(), directions=None):
    """A complete, valid set of design artifacts in root/plan, minus the paths in ``skip``. With
    ``directions`` (the names in an existing plan/design.json) design.json is left as it is."""
    plan = root / "plan"
    if directions is None:
        (plan / "design.json").write_text(json.dumps(DESIGN))
    files = {"design/brief.json": json.dumps(BRIEF), "design/tokens.json": json.dumps(TOKENS),
             "design/components.json": json.dumps(COMPONENTS), "design/motion.json": json.dumps(MOTION),
             "design/screens/ledger.html": SCREEN, "design/references/links.md": "- https://linear.app\n"}
    for name in directions or ("Ledger", "Timeline"):
        files[f"design/directions/{name}/wireframe.html"] = "<!doctype html><p>sketch</p>"
        files[f"design/directions/{name}/mock.html"] = "<!doctype html><p>mock</p>"
        files[f"design/directions/{name}/mock-375-light.png"] = PNG
    for path, text in files.items():
        if any(path == item or path.startswith(item + "/") for item in skip):
            continue
        target = plan / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text if isinstance(text, bytes) else text.encode())


class Base(unittest.TestCase):
    """A build run with one frontend job at skip depth (test_planning's run, in build mode)."""

    def setUp(self):
        test_planning.PlanningTests.setUp(self)
        for path in (self.root / ".vesper.json", self.root / "plan/intake.json"):
            value = json.loads(path.read_text())
            value.get("intake", value)["mode"] = "build"
            path.write_text(json.dumps(value))
        contract = json.loads((self.root / "plan/contract.json").read_text())
        contract["jobs"][0].update(id="J_COMPONENTS", role="frontend")  # components first (P4-T4)
        (self.root / "plan/contract.json").write_text(json.dumps(contract))
        # A new build is full depth: the architecture handoff names the frontend.
        data = test_planning.PlanningTests.full(self)
        data["architecture"]["consumers"] = ["frontend", "qa"]
        data["handoff"]["acknowledged_by"] = ["frontend", "qa"]
        self.write(data)

    write = test_planning.PlanningTests.write
    report = test_planning.PlanningTests.report

    def approve(self):
        from builder.planning import review_plan
        review_plan(self.runner, report=self.report(), external_attested=True)
        self.runner.prove_checks()
        self.runner.approve(self.runner.review()["digest"])

    def refused(self, words):
        with self.assertRaisesRegex(BuilderError, words):
            self.runner.review()

    def edit(self, name, change):
        path = self.root / "plan" / "design" / name
        data = json.loads(path.read_text())
        change(data)
        path.write_text(json.dumps(data))


class ArtifactTests(Base):
    def test_a_frontend_build_without_the_artifacts_is_refused(self):
        (self.root / "plan" / "design.json").write_text(json.dumps(DESIGN))
        self.refused(r"plan/design/brief\.json")

    def test_a_complete_set_passes_review(self):
        write_design(self.root)
        self.assertTrue(self.runner.review()["digest"])

    def test_each_required_artifact_is_named_when_missing(self):
        for missing, words in (("design/brief.json", r"brief\.json"), ("design/references", "references/"),
                               ("design/tokens.json", r"tokens\.json"), ("design/components.json", r"components\.json"),
                               ("design/motion.json", r"motion\.json"), ("design/screens", "screens/"),
                               ("design/directions/Ledger/mock.html", r"Ledger/mock\.html"),
                               ("design/directions/Timeline/wireframe.html", r"Timeline/wireframe\.html"),
                               ("design/directions/Ledger/mock-375-light.png", r"Ledger.*PNG")):
            with self.subTest(missing=missing):
                shutil.rmtree(self.root / "plan" / "design", ignore_errors=True)
                write_design(self.root, skip=(missing,))
                self.refused(words)

    def test_the_chosen_direction_needs_its_folder_and_folders_match_the_directions(self):
        write_design(self.root)
        shutil.rmtree(self.root / "plan" / "design" / "directions" / "Ledger")
        self.refused("Ledger")
        write_design(self.root)
        extra = self.root / "plan" / "design" / "directions" / "Stray"
        extra.mkdir()
        (extra / "mock.html").write_text("<p>")
        self.refused("Stray")

    def test_directions_still_differ_in_composition(self):
        write_design(self.root)
        same = copy.deepcopy(DESIGN)
        same["directions"][1]["composition"] = "grouped rows"
        (self.root / "plan" / "design.json").write_text(json.dumps(same))
        self.refused("distinct")

    def test_tokens_that_break_the_token_format_are_refused(self):
        def put(path, value):
            def change(data):
                node = data
                for key in path[:-1]:
                    node = node[key]
                if value is None:
                    del node[path[-1]]
                else:
                    node[path[-1]] = value
            return change

        cases = (
            (put(("color", "ink", "$value"), "blue"), "color"),
            (put(("color", "$type"), "colour"), "colour"),
            (put(("color", "text", "$value"), "{color.missing}"), "color.missing"),
            (put(("radius",), None), "radius"),
            (put(("spacing", "2", "$value"), "16"), "dimension"),
            (put(("spacing", "$type"), None), "type"),
            (put(("spacing", "a.b"), {"$value": "8px"}), "a.b"),
            (put(("color", "$colour"), "x"), r"\$colour"),
            (put(("color", "ink", "$value"), "{color.text}"), "circular|loop"),
            (put(("type", "body", "$value", "fontSize"), None), "fontSize"),
            (put(("motion", "ease", "out", "$value"), [2, 0, 0, 1]), "cubicBezier"),
            (put(("motion", "duration", "fast", "$value"), "fast"), "duration"),
            (put(("shadow",), {"$type": "shadow"}), "shadow"),
        )
        for change, words in cases:
            with self.subTest(words=words):
                write_design(self.root)
                self.edit("tokens.json", change)
                self.refused(r"tokens\.json.*" + words if words != "radius" else "radius")

    def test_a_top_level_schema_link_is_allowed(self):
        # PR #87's note: design tools write "$schema" at the top of a tokens file.
        write_design(self.root)
        self.edit("tokens.json", lambda data: data.update({"$schema": "https://www.designtokens.org/schemas/2025.10/format.json"}))
        self.assertTrue(self.runner.review()["digest"])
        self.edit("tokens.json", lambda data: data.update({"$schema": 7}))
        self.refused(r"\$schema")
        write_design(self.root)
        self.edit("tokens.json", lambda data: data["color"].update({"$schema": "x"}))
        self.refused(r"\$schema")

    def test_a_component_with_an_unknown_source_is_refused(self):
        write_design(self.root)
        self.edit("components.json", lambda data: data["components"]["Button"].update(source="material"))
        self.refused("Button.*material")
        write_design(self.root)
        self.edit("components.json", lambda data: data["components"]["Button"].update(states=[]))
        self.refused("Button.*states")

    def test_motion_needs_a_reduced_motion_fallback_and_known_tokens(self):
        write_design(self.root)
        self.edit("motion.json", lambda data: data["interactions"]["dialog-open"].pop("reduced_motion"))
        self.refused("dialog-open.*reduced_motion")
        write_design(self.root)
        self.edit("motion.json", lambda data: data["interactions"]["dialog-open"].update(
            duration="{motion.duration.slow}"))
        self.refused("motion.duration.slow")

    def test_the_brief_needs_three_adjectives_and_two_or_three_loved_sites(self):
        write_design(self.root)
        self.edit("brief.json", lambda data: data.update(adjectives=["calm", "exact"]))
        self.refused("three adjectives")
        write_design(self.root)
        self.edit("brief.json", lambda data: data.update(sites_loved=["https://linear.app"]))
        self.refused("sites_loved")

    def test_screens_need_unique_data_region_ids(self):
        write_design(self.root)
        (self.root / "plan" / "design" / "screens" / "ledger.html").write_text("<main></main>")
        self.refused("data-region")
        (self.root / "plan" / "design" / "screens" / "ledger.html").write_text(
            '<main data-region="a"><p data-region="a"></p></main>')
        self.refused("data-region.*a")

    def test_other_modes_keep_the_design_brief_rule_only(self):
        # A bug fix with a frontend job needs no design artifacts (P4-T2 covers build and design runs).
        for path in (self.root / ".vesper.json", self.root / "plan/intake.json"):
            value = json.loads(path.read_text())
            value.get("intake", value)["mode"] = "bug"
            path.write_text(json.dumps(value))
        self.assertTrue(self.runner.review()["digest"])


# A stand-in `claude` CLI acting as the designer: it writes a brief and edits design.json, and
# touches what it may not when a marker file names it.
DESIGNER_STAND_IN = """
import json, sys
from pathlib import Path
HERE = Path(sys.argv[0]).parent
(HERE / 'brief.md').write_text(sys.stdin.read())
(HERE / 'layout.txt').write_text(' '.join(sorted(p.name for p in Path('.').iterdir())))
(HERE / 'kit.txt').write_text(' '.join(sorted(p.name for p in Path('kit').iterdir())))
# P5-T10: round 1 is sketches only; the stand-in draws two directions that pass its checks.
Path('plan/design').mkdir(exist_ok=True)
Path('plan/design/brief.json').write_text(json.dumps(BRIEF))
Path('plan/design.json').write_text(json.dumps(SKETCH))
for name in ('Ledger', 'Timeline'):
    folder = Path('plan/design/directions') / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'wireframe.html').write_text('<!doctype html><p>sketch</p>')
    for width in (375, 1280):
        (folder / f'wireframe-{width}-light.png').write_bytes(b'\\x89PNG\\r\\n\\x1a\\n' + bytes(16))
marker = HERE / 'touch'
if marker.exists():
    Path(marker.read_text()).write_text('changed')
print(json.dumps({'type': 'result', 'result': 'Drafted three directions [verified: rendered them].'}))
"""
SKETCH = {key: DESIGN[key] for key in ("audience", "primary_task", "representative_content", "avoid")}
SKETCH["directions"] = [{**item, "interaction": model} for item, model in
                        zip(DESIGN["directions"], ("Scan a table, act inline", "Scroll one feed"))]
DESIGNER_STAND_IN = DESIGNER_STAND_IN.replace("json.dumps(BRIEF)", repr(json.dumps(BRIEF))).replace(
    "json.dumps(SKETCH)", repr(json.dumps(SKETCH)))


class DraftDesignTests(Base):
    def stand_in(self, touch=None):
        bin_dir = Path(self.temp.name) / "bin"
        bin_dir.mkdir(exist_ok=True)
        exe = bin_dir / "claude"
        exe.write_text(f"#!{sys.executable}\n" + DESIGNER_STAND_IN)
        exe.chmod(0o700)
        if touch:
            (bin_dir / "touch").write_text(touch)
        patcher = mock.patch.dict(os.environ, {"PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]})
        patcher.start()
        self.addCleanup(patcher.stop)
        return bin_dir

    def brain(self):
        return Selection(worker="claude-code", settings={}).worker("designer")

    def test_the_designer_drafts_plan_design_as_a_plan_change(self):
        (self.root / "seed" / "app.js").write_text("export {};\n")
        bin_dir = self.stand_in()
        result = design.draft_design(self.runner, self.brain(), None, True, timeout=60,
                                     task="Round 1: three directions")
        self.assertEqual(result["role"], "designer")
        self.assertEqual(result["changed"][:3], ["plan/design.json", "plan/design/brief.json",
                                                 "plan/design/directions/Ledger/wireframe-1280-light.png"])
        self.assertIn("Drafted three directions", result["report"])
        self.assertTrue((self.root / "plan" / "design" / "brief.json").is_file())
        self.assertEqual(json.loads((self.root / "plan" / "design.json").read_text()), SKETCH)
        prompt = (bin_dir / "brief.md").read_text()
        for words in ("# Product designer", "plan/design/", "tokens.json", "kit/sketch.py", "kit/render.py",
                      "Round 1: three directions", "seed/ is read-only"):
            self.assertIn(words, prompt)
        self.assertEqual((bin_dir / "layout.txt").read_text(), "kit plan seed")
        for name in ("sketch.py", "render.py", "fonts"):
            self.assertIn(name, (bin_dir / "kit.txt").read_text())
        self.assertFalse((self.root / "kit").exists())
        # On the host no MCP server starts, so none is reported (PR #87's note).
        from builder.brains.mcp import BUILTIN
        shutil.rmtree(self.root / "plan" / "design")  # round 1 again
        (self.root / "plan" / "design.json").unlink()
        hosted = design.draft_design(self.runner, self.brain(), None, True, timeout=60,
                                     servers=(BUILTIN["shadcn"],))
        self.assertEqual(hosted["mcp"], [])

    def test_a_draft_outside_plan_design_is_refused_and_the_rest_is_kept(self):
        # P5-T10 (finding 85): only the out-of-scope edit is refused (named, kept for the owner).
        (self.root / "seed" / "app.js").write_text("export {};\n")
        contract = (self.root / "plan" / "contract.json").read_text()
        for target in ("plan/contract.json", "seed/app.js", "kit/sketch.py"):
            with self.subTest(target=target):
                shutil.rmtree(self.root / "plan" / "design", ignore_errors=True)
                (self.root / "plan" / "design.json").unlink(missing_ok=True)
                self.stand_in(touch=target)
                result = design.draft_design(self.runner, self.brain(), None, True, timeout=60)
                self.assertEqual(result["refused"], [target])
                self.assertIn("plan/design.json", result["changed"])
                self.assertEqual((self.root / "plan" / "contract.json").read_text(), contract)
                self.assertEqual((self.root / "seed" / "app.js").read_text(), "export {};\n")
                self.assertEqual((self.root / result["refused_kept"] / target).read_text(), "changed")

    def test_the_designer_is_told_the_shape_validate_design_checks(self):
        # P5-T22a's live design-round smoke: the designer wrote browser_evidence as a list, which
        # validate_design refuses; the prompt names every field it checks and its shape.
        from builder.team import DESIGN_TEXT, validate_design
        for field in (*DESIGN_TEXT, "directions", "states"):
            self.assertIn(field, design.DRAFT_TASK)
        self.assertIn("non-empty string", design.DRAFT_TASK)
        validate_design(copy.deepcopy(DESIGN))
        listed = {**copy.deepcopy(DESIGN), "browser_evidence": ["[verified] rendered at 375 and 1280 px"]}
        with self.assertRaisesRegex(BuilderError, "browser_evidence"):
            validate_design(listed)

    def test_the_designer_is_told_the_token_value_formats(self):
        # The second live smoke: the designer wrote color.background as "oklch(0.97 0.012 95)", a CSS
        # string the 2025.10 format does not allow; the prompt gives each type's value format.
        for words in ('"colorSpace"', '"components"', '{"value": 16, "unit": "px"}', '{"value": 200, "unit": "ms"}',
                      "cubicBezier", "not CSS functions"):
            self.assertIn(words, design.DRAFT_TASK)
        tokens = copy.deepcopy(TOKENS)
        design.validate_tokens(tokens)
        tokens["color"]["background"] = {"$type": "color", "$value": "oklch(0.97 0.012 95)"}
        with self.assertRaisesRegex(BuilderError, "not a valid color value"):
            design.validate_tokens(tokens)

    def test_draft_design_is_refused_after_approval(self):
        write_design(self.root)
        self.approve()
        with self.assertRaisesRegex(BuilderError, "before approval"):
            design.draft_design(self.runner, self.brain(), None, True, timeout=60)

    def test_the_commands_are_on_the_command_line(self):
        for name in ("draft-design", "render"):
            helped = subprocess.run([sys.executable, "-B", str(ROOT / "vesper.py"), name, "--help"],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(helped.returncode, 0, helped.stderr)
        self.assertIn("--widths", helped.stdout)
        self.assertIn("--themes", helped.stdout)


class McpTests(unittest.TestCase):
    def settings(self, text=""):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "config.toml"
            path.write_text(text)
            values = load_config(path, Path(temp) / "vesper.toml", explicit=True)["values"]
        return {key: entry["value"] for key, entry in values.items()}

    def test_the_designer_gets_shadcn_and_motion_by_default_and_others_get_none(self):
        servers = servers_for("designer", self.settings())
        self.assertEqual([server.name for server in servers], ["shadcn", "motion"])
        self.assertEqual(servers[0].command[:2], ("npx", "-y"))
        self.assertTrue(servers[0].command[2].startswith("shadcn@"))
        self.assertEqual(servers[0].command[3:], ("mcp",))
        self.assertEqual(servers[1].url, "https://mcp.motion.dev")
        for host in ("registry.npmjs.org", "ui.shadcn.com", "kokonutui.com", "ui.bklit.com"):
            self.assertIn(host, servers[0].hosts)
        self.assertEqual(servers_for("frontend", self.settings()), ())
        self.assertEqual(servers_for("reviewer", self.settings()), ())

    def test_the_personal_config_sets_each_roles_servers(self):
        settings = self.settings('[mcp.servers.mobbin]\nurl = "https://mcp.mobbin.com/mcp"\n'
                                 '[mcp.roles]\ndesigner = ["shadcn", "mobbin"]\nfrontend = ["shadcn"]\n')
        self.assertEqual([server.name for server in servers_for("designer", settings)], ["shadcn", "mobbin"])
        self.assertEqual(servers_for("designer", settings)[1].hosts, ("mcp.mobbin.com",))
        self.assertEqual([server.name for server in servers_for("frontend", settings)], ["shadcn"])
        self.assertEqual(servers_for("designer", self.settings("[mcp.roles]\ndesigner = []\n")), ())

    def test_bad_server_config_is_refused(self):
        for text, words in (('[mcp.roles]\ndesigner = ["nope"]\n', "nope"),
                            ('[mcp.roles]\nwizard = ["shadcn"]\n', "wizard"),
                            ('[mcp.roles]\nreviewer = ["shadcn"]\n', "reviewer"),
                            ('[mcp.servers.x]\ncommand = ["/usr/bin/x"]\n', "bare program"),
                            ('[mcp.servers.x]\nurl = "http://example.com"\n', "https"),
                            ('[mcp.servers.x]\ncommand = ["x"]\nurl = "https://e.com"\n', "one of"),
                            ('[mcp.servers.x]\ncommand = ["x"]\nhosts = ["bad host"]\n', "host")):
            with self.subTest(text=text), self.assertRaisesRegex(BuilderError, words):
                self.settings(text)

    def test_claude_code_and_codex_get_the_servers_gemini_declares_none(self):
        servers = servers_for("designer", self.settings())
        claude = ADAPTERS["claude-code"].worker_command(program="claude", mcp=servers)
        config = json.loads(claude[claude.index("--mcp-config") + 1])
        self.assertIn("--strict-mcp-config", claude)
        self.assertEqual(config["mcpServers"]["shadcn"]["command"], "npx")
        self.assertEqual(config["mcpServers"]["shadcn"]["args"][-1], "mcp")
        self.assertEqual(config["mcpServers"]["motion"], {"type": "http", "url": "https://mcp.motion.dev"})
        self.assertEqual(json.loads(ADAPTERS["claude-code"].worker_command(program="claude")[
            claude.index("--mcp-config") + 1]), {"mcpServers": {}})
        # dontAsk denies any tool not on the allow list: each server's tools are allowed by name.
        for argv in (claude, ADAPTERS["claude-code"].consult_command(program="claude", mcp=servers)):
            allowed = argv[argv.index("--allowedTools") + 1].split(",")
            self.assertIn("mcp__shadcn", allowed)
            self.assertIn("mcp__motion", allowed)
            self.assertFalse(any(name.startswith("mcp__") for name in argv[argv.index("--tools") + 1].split(",")))
        reviewer = ADAPTERS["claude-code"].reviewer_command(program="claude")
        self.assertNotIn("mcp__", reviewer[reviewer.index("--allowedTools") + 1])
        codex = ADAPTERS["codex"].worker_command(program="codex", mcp=servers)
        self.assertIn('mcp_servers.shadcn.command="npx"', codex)
        self.assertIn('mcp_servers.motion.url="https://mcp.motion.dev"', codex)
        self.assertTrue(ADAPTERS["claude-code"].capabilities.mcp_servers)
        self.assertTrue(ADAPTERS["codex"].capabilities.mcp_servers)
        self.assertFalse(ADAPTERS["gemini-cli"].capabilities.mcp_servers)

    def test_servers_run_only_inside_the_sandbox_and_their_hosts_join_the_proxy_list(self):
        servers = servers_for("designer", self.settings())
        brain = Brain("claude-code", ADAPTERS["claude-code"])
        # The host path (no sandbox) builds the command with no servers at all.
        with mock.patch.object(ADAPTERS["claude-code"], "executable", return_value="claude"):
            host = brain_command(brain, "worker", None, True)
        self.assertEqual(json.loads(host[host.index("--mcp-config") + 1]), {"mcpServers": {}})
        self.assertIn("shadcn", arguments(brain, "worker", program="claude", mcp=servers)[5])
        boxed = job(brain, "worker", Path("/tmp/work"), mcp=servers)
        config = json.loads(boxed.argv[list(boxed.argv).index("--mcp-config") + 1])
        self.assertEqual(sorted(config["mcpServers"]), ["motion", "shadcn"])
        for host_name in ("api.anthropic.com", "registry.npmjs.org", "mcp.motion.dev"):
            self.assertIn(host_name, boxed.hosts)
        reviewer = job(brain, "reviewer", Path("/tmp/work"), out=Path("/tmp/out"), mcp=servers)
        self.assertEqual(json.loads(reviewer.argv[list(reviewer.argv).index("--mcp-config") + 1]),
                         {"mcpServers": {}})
        gemini = job(Brain("gemini-cli", ADAPTERS["gemini-cli"]), "worker", Path("/tmp/work"), mcp=servers)
        self.assertNotIn("registry.npmjs.org", gemini.hosts)

    def test_a_server_is_a_name_and_a_command_or_url(self):
        self.assertIsInstance(BUILTIN["shadcn"], Server)


class RunnerMcpTests(unittest.TestCase):
    """`run` gives a sandboxed worker its role's servers from the config; the reviewer gets none."""

    setUp = test_rc1.TeamTests.setUp
    cli = test_rc1.TeamTests.cli
    git = test_rc1.TeamTests.git
    plan = test_rc1.TeamTests.plan
    approve = test_rc1.TeamTests.approve

    def test_a_sandboxed_worker_gets_its_roles_servers(self):
        from builder.runner import Runner
        from builder.sandbox import secrets
        project, command = self.plan()
        self.approve(command)
        fake = test_sandbox.FakeSandbox()
        selection = Selection(worker="claude-code", reviewer="claude-code",
                              settings={"mcp.roles.frontend": ["shadcn"]})
        with mock.patch.dict(os.environ, {"VESPER_STATE_DIR": self.env["VESPER_STATE_DIR"]}), \
                mock.patch.object(secrets, "keychain", return_value="token"):
            result = Runner(project).run(selection, fake)
        self.assertEqual(result["status"], "complete", result)
        worker, _, reviewer = fake.jobs
        config = json.loads(worker.argv[list(worker.argv).index("--mcp-config") + 1])
        # The role's server, plus Vesper's own hand-off server (P4-T9), never another.
        self.assertEqual(list(config["mcpServers"]), ["shadcn", "vesper_handoff"])
        self.assertIn("registry.npmjs.org", worker.hosts)
        self.assertEqual(json.loads(reviewer.argv[list(reviewer.argv).index("--mcp-config") + 1]),
                         {"mcpServers": {}})
        self.assertNotIn("registry.npmjs.org", reviewer.hosts)


def render_backend():
    """A place `vesper render` can run here: the sandbox image, else this Python with Playwright."""
    try:
        if shutil.which("docker"):
            from builder.sandbox import Docker
            return Docker().check()
    except BuilderError:
        pass
    if importlib.util.find_spec("playwright"):
        return None
    raise unittest.SkipTest("Playwright is missing: no sandbox image and no Python Playwright here")


class RenderTests(unittest.TestCase):
    def test_render_job_mounts_the_page_read_only_and_writes_to_out(self):
        with tempfile.TemporaryDirectory() as temp:
            page = Path(temp) / "site" / "mock.html"
            page.parent.mkdir()
            page.write_text("<p>hi</p>")
            out = Path(temp) / "out"
            prepared = design.render_job(str(page), (375, 1280), ("light", "dark"), out)
            self.assertEqual(prepared.operation, "render")
            self.assertEqual(prepared.work, page.parent.resolve())
            self.assertTrue(prepared.work_readonly)
            self.assertEqual(prepared.network, "none")
            self.assertIn((out.resolve(), "/out", False), prepared.mounts)
            self.assertIn("/work/mock.html", prepared.argv)
            url = design.render_job("https://example.com/", (375,), ("light",), out)
            self.assertEqual(url.network, "open")
            self.assertIn("https://example.com/", url.argv)

    def test_render_options_are_checked(self):
        for widths, themes, words in (((), ("light",), "width"), ((10,), ("light",), "width"),
                                      ((375,), ("sepia",), "sepia")):
            with self.subTest(words=words), tempfile.TemporaryDirectory() as temp:
                with self.assertRaisesRegex(BuilderError, words):
                    design.render_job(str(Path(temp)), widths, themes, Path(temp) / "out")
        with tempfile.TemporaryDirectory() as temp, self.assertRaisesRegex(BuilderError, "not found"):
            design.render_job(str(Path(temp) / "missing.html"), (375,), ("light",), Path(temp) / "out")

    def test_render_writes_four_pngs_for_a_sample_page(self):
        sandbox = render_backend()
        with tempfile.TemporaryDirectory() as temp:
            page = Path(temp) / "page" / "index.html"
            page.parent.mkdir()
            page.write_text("<!doctype html><style>@media (prefers-color-scheme: dark){body{background:#111;color:#eee}}"
                            "</style><h1>Bakery</h1>")
            out = Path(temp) / "out"
            result = design.render(str(page), (375, 1280), ("light", "dark"), out, sandbox=sandbox)
            names = sorted(path.name for path in out.iterdir())
            self.assertEqual(names, ["index-1280-dark.png", "index-1280-light.png",
                                     "index-375-dark.png", "index-375-light.png"])
            self.assertEqual(sorted(Path(item).name for item in result["files"]), names)
            for path in out.iterdir():
                self.assertEqual(path.read_bytes()[:8], PNG[:8])


class SketchKitTests(unittest.TestCase):
    def test_the_sketch_kit_writes_a_wireframe_per_direction_with_the_bundled_font(self):
        kit = ROOT / "team" / "design-kit"
        self.assertIn("SIL Open Font License", (kit / "fonts" / "OFL.txt").read_text())
        spec = {"title": "Pocket Todo", "content": "Inbox (Buy milk, Call bank)",
                "directions": [{"name": "Tabs", "title": "A · Tabs on top", "phone": "<div class='box'>Inbox</div>",
                                "wide": "<div class='box'>Inbox</div>", "notes": ["Tabs scroll"],
                                "plus": "One tap", "minus": "Overflows"},
                               {"name": "Picker", "title": "B · Picker", "phone": "<span class='btn'>Inbox</span>",
                                "wide": "<span class='btn'>Inbox</span>", "notes": ["Drawer"],
                                "plus": "Scales", "minus": "Two taps"}]}
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "spec.json").write_text(json.dumps(spec))
            done = subprocess.run([sys.executable, "-I", "-B", str(kit / "sketch.py"), str(Path(temp) / "spec.json"),
                                   str(Path(temp) / "directions")], capture_output=True, text=True, check=False)
            self.assertEqual(done.returncode, 0, done.stderr)
            for name in ("Tabs", "Picker"):
                folder = Path(temp) / "directions" / name
                html = (folder / "wireframe.html").read_text()
                self.assertIn("Patrick Hand", html)
                self.assertIn("PatrickHand-Regular.ttf", html)
                self.assertIn("Phone · 375 px", html)
                self.assertTrue((folder / "PatrickHand-Regular.ttf").is_file())
                self.assertTrue((folder / "OFL.txt").is_file())


class DesignerRoleTests(unittest.TestCase):
    def test_the_designer_role_states_the_process(self):
        text = (ROOT / "team" / "roles" / "designer.md").read_text()
        for words in ("plan/design/brief.json", "three directions", "vesper render", "kit/sketch.py",
                      "tokens.json", "components.json", "motion.json", "data-region", "approval digest",
                      "render a frontend candidate"):
            self.assertIn(words, text)


if __name__ == "__main__":
    unittest.main()
