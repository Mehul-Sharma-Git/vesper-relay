"""Brains: any AI as Vesper's brain, named by purpose in the config.

A brain is a name the user chooses (``[brains.strong] use = "claude-code"``, optional
``model`` and ``effort``) or an adapter name used directly. A brain that names no model runs
its adapter's ``top_model`` (P4-T12); one that names a model keeps it. Roles map to brains under
``[roles]`` (``frontend = "strong"``, ``reviewer = "reviewer"``). Every choice resolves as:
command flag > config > fallback. One brain is enough for every role: the reviewer's
independence comes from a fresh process, a read-only copy, no access to the worker's
reasoning and its own checklist, not from a different AI.

Tools (P1-T10): each role lists its tools in ``team.PROFILES``. ``tools`` grants them for
one brain process: shell only inside a real sandbox backend (docker, podman) and only for an
adapter that can run commands; never edit or write for a reviewer or consultant. With no
sandbox, or through an external launcher (which builds its own command), tools stay as
before P1-T10.

Brains of kind 1 (the host assistant in supervised mode) need no adapter: they drive Vesper
through its commands (``prepare``/``submit``, ``review-candidate --report``).
"""
import os
import re
import shutil
import sys
from pathlib import Path
from typing import NamedTuple
from uuid import uuid4

from ..contracts import BuilderError, require
from ..team import CONSULT_TOOLS, PROFILES, REVIEWER_TOOLS, TOOLS, WRITER_TOOLS
from ..team import tools as role_tools
from .base import Adapter, Capabilities
from .claude_code import ClaudeCode
from .codex import Codex
from .gemini_cli import GeminiCli

ADAPTERS = {adapter.name: adapter for adapter in (ClaudeCode(), Codex(), GeminiCli())}
# Deprecated --provider values (kept for one release) and the adapter each one meant.
LEGACY = {"claude": "claude-code", "codex": "codex"}
# Every brain's login variables: never passed to gates.
CREDENTIALS = frozenset(name for adapter in ADAPTERS.values() for name in adapter.credentials)
# Values the core records for work no brain did: a manual attempt and an attested report.
RESERVED = ("manual", "operator")
CHOICE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}")
OPERATIONS = ("worker", "reviewer", "consult")
# Agent turns per call. A reviewer or consultant reads and answers in REVIEW_MAX_TURNS by default
# (`limits.review_max_turns`, at most 100). A writer (the designer's draft-design, QA's draft-checks,
# a job's worker, an exploratory session or a spike) edits and runs commands for many more turns:
# it gets WORKER_MAX_TURNS, and its wall-time limit bounds it (P4-G: Opus stopped mid-draft at 20).
REVIEW_MAX_TURNS = 20
WORKER_MAX_TURNS = 250
WORKER_TURN_CEILING = 1000
# The tools an operation gets when no role is named.
DEFAULT_TOOLS = {"worker": WRITER_TOOLS, "reviewer": REVIEWER_TOOLS, "consult": CONSULT_TOOLS}
READ_ONLY = frozenset({"edit", "write"})  # removed from every reviewer and consultant


class Session(NamedTuple):
    """A worker call's CLI session (P5-T9): its id, the host folder mounted at the adapter's
    ``session_mount`` in the sandbox, and whether the call resumes it."""
    id: str
    folder: Path
    resume: bool = False


class Brain(NamedTuple):
    name: str
    adapter: Adapter
    model: str = None
    effort: str = None


def default_model(adapter, model):
    """The model a brain runs: the one it names, else its adapter's ``top_model`` (P4-T12)."""
    if model is None and adapter.capabilities.model_select:
        return adapter.top_model
    return model


def brain(name, adapter_name, model=None, effort=None):
    """A brain on one adapter, with the model and effort choices the adapter accepts; with no
    model, its adapter's top model."""
    adapter = ADAPTERS.get(adapter_name)
    require(adapter, f"Brain {name} names adapter {adapter_name!r}; known adapters: " + ", ".join(ADAPTERS))
    for value, capability, label in ((model, "model_select", "a model"), (effort, "effort_select", "an effort")):
        if value is None:
            continue
        key = f"brains.{name}.{label.split()[-1]}"
        require(isinstance(value, str) and CHOICE.fullmatch(value),
                f"{key} must be a plain name (letters, digits, . _ : / -)")
        require(getattr(adapter.capabilities, capability),
                f"Adapter {adapter.name} does not accept {label} choice ({key})")
    return Brain(name, adapter, default_model(adapter, model), effort)


def load_settings(environ=os.environ):
    """The effective config values (personal file, then the current directory's vesper.toml)."""
    from ..config import PROJECT_FILE, load_config, personal_path
    personal, explicit = personal_path(None, environ)
    values = load_config(personal, Path.cwd() / PROJECT_FILE, explicit=explicit)["values"]
    return {key: entry["value"] for key, entry in values.items()}


def resolve(name, settings):
    """A brain by name: a [brains.NAME] table in the config, else an adapter name."""
    require(isinstance(name, str) and name, "Name a brain")
    require(name not in RESERVED, f"Brain name {name!r} is reserved; choose another name under [brains]")
    use = settings.get(f"brains.{name}.use")
    if use is not None:
        return brain(name, use, settings.get(f"brains.{name}.model"), settings.get(f"brains.{name}.effort"))
    require(name in ADAPTERS, f"Unknown brain {name!r}: define [brains.{name}] in the config or use an "
                              "adapter name (" + ", ".join(ADAPTERS) + ")")
    return Brain(name, ADAPTERS[name], default_model(ADAPTERS[name], None))


def legacy(provider, flag="--provider"):
    """A deprecated --provider value as the brain it meant, with a warning."""
    replacement = "--reviewer-brain" if flag == "--reviewer-provider" else "--brain"
    print(f"vesper: {flag} is deprecated and will be removed; use {replacement} {LEGACY[provider]}",
          file=sys.stderr)
    adapter = ADAPTERS[LEGACY[provider]]
    return Brain(LEGACY[provider], adapter, default_model(adapter, None))


class Selection:
    """Which brain each role uses: the command flag, then [roles] in the config, then a fallback.

    ``worker`` and ``reviewer`` are flag values: a Brain, a brain name, or None. The config
    is read only when a name must be resolved.
    """

    def __init__(self, worker=None, reviewer=None, settings=None):
        self.flags = {"worker": worker, "reviewer": reviewer}
        self.settings = settings

    def values(self):
        if self.settings is None:
            self.settings = load_settings()
        return self.settings

    def named(self, value):
        return value if isinstance(value, Brain) else resolve(value, self.values())

    def worker(self, role):
        if self.flags["worker"]:
            return self.named(self.flags["worker"])
        mapped = self.values().get(f"roles.{role}")
        require(mapped, f"Choose --brain NAME or map role {role} to a brain under [roles] in the config")
        return resolve(mapped, self.values())

    def designer(self, fallback):
        """The brain for the designer's review of a frontend candidate (P4-T3): the brain mapped to
        ``roles.designer`` in the config, the one that drafts the design, else ``fallback`` (the
        reviewer brain), so a one-AI setup needs nothing more (owner, 5 Dec 2026)."""
        mapped = self.values().get("roles.designer")
        return resolve(mapped, self.values()) if mapped else fallback()

    def reviewer(self, fallback=None):
        """The reviewer brain; ``fallback`` (a callable, usually the job's worker brain) last."""
        if self.flags["reviewer"]:
            return self.named(self.flags["reviewer"])
        mapped = self.values().get("roles.reviewer")
        if mapped:
            return resolve(mapped, self.values())
        require(fallback, "Choose a reviewer brain (--brain NAME) or map reviewer under [roles] in the config")
        return fallback()


def tools(brain, operation, role=None, sandboxed=False):
    """The tool names one brain process gets: the role's list (the operation's default for no
    role, or for a contract without a team whose job names a role outside the catalogue; a
    consultation always reads and searches only, even for a writing role), without edit or
    write unless it is a worker, and without shell unless ``sandboxed`` (a real sandbox backend
    runs it) and the adapter can run commands."""
    require(operation in OPERATIONS, f"Unknown brain operation {operation}")
    named = operation != "consult" and role in PROFILES
    granted = set(role_tools(role) if named else DEFAULT_TOOLS[operation])
    if operation != "worker":
        granted -= READ_ONLY
    if not (sandboxed and brain.adapter.capabilities.run_shell):
        granted.discard("shell")
    return frozenset(granted)


granted_tools = tools


def servers(brain, operation, mcp):
    """The MCP servers one call gets (P4-T2): the role's, for a worker or consultation on an
    adapter that takes them; never a reviewer's. Callers pass them only inside a sandbox."""
    if operation == "reviewer" or not brain.adapter.capabilities.mcp_servers:
        return ()
    return tuple(mcp)


def typed_handoff(brain, launcher):
    """True when a worker of this brain hands off through ``submit_handoff`` (P4-T9): only inside a
    real sandbox backend, which starts the server, and only on an adapter that declares
    ``typed_handoff``. On the host, through an external launcher or on any other adapter, the
    worker's final message stays its hand-off."""
    from ..sandbox import Sandbox
    return isinstance(launcher, Sandbox) and brain.adapter.capabilities.typed_handoff


def turn_limit(operation, max_turns=None):
    """The call's agent turns: the operation's default when None, else the value checked against
    its bound (a writer's WORKER_TURN_CEILING, a reviewer's or consultant's review limit)."""
    from ..providers import review_limits
    if operation != "worker":
        return review_limits(max_turns=REVIEW_MAX_TURNS if max_turns is None else max_turns)[1]
    if max_turns is None:
        return WORKER_MAX_TURNS
    require(type(max_turns) is int and 1 <= max_turns <= WORKER_TURN_CEILING,
            f"Worker max turns must be 1 to {WORKER_TURN_CEILING}")
    return max_turns


def arguments(brain, operation, *, response=None, schema=None, max_turns=None, program=None, tools=None, mcp=(),
              session=None):
    """The brain's own command line for one operation, adapted to its capabilities. ``tools``
    are granted tool names; None means the host grant (no shell). ``mcp`` is the call's MCP
    servers: only ``job`` (a sandbox) passes any, so on the host a brain starts none. ``session``
    (a worker in a sandbox, P5-T9) adds the flags that start or resume it."""
    adapter = brain.adapter
    selected = granted_tools(brain, operation) if tools is None else frozenset(tools)
    require(selected <= set(TOOLS), "Unknown tools: " + ", ".join(sorted(selected - set(TOOLS))))
    if operation != "worker":
        selected -= READ_ONLY
    if not adapter.capabilities.run_shell:
        selected -= {"shell"}
    choice = {"model": brain.model, "effort": brain.effort, "max_turns": turn_limit(operation, max_turns),
              "program": program,
              "tools": selected}
    if operation == "worker":
        flags = adapter.session_flags(session.id, session.resume) if session is not None else []
        return [*adapter.worker_command(**choice, mcp=mcp), *flags]
    if operation == "reviewer":
        return adapter.reviewer_command(response=response,
                                        schema=schema if adapter.capabilities.strict_output else None, **choice)
    return adapter.consult_command(response=response, **choice, mcp=mcp)


def job(brain, operation, work, *, out=None, schema=None, max_turns=None, role=None, knowledge=None, mcp=(),
        handoff=None, dependencies=None, plan=None, session=None):
    """The sandbox job for one brain process: its CLI by bare name, the reply in /out, the
    role's tools with shell (a real sandbox backend runs every job), and the role's MCP servers,
    whose hosts join the proxy allowlist (P4-T2). ``handoff`` is the attempt's hand-off folder: a
    worker on a ``typed_handoff`` adapter also gets the hand-off server, which writes only there
    (P4-T9); every other call ignores it. ``session`` (a worker on an adapter with a ``session_mount``,
    P5-T9) mounts its folder there, so the CLI's transcript outlives the container."""
    from ..sandbox import agent_job
    from .mcp import HANDOFF
    from .mcp import hosts as server_hosts
    require(operation in OPERATIONS, f"Unknown brain operation {operation}")
    max_turns = turn_limit(operation, max_turns)
    adapter = brain.adapter
    granted = servers(brain, operation, mcp)
    typed = handoff is not None and operation == "worker" and adapter.capabilities.typed_handoff
    if typed:
        granted += (HANDOFF,)
    if operation != "worker" or not adapter.session_mount:
        session = None
    argv = arguments(brain, operation, response="/out/response.json" if out is not None else None,
                     schema=schema, max_turns=max_turns, program=adapter.binary,
                     tools=tools(brain, operation, role, sandboxed=True), mcp=granted, session=session)
    hosts = tuple(dict.fromkeys((*adapter.sandbox_hosts, *server_hosts(granted))))
    return agent_job(operation, argv, work, out=out, login=adapter.capabilities.sandbox_login,
                     hosts=hosts, env=adapter.sandbox_env, login_help=adapter.login_help,
                     knowledge=knowledge, handoff=handoff if typed else None,
                     dependencies=dependencies if operation == "worker" else None,
                     plan=plan if operation == "worker" else None,
                     session=(session.folder, adapter.session_mount, adapter.session_env) if session else None)


def command(brain, operation, launcher, trust_host, *, response=None, schema=None, max_turns=None, role=None):
    """Check that the brain can start and return its argv: a launcher gets ``<operation> <cli>`` and
    builds the command itself (it finds the schema as review.schema.json), a sandbox backend gets
    a job (its login is checked here), and the host gets the CLI directly."""
    from ..providers import check_launcher
    from ..sandbox import Sandbox
    require(operation in OPERATIONS, f"Unknown brain operation {operation}")
    max_turns = turn_limit(operation, max_turns)
    require(launcher or trust_host, "Select --launcher PATH or explicitly opt into --trust-host")
    if isinstance(launcher, Sandbox):
        prepared = job(brain, operation, Path("/"), max_turns=max_turns, role=role)
        launcher.preflight(prepared)
        return list(prepared.argv)
    if launcher:
        return [check_launcher(launcher), operation, brain.adapter.binary]
    return arguments(brain, operation, response=response, schema=schema, max_turns=max_turns,
                     tools=tools(brain, operation, role), mcp=())


def launch(brain, operation, launcher, trust_host, *, work, input_text, log, timeout, response=None, schema=None,
           max_turns=None, on_start=None, role=None, ledger=None, knowledge=None, mcp=(), handoff=None,
           dependencies=None, plan=None, session=None):
    """Run one brain process in ``work`` and return its exit status. A reply the brain writes to a
    file arrives at ``response``; a sandbox mounts ``knowledge`` (a frozen pack folder) at /knowledge. ``ledger`` ({run, job, role}) adds the call to the usage ledger
    (P2-T3) with its start, end and, when the adapter reports them, its tokens. ``mcp`` is the
    role's MCP servers (``mcp.servers_for``); only a sandbox backend starts them (P4-T2), and the
    hand-off server for a worker given a ``handoff`` folder (P4-T9). ``session`` (P5-T9) is honoured by a
    sandbox backend only; on the host and through a launcher the CLI keeps its own sessions."""
    from ..usage import now
    start = now()
    code = run_brain(brain, operation, launcher, trust_host, work=work, input_text=input_text, log=log,
                     timeout=timeout, response=response, schema=schema, max_turns=max_turns,
                     on_start=on_start, role=role, knowledge=knowledge, mcp=mcp, handoff=handoff,
                     dependencies=dependencies, plan=plan, session=session)
    # Only a process that ran and returned is a call: a launch refused before it started (no
    # login, no sandbox) raises above and leaves no row to skew later estimates.
    if ledger is not None:
        note_call(brain, ledger, start, response, log)
    return code


REPLY_LIMIT = 4_000_000  # read no more than this to find a usage block


def read_end(path, limit):
    """The last ``limit`` bytes of a file as text: a long event log keeps its final turns."""
    with open(path, "rb") as file:
        file.seek(max(0, os.fstat(file.fileno()).st_size - limit))
        return file.read().decode("utf-8", errors="replace")


def reply_path(brain, response, log, launcher=None):
    """Where a call's reply is: the reply file it wrote, else its log, unless the adapter's log
    is not its reply (an event stream, P2-T10); then None: the call gave no reply. An external
    launcher builds its own command and gets no reply file, so its log is always the reply."""
    from ..sandbox import Sandbox
    if response is not None and Path(response).is_file():
        return Path(response)
    external = bool(launcher) and not isinstance(launcher, Sandbox)
    return Path(log) if external or brain.adapter.reply_in_log else None


def note_call(brain, ledger, start, response, log):
    """Add one AI call to the usage ledger; a ledger problem never fails the call."""
    from ..usage import now, record_call
    end = now()
    counts = model = turns = None
    try:
        # An adapter whose log is not its reply (Codex: the event stream) counts tokens from the
        # log only: its reply is the last message, which may quote an event (PR #52's note).
        for path in (response, log) if brain.adapter.reply_in_log else (log,):
            if path is not None and Path(path).is_file() and not Path(path).is_symlink():
                # A log over the limit is read from its end, where the last turns' usage is.
                text = read_end(path, REPLY_LIMIT)
                counts = usage(brain, text)
                if counts:
                    model = reported_model(brain, text)
                    turns = brain.adapter.turns(text)
                    break
        record_call(run=ledger.get("run"), job=ledger.get("job"), role=ledger.get("role"), brain=brain,
                    start=start, end=end, counts=counts, model=model, turns=turns)
    except (OSError, ValueError, BuilderError) as exc:
        print(f"vesper: the usage ledger could not record this call: {exc}", file=sys.stderr)


def run_brain(brain, operation, launcher, trust_host, *, work, input_text, log, timeout, response=None,
              schema=None, max_turns=None, on_start=None, role=None, knowledge=None, mcp=(), handoff=None,
              dependencies=None, plan=None, session=None):
    from ..process import run_process
    from ..sandbox import Sandbox
    if not isinstance(launcher, Sandbox):
        argv = command(brain, operation, launcher, trust_host, response=response, schema=schema,
                       max_turns=max_turns, role=role)
        return run_process(argv, cwd=work, input_text=input_text, env=environment(brain, launcher), log=log,
                           timeout=timeout, on_start=on_start or (lambda _: None))
    out = None
    if response is not None:
        out = Path(response).parent / ("out-" + uuid4().hex)
        out.mkdir()
    try:
        code = launcher.run(job(brain, operation, work, out=out, schema=schema, max_turns=max_turns, role=role,
                                knowledge=knowledge, mcp=mcp, handoff=handoff, dependencies=dependencies,
                                plan=plan, session=session),
                            input_text=input_text, log=log, timeout=timeout, on_start=on_start)
        reply = out / "response.json" if out else None
        if reply and reply.is_file() and not reply.is_symlink():
            os.replace(reply, response)
        return code
    finally:
        if out:
            shutil.rmtree(out, ignore_errors=True)


def environment(brain, launcher):
    return brain.adapter.environment(launcher)


def parse_result(brain, text):
    return brain.adapter.parse_result(text)


def usage(brain, text):
    """Token usage from a reply, only for brains that report it; otherwise time only."""
    return brain.adapter.usage(text) if brain.adapter.capabilities.usage_report else None


def reported_model(brain, text):
    """The model the adapter says ran the call (P4-T0), only for brains that report usage."""
    return brain.adapter.model(text) if brain.adapter.capabilities.usage_report else None


__all__ = [
    "ADAPTERS",
    "CREDENTIALS",
    "LEGACY",
    "Brain",
    "Capabilities",
    "Selection",
    "Session",
    "arguments",
    "brain",
    "command",
    "environment",
    "job",
    "launch",
    "legacy",
    "load_settings",
    "parse_result",
    "reply_path",
    "resolve",
    "tools",
    "typed_handoff",
    "usage",
]
