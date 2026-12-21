"""The base brain adapter: what every plug for one kind of AI declares and implements.

The core never names a vendor. It asks an adapter for a worker, reviewer or consult
command, the environment that process may see, and how to read its result, and it adapts
to the adapter's declared capabilities:

- no ``strict_output``: no schema is passed; the tolerant report parser reads the reply;
- no ``usage_report``: nothing but wall time is recorded for the call;
- no ``run_shell``: no brain process gets the shell tool, even inside a sandbox.

Models (P4-T12): an adapter that accepts a model declares ``top_model``, the model a brain that
names none runs: its AI's most capable model, unless the owner chose otherwise for that AI
(Codex, 5 Dec 2026), and ``default_label`` says which. The vendor's model name lives only in the
adapter. ``top_model`` is the id the CLI reports for the call where it reports one (Claude
Code's ``modelUsage``), so a call is logged and projected under the same key.

Plan limits (P5-T9): an adapter whose CLI reports a plan limit in a way Vesper has seen defines
``limit_hit(text, now)``, which returns a ``Limit`` (``session`` or ``week``, and the reset time when the
text gives one) or None. An adapter with no recorded sample keeps ``limit_hit = None``: a call stopped
on a limit then fails as before, and ``vesper doctor`` says so for each brain on it. An adapter whose
sessions Vesper can resume names ``session_mount``, where a per-call session folder Vesper keeps is
mounted in the sandbox (``session_env`` points the CLI at it), and ``session_flags`` start or resume one.

Tools (P1-T10) come from the role (``team.PROFILES``) as names: read, edit, write, search,
shell. The core grants shell only inside a real sandbox backend and never gives a reviewer
or consultant edit or write; each adapter translates the granted names into its own flags.
"""
import os
import shutil
from typing import NamedTuple

from ..contracts import require

# What a brain gets when the core passes no tools: today's file tools, never shell.
WORKER_TOOLS = frozenset({"read", "edit", "write", "search"})
READ_TOOLS = frozenset({"read", "search"})
# Workers and reviewers on the host see only these, plus their own brain's credentials.
BASE_ENV = frozenset({"PATH", "HOME", "LANG", "LC_ALL", "TERM", "TMPDIR", "USER", "LOGNAME"})


class Limit(NamedTuple):
    """A plan limit a call stopped on (P5-T9)."""
    limit: str            # "session" or "week"
    resets_at: object     # an aware datetime, or None when the text gives no time
    text: str             # the CLI's own words


class Capabilities(NamedTuple):
    edit_files: bool      # can edit files in its workspace
    run_shell: bool       # can run commands (used only inside a sandbox, P1-T10)
    strict_output: bool   # can be held to a JSON Schema
    model_select: bool    # accepts a model choice
    effort_select: bool   # accepts an effort choice
    usage_report: bool    # reports tokens or usage per call
    sandbox_login: tuple  # ("env", NAME) or ("file", PATH mounted read-only) inside the sandbox
    mcp_servers: bool = False  # can be given MCP servers per call (P4-T2; used only inside a sandbox)
    # starts Vesper's hand-off server for a worker and calls submit_handoff (P4-T9; sandbox only)
    typed_handoff: bool = False


class Adapter:
    """One kind of brain. Subclasses set the class attributes and build the commands."""
    name = ""             # the adapter name used in config: [brains.X] use = "<name>"
    binary = ""           # the agent CLI; a launcher receives this name and builds its own command
    capabilities = None
    credentials = ()      # host variables that carry this brain's login (never given to gates)
    sandbox_hosts = ()    # the only hosts the brain may reach from the sandbox (HTTPS, through a proxy)
    sandbox_env = ()      # (name, value) pairs set inside the sandbox
    top_model = None      # the model a brain that names none runs (P4-T12); only with model_select
    default_label = "the top model"  # what top_model is, in setup, doctor and the plan sheet
    login_help = ""       # how to create the sandbox login named by capabilities.sandbox_login
    install_help = ""     # how to install the CLI on this machine
    # `vesper doctor` runs ``binary *help_command`` and checks that every flag the adapter's
    # commands use is still listed, except ``hidden_flags``: accepted but not in the help text.
    help_command = ("--help",)
    hidden_flags = ()
    # When a call that may write a reply file (reviewer, consult) leaves none, its log is the
    # reply. False for an adapter whose log is something else (Codex's event stream, P2-T10).
    reply_in_log = True
    # P5-T9: ``limit_hit(text, now)`` -> Limit or None, from a stopped call's log; None: no recorded
    # sample, so a limit fails the call as before.
    limit_hit = None
    # P5-T9: the sandbox path of the CLI's per-call session folder, and the variables naming it; None:
    # Vesper cannot resume this CLI's sessions, so a kept call continues in a fresh session.
    session_mount = None
    session_env = ()
    # What a kept session folder keeps before it is resumed (its transcripts); everything else the
    # call left there (settings, hooks) is removed, so a resumed call loads nothing the worker wrote.
    session_keep = ()

    def session_flags(self, session_id, resume):
        """The flags that start session ``session_id`` (``resume`` False) or continue it."""
        return []

    def session_id(self, text):
        """The session id a call reports in its log or reply, or None."""
        return

    def executable(self):
        found = shutil.which(self.binary)
        require(found, f"Brain executable not found for adapter {self.name}: {self.binary}")
        return found

    # Every command takes ``program``: the CLI to start. None means this machine's
    # executable; the sandbox passes the bare name found on the image's PATH.
    # ``tools`` is the set of granted tool names (see the module docstring); "shell" in it
    # means the brain may run any command, which the core allows only inside a sandbox.
    # ``mcp`` is the role's MCP servers (``mcp.Server``), given only to an adapter that declares
    # ``mcp_servers`` and only inside a sandbox (P4-T2); reviewers never get any.
    def worker_command(self, *, model=None, effort=None, max_turns=20, program=None, tools=WORKER_TOOLS, mcp=()):
        """Edit the approved paths in the workspace (the current directory); prompt on stdin."""
        raise NotImplementedError

    def reviewer_command(self, *, response=None, schema=None, model=None, effort=None, max_turns=20,
                         program=None, tools=READ_TOOLS):
        """Read-only review of the copy in the current directory. ``response`` is a file the
        brain may write its final reply to; ``schema`` is given only to strict-output brains."""
        raise NotImplementedError

    def consult_command(self, *, response=None, model=None, effort=None, max_turns=20, program=None,
                        tools=READ_TOOLS, mcp=()):
        """Read-only consultation that returns a handoff as text."""
        raise NotImplementedError

    def parse_result(self, text):
        """Decode a reviewer reply into the report object (tolerant of prose and fences)."""
        from ..review_gate import decode_provider_report
        return decode_provider_report(text)

    def summary(self, text, whole=False):
        """The human-readable part of a worker's output (for failure reasons and the log).
        ``whole`` says the text is the whole log, not a tail read that may start mid-line."""
        return text

    def usage(self, text):
        """Token counts from a call's reply file or log, or None. Called only when ``usage_report``."""
        return

    def model(self, text):
        """The model that ran the call, from the same reply or log as ``usage``, or None when the
        adapter does not say (P4-T0). The ledger uses it when the brain names no model."""
        return

    def turns(self, text):
        """The agent turns the call took, from the same reply or log as ``usage``, or None when the
        adapter does not say. A stage smoke's budget counts them (P5-T22)."""
        return

    def environment(self, launcher, environ=None):
        """The variables the brain's process sees. A launcher logs in on its own side."""
        environ = os.environ if environ is None else environ
        keys = BASE_ENV if launcher else BASE_ENV | set(self.credentials)
        return {key: value for key, value in environ.items() if key in keys}
