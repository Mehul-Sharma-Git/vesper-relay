"""P4-T9: a typed worker hand-off over MCP (`submit_handoff`).

A standard-library MCP server over stdio (builder/handoff_mcp.py) with one tool writes the worker's
hand-off to one file. Claude Code and Codex start it for workers only, inside the sandbox; the
runner reads its claims for review.json in the same shape as the text path, and falls back to the
labelled claims of the final message, with a warning, when the hand-off is missing or invalid."""
import ast
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
import test_rc1
import test_sandbox

from builder import handoff_mcp
from builder.brains import ADAPTERS, Brain, Selection, typed_handoff
from builder.brains import job as brain_job
from builder.brains.mcp import HANDOFF, configured
from builder.contracts import BuilderError
from builder.providers import worker_prompt
from builder.sandbox import Sandbox

SCRIPT = Path(handoff_mcp.__file__).resolve()
CLAIMS = [{"text": "The spinner stops when loading ends", "label": "verified",
           "evidence": "ran node -e on app.js, printed false"},
          {"text": "No other screen reads the flag", "label": "inferred", "evidence": "grep found one use"},
          {"text": "The design wants no spinner at all", "label": "assumed", "evidence": ""}]
VALID = {"summary": "Turned the loading flag off.", "claims": CLAIMS, "changed": ["app.js"]}
EXPECTED = ["The spinner stops when loading ends [verified: ran node -e on app.js, printed false]",
            "No other screen reads the flag [inferred: grep found one use]",
            "The design wants no spinner at all [assumed]"]


def call(arguments, name="submit_handoff", ident=3):
    return {"jsonrpc": "2.0", "id": ident, "method": "tools/call", "params": {"name": name, "arguments": arguments}}


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.output = self.folder / "handoff.json"
        self.server = handoff_mcp.Server(self.output)

    def test_initialize_answers_with_the_tools_capability(self):
        reply = self.server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                    "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                               "clientInfo": {"name": "claude-code", "version": "2"}}})
        self.assertEqual(reply["id"], 1)
        self.assertEqual(reply["result"]["protocolVersion"], "2025-06-18")
        self.assertIn("tools", reply["result"]["capabilities"])
        self.assertEqual(reply["result"]["serverInfo"]["name"], "vesper_handoff")
        # A version it does not know gets its own, and the client decides.
        other = self.server.handle({"jsonrpc": "2.0", "id": 2, "method": "initialize",
                                    "params": {"protocolVersion": "1999-01-01"}})
        self.assertEqual(other["result"]["protocolVersion"], handoff_mcp.PROTOCOL_VERSIONS[-1])
        self.assertIsNone(self.server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        self.assertEqual(self.server.handle({"jsonrpc": "2.0", "id": 4, "method": "ping"})["result"], {})

    def test_tools_list_offers_only_submit_handoff_with_no_reasoning_field(self):
        tools = self.server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
        self.assertEqual([tool["name"] for tool in tools], ["submit_handoff"])
        schema = tools[0]["inputSchema"]
        self.assertEqual(set(schema["properties"]), {"summary", "claims", "changed", "blocked"})
        self.assertEqual(sorted(schema["required"]), ["claims", "summary"])
        self.assertFalse(schema["additionalProperties"])
        claim = schema["properties"]["claims"]["items"]
        self.assertEqual(set(claim["properties"]), {"text", "label", "evidence"})
        self.assertEqual(claim["properties"]["label"]["enum"], ["verified", "inferred", "assumed"])
        self.assertFalse(claim["additionalProperties"])
        words = json.dumps(schema).lower()
        for banned in ("reasoning", "thinking", "notes"):  # P3-T1b, finding 65
            self.assertNotIn(banned, words)

    def test_a_valid_call_writes_the_hand_off(self):
        reply = self.server.handle(call(VALID))
        self.assertEqual(reply["id"], 3)
        self.assertFalse(reply["result"]["isError"])
        self.assertIn("3 claims", reply["result"]["content"][0]["text"])
        written = json.loads(self.output.read_text())
        self.assertEqual(written, {"summary": VALID["summary"], "claims": CLAIMS, "changed": ["app.js"]})
        self.assertEqual(handoff_mcp.claim_lines(written), EXPECTED)
        # A later call replaces the hand-off: the last valid one stands.
        self.server.handle(call({"summary": "Blocked.", "claims": [], "blocked": "app.js is read-only"}))
        self.assertEqual(json.loads(self.output.read_text())["blocked"], "app.js is read-only")
        self.assertEqual(sorted(path.name for path in self.folder.iterdir()), ["handoff.json"])

    def test_each_invalid_input_is_refused_with_a_json_rpc_error_and_writes_nothing(self):
        claim = CLAIMS[0]
        cases = {
            "no summary": {"claims": CLAIMS},
            "no claims": {"summary": "x"},
            "summary not text": {"summary": 5, "claims": []},
            "summary too long": {"summary": "x" * (handoff_mcp.SUMMARY_LIMIT + 1), "claims": []},
            "claims not a list": {"summary": "x", "claims": "all good [verified]"},
            "too many claims": {"summary": "x", "claims": [claim] * (handoff_mcp.CLAIMS_LIMIT + 1)},
            "claim not an object": {"summary": "x", "claims": ["done [verified]"]},
            "bad label": {"summary": "x", "claims": [{**claim, "label": "certain"}]},
            "empty text": {"summary": "x", "claims": [{**claim, "text": "  "}]},
            "text too long": {"summary": "x", "claims": [{**claim, "text": "x" * (handoff_mcp.TEXT_LIMIT + 1)}]},
            "evidence too long": {"summary": "x",
                                  "claims": [{**claim, "evidence": "x" * (handoff_mcp.EVIDENCE_LIMIT + 1)}]},
            "evidence missing": {"summary": "x", "claims": [{"text": "a", "label": "verified"}]},
            "a reasoning field": {"summary": "x", "claims": [], "reasoning": "I thought about it"},
            "a notes field in a claim": {"summary": "x", "claims": [{**claim, "notes": "why"}]},
            "changed not paths": {"summary": "x", "claims": [], "changed": "app.js"},
            "changed too many": {"summary": "x", "claims": [], "changed": ["a"] * (handoff_mcp.CHANGED_LIMIT + 1)},
            "blocked not text": {"summary": "x", "claims": [], "blocked": True},
            "blocked too long": {"summary": "x", "claims": [], "blocked": "x" * (handoff_mcp.BLOCKED_LIMIT + 1)},
        }
        for name, arguments in cases.items():
            with self.subTest(name):
                reply = self.server.handle(call(arguments))
                self.assertEqual(reply["error"]["code"], -32602, reply)
                self.assertNotIn("result", reply)
                self.assertFalse(self.output.exists())
        for name, request in {"unknown tool": call(VALID, name="write_file"),
                              "arguments not an object": call(["x"])}.items():
            with self.subTest(name):
                self.assertEqual(self.server.handle(request)["error"]["code"], -32602)
                self.assertFalse(self.output.exists())

    def test_protocol_errors(self):
        self.assertEqual(self.server.handle({"jsonrpc": "2.0", "id": 1, "method": "resources/list"})["error"]["code"],
                         -32601)
        self.assertEqual(self.server.handle([call(VALID)])["error"]["code"], -32600)  # no batches
        self.assertEqual(self.server.handle({"id": 1, "method": "ping"})["error"]["code"], -32600)
        self.assertIsNone(self.server.handle({"jsonrpc": "2.0", "method": "tools/call",
                                              "params": {"name": "submit_handoff", "arguments": VALID}}))
        self.assertFalse(self.output.exists())  # a notification never writes

    def test_a_symlink_at_the_output_path_is_not_followed(self):
        target = self.folder / "elsewhere.txt"
        self.output.symlink_to(target)
        reply = self.server.handle(call(VALID))
        self.assertIn("error", reply)
        self.assertFalse(target.exists())

    def test_the_script_runs_standalone_over_stdio_and_writes_only_its_output(self):
        # Started as the sandbox starts it: python3 -I -B, one argument, nothing else on its path.
        messages = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                    {"jsonrpc": "2.0", "method": "notifications/initialized"},
                    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                    call({"summary": "x", "claims": [{"text": "a", "label": "maybe", "evidence": ""}]}, ident=3),
                    call(VALID, ident=4)]
        text = "\n".join(json.dumps(message) for message in messages) + "\nnot json\n"
        done = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), str(self.output)], input=text,
                              capture_output=True, text=True, cwd=self.folder, timeout=30, check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        replies = [json.loads(line) for line in done.stdout.splitlines()]
        self.assertEqual([reply.get("id") for reply in replies], [1, 2, 3, 4, None])
        self.assertEqual(replies[2]["error"]["code"], -32602)
        self.assertFalse(replies[3]["result"]["isError"])
        self.assertEqual(replies[4]["error"]["code"], -32700)
        self.assertEqual(sorted(path.name for path in self.folder.iterdir()), ["handoff.json"])
        self.assertEqual(json.loads(self.output.read_text())["claims"], CLAIMS)

    def test_bad_utf8_is_a_parse_error_and_the_server_keeps_going(self):
        # Review round 2 on PR #103: invalid UTF-8 on stdin ended the server with a traceback.
        text = b'\xff\xfe\n{"jsonrpc":"2.0","id":1,"method":"ping"}\n'
        done = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), str(self.output)], input=text,
                              capture_output=True, cwd=self.folder, timeout=30, check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        replies = [json.loads(line) for line in done.stdout.decode().splitlines()]
        self.assertEqual(replies[0]["error"]["code"], -32700)
        self.assertEqual(replies[1], {"jsonrpc": "2.0", "id": 1, "result": {}})

    def test_the_server_needs_exactly_one_output_path(self):
        done = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT)], input="", capture_output=True, text=True,
                              timeout=30, check=False)
        self.assertNotEqual(done.returncode, 0)

    def test_the_server_imports_nothing_that_reads_files_or_opens_connections(self):
        tree = ast.parse(SCRIPT.read_text())
        imported = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
                    for alias in node.names}
        imported |= {node.module.split(".")[0] for node in ast.walk(tree)
                     if isinstance(node, ast.ImportFrom) and node.module}
        self.assertLessEqual(imported, {"json", "os", "stat", "sys"})
        self.assertFalse([node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.level])

    def test_read_checks_a_file_the_worker_may_have_written_itself(self):
        self.assertIsNone(handoff_mcp.read(self.output)[0])
        self.output.write_text(json.dumps(VALID))
        data, problem = handoff_mcp.read(self.output)
        self.assertIsNone(problem)
        self.assertEqual(handoff_mcp.claim_lines(data), EXPECTED)
        self.output.write_text(json.dumps({**VALID, "reasoning": "x"}))
        self.assertIn("reasoning", handoff_mcp.read(self.output)[1])
        self.output.write_text("{")
        self.assertIsNotNone(handoff_mcp.read(self.output)[1])
        self.output.write_text("x" * (handoff_mcp.FILE_LIMIT + 1))
        self.assertIn("large", handoff_mcp.read(self.output)[1])

    def test_read_refuses_a_fifo_or_a_folder_without_blocking(self):
        # Review round 1 on PR #103: a worker's shell can `mkfifo /handoff/handoff.json`; an open()
        # on it would block the runner forever, holding the project lock.
        os.mkfifo(self.output)
        found = []
        reader = threading.Thread(target=lambda: found.append(handoff_mcp.read(self.output)), daemon=True)
        reader.start()
        reader.join(5)
        self.assertFalse(reader.is_alive(), "read() blocked on a FIFO")
        self.assertIsNone(found[0][0])
        self.assertIn("regular file", found[0][1])
        self.output.unlink()
        self.output.mkdir()
        self.assertIn("regular file", handoff_mcp.read(self.output)[1])


class AdapterTests(unittest.TestCase):
    """Claude Code and Codex start the server for workers only, inside the sandbox."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.handoff = Path(self.temp.name) / "handoff"
        self.handoff.mkdir()

    def test_capabilities(self):
        self.assertTrue(ADAPTERS["claude-code"].capabilities.typed_handoff)
        self.assertTrue(ADAPTERS["codex"].capabilities.typed_handoff)
        # Gemini CLI reads MCP servers only from its settings file (P4-T2): the text path stays.
        self.assertFalse(ADAPTERS["gemini-cli"].capabilities.typed_handoff)
        for adapter in ADAPTERS.values():
            self.assertTrue(adapter.capabilities.mcp_servers or not adapter.capabilities.typed_handoff)

    def test_only_a_sandboxed_worker_on_a_capable_adapter_gets_it(self):
        sandbox = test_sandbox.FakeSandbox()
        claude, gemini = Brain("claude-code", ADAPTERS["claude-code"]), Brain("gemini-cli", ADAPTERS["gemini-cli"])
        self.assertTrue(typed_handoff(claude, sandbox))
        self.assertFalse(typed_handoff(claude, None))  # the host
        self.assertFalse(typed_handoff(claude, "/usr/local/bin/launcher"))  # an external launcher
        self.assertFalse(typed_handoff(gemini, sandbox))
        self.assertIsInstance(sandbox, Sandbox)

    def mounts(self, prepared):
        return {target: (source, readonly) for source, target, readonly in prepared.mounts}

    def test_claude_worker_config(self):
        brain = Brain("claude-code", ADAPTERS["claude-code"])
        role_server = configured({})["shadcn"]
        prepared = brain_job(brain, "worker", Path("/tmp/work"), handoff=self.handoff, mcp=(role_server,))
        argv = list(prepared.argv)
        config = json.loads(argv[argv.index("--mcp-config") + 1])["mcpServers"]
        self.assertEqual(sorted(config), ["shadcn", "vesper_handoff"])
        self.assertEqual(config["vesper_handoff"], {"command": "python3",
                                                    "args": ["-I", "-B", "/opt/vesper/handoff_mcp.py",
                                                             "/handoff/handoff.json"]})
        self.assertIn("mcp__vesper_handoff", argv[argv.index("--allowedTools") + 1].split(","))
        self.assertIn("--strict-mcp-config", argv)
        mounts = self.mounts(prepared)
        self.assertEqual(mounts["/handoff"], (self.handoff, False))
        self.assertEqual(mounts["/opt/vesper/handoff_mcp.py"], (SCRIPT, True))
        # The server reaches no host: the proxy list is the brain's and the role server's only.
        self.assertEqual(set(prepared.hosts), {*ADAPTERS["claude-code"].sandbox_hosts, *role_server.hosts})

    def test_codex_worker_config(self):
        prepared = brain_job(Brain("codex", ADAPTERS["codex"]), "worker", Path("/tmp/work"), handoff=self.handoff)
        argv = list(prepared.argv)
        self.assertIn('mcp_servers.vesper_handoff.command="python3"', argv)
        self.assertIn('mcp_servers.vesper_handoff.args=["-I", "-B", "/opt/vesper/handoff_mcp.py", '
                      '"/handoff/handoff.json"]', argv)
        self.assertEqual(self.mounts(prepared)["/handoff"], (self.handoff, False))

    def test_reviewer_consult_and_gemini_calls_stay_without_it(self):
        claude = Brain("claude-code", ADAPTERS["claude-code"])
        for operation, out in (("reviewer", Path("/tmp/out")), ("consult", Path("/tmp/out"))):
            with self.subTest(operation):
                prepared = brain_job(claude, operation, Path("/tmp/work"), out=out, handoff=self.handoff)
                argv = list(prepared.argv)
                self.assertEqual(json.loads(argv[argv.index("--mcp-config") + 1]), {"mcpServers": {}})
                self.assertNotIn("mcp__", argv[argv.index("--allowedTools") + 1])
                self.assertFalse({"/handoff", "/opt/vesper/handoff_mcp.py"} & set(self.mounts(prepared)))
        codex = brain_job(Brain("codex", ADAPTERS["codex"]), "reviewer", Path("/tmp/work"), out=Path("/tmp/out"),
                          handoff=self.handoff)
        self.assertFalse([item for item in codex.argv if "mcp_servers" in item])
        gemini = brain_job(Brain("gemini-cli", ADAPTERS["gemini-cli"]), "worker", Path("/tmp/work"),
                           handoff=self.handoff)
        self.assertIn("vesper-none", gemini.argv)
        self.assertFalse({"/handoff", "/opt/vesper/handoff_mcp.py"} & set(self.mounts(gemini)))
        # Without a hand-off folder (the preflight, the exploratory session) a worker gets none.
        plain = list(brain_job(claude, "worker", Path("/tmp/work")).argv)
        self.assertEqual(json.loads(plain[plain.index("--mcp-config") + 1]), {"mcpServers": {}})

    def test_the_config_cannot_define_or_hand_out_the_reserved_server(self):
        with self.assertRaisesRegex(BuilderError, "reserved"):
            configured({"mcp.servers.vesper_handoff.command": ["python3"]})
        self.assertNotIn(HANDOFF.name, configured({}))

    def test_doctor_checks_the_flags_of_a_worker_with_the_hand_off(self):
        from builder import brains, doctor
        seen, real = [], brains.arguments

        def spy(brain, operation, **kwargs):
            seen.append((operation, kwargs.get("mcp", ())))
            return real(brain, operation, **kwargs)
        with mock.patch("builder.brains.arguments", side_effect=spy):
            doctor.used_flags(ADAPTERS["claude-code"])
            doctor.used_flags(ADAPTERS["gemini-cli"])
        self.assertEqual([mcp for operation, mcp in seen if operation == "worker"], [(HANDOFF,), ()])


class PromptTests(unittest.TestCase):
    def brief(self, **kwargs):
        contract = {"title": "T", "delivery": "web", "requirements": [], "checks": []}
        job = {"id": "J1", "role": "frontend", "goal": "Fix spinner", "paths": ["app.js"], "checks": []}
        manifest = {name: None for name in ("product.md", "design.md", "architecture.md", "decisions.md")}
        with mock.patch("builder.providers.reviewed_text", return_value="text"):
            return worker_prompt(contract, job, Path("/tmp/plan"), manifest, None, **kwargs)

    def test_the_brief_asks_for_one_call_at_the_end_only_when_the_tool_is_there(self):
        typed = self.brief(typed_handoff=True)
        self.assertIn("submit_handoff", typed)
        self.assertIn("once", typed)
        # The final message still follows the call: a frontend worker's design deviations are read
        # from it (review round 3 on PR #103).
        self.assertIn("After the call, finish with your final summary", typed)
        self.assertIn("## Design deviations", typed)
        self.assertNotIn("submit_handoff", self.brief())
        self.assertIn("[verified]", self.brief())  # the text path's instruction is unchanged


class WorkerStandIn(test_sandbox.FakeSandbox):
    """A worker that speaks to the hand-off server the job's MCP config names, end to end, as the
    brain CLI would, with /handoff and /opt/vesper mapped to their host mounts."""

    def __init__(self, arguments=VALID, final="", raw=None):
        super().__init__()
        self.arguments, self.final, self.raw, self.packets, self.replies = arguments, final, raw, [], []

    def run(self, job, *, input_text, log, timeout, on_start=None):
        if job.operation == "reviewer":
            self.packets.append(json.loads((job.work / "review.json").read_text()))
        if job.operation != "worker":
            return super().run(job, input_text=input_text, log=log, timeout=timeout, on_start=on_start)
        self.jobs.append(job)
        self.prompt = input_text
        (job.work / "app.js").write_text("export const loading = false;\n")
        mounts = {target: source for source, target, _ in job.mounts}
        argv = list(job.argv)
        servers = json.loads(argv[argv.index("--mcp-config") + 1])["mcpServers"] if "--mcp-config" in argv else {}
        if self.raw is not None and "/handoff" in mounts:
            (mounts["/handoff"] / "handoff.json").write_text(self.raw)  # written by the worker's shell
        elif self.arguments is not None and "vesper_handoff" in servers:
            server = servers["vesper_handoff"]
            command = [sys.executable if server["command"] == "python3" else server["command"]]
            for arg in server["args"]:
                for target, source in mounts.items():
                    if arg == target or arg.startswith(target + "/"):
                        arg = str(source) + arg[len(target):]
                command.append(arg)
            messages = [{"jsonrpc": "2.0", "id": 1, "method": "initialize",
                         "params": {"protocolVersion": "2025-06-18", "capabilities": {}}},
                        {"jsonrpc": "2.0", "method": "notifications/initialized"},
                        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, call(self.arguments)]
            done = subprocess.run(command, input="\n".join(map(json.dumps, messages)) + "\n", capture_output=True,
                                  text=True, timeout=30, check=False)
            self.replies = [json.loads(line) for line in done.stdout.splitlines()]
        log.write_text(json.dumps({"type": "result", "result": self.final}) + "\n")
        return 0


class RunnerTests(unittest.TestCase):
    setUp = test_rc1.TeamTests.setUp
    cli = test_rc1.TeamTests.cli
    git = test_rc1.TeamTests.git
    plan = test_rc1.TeamTests.plan
    approve = test_rc1.TeamTests.approve

    def run_with(self, sandbox, worker="claude-code"):
        from builder.runner import Runner
        from builder.sandbox import secrets
        project, command = self.plan()
        self.approve(command)
        with mock.patch.dict(os.environ, {"VESPER_STATE_DIR": self.env["VESPER_STATE_DIR"]}), \
                mock.patch.object(secrets, "keychain", return_value="token"):
            result = Runner(project).run(Selection(worker=worker, reviewer="claude-code", settings={}), sandbox)
        self.assertEqual(result["status"], "complete", result)
        attempt = Runner(project).state()["attempts"][-1]
        return attempt, sandbox.packets[-1]

    def test_a_stand_in_worker_hands_off_through_the_tool_end_to_end(self):
        final = "Done.\n- The app is fast [verified: felt fast]\n"
        sandbox = WorkerStandIn(final=final)
        attempt, packet = self.run_with(sandbox)
        self.assertFalse(sandbox.replies[-1]["result"]["isError"], sandbox.replies)
        self.assertIn("submit_handoff", sandbox.prompt)
        self.assertEqual(packet["claims"], EXPECTED)  # the tool's claims, not the final message's
        self.assertEqual(attempt["claims"], EXPECTED)
        self.assertEqual(attempt["handoff"], {"via": "submit_handoff", "summary": VALID["summary"],
                                              "changed": ["app.js"]})
        self.assertFalse(attempt.get("warnings"))
        # The reviewer sees the claims, never the summary or the rest of the hand-off.
        self.assertNotIn(VALID["summary"], json.dumps(packet))

    def test_a_blocked_hand_off_is_a_warning_on_the_attempt(self):
        sandbox = WorkerStandIn(arguments={**VALID, "blocked": "the API key is missing"})
        attempt, _ = self.run_with(sandbox)
        self.assertTrue(any("the API key is missing" in warning for warning in attempt["warnings"]))

    def test_a_missing_hand_off_falls_back_to_the_final_message_with_a_warning(self):
        final = "Done.\n- The spinner stops [verified: ran it]\n"
        attempt, packet = self.run_with(WorkerStandIn(arguments=None, final=final))
        self.assertEqual(packet["claims"], ["- The spinner stops [verified: ran it]"])
        self.assertEqual(attempt["handoff"], {"via": "final message"})
        self.assertTrue(any("submit_handoff" in warning and "no hand-off" in warning
                            for warning in attempt["warnings"]), attempt.get("warnings"))

    def test_an_invalid_hand_off_falls_back_to_the_final_message_with_a_warning(self):
        final = "Done.\n- The spinner stops [verified: ran it]\n"
        raw = json.dumps({"summary": "x", "claims": [{"text": "t", "label": "sure", "evidence": ""}]})
        attempt, packet = self.run_with(WorkerStandIn(final=final, raw=raw))
        self.assertEqual(packet["claims"], ["- The spinner stops [verified: ran it]"])
        self.assertTrue(any("submit_handoff" in warning and "invalid" in warning
                            for warning in attempt["warnings"]), attempt.get("warnings"))

    def test_an_adapter_without_the_capability_keeps_the_text_path_unchanged(self):
        final = "Done.\n- The spinner stops [verified: ran it]\n"
        sandbox = WorkerStandIn(final=final)
        sandbox_log = mock.patch.object(ADAPTERS["gemini-cli"], "summary", return_value=final)
        with sandbox_log:
            attempt, packet = self.run_with(sandbox, worker="gemini-cli")
        self.assertNotIn("submit_handoff", sandbox.prompt)
        self.assertEqual(packet["claims"], ["- The spinner stops [verified: ran it]"])
        self.assertNotIn("handoff", attempt)
        self.assertFalse(attempt.get("warnings"))


if __name__ == "__main__":
    unittest.main()
