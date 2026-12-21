"""Claude Code (``claude``). Flags checked against Claude Code 2.1.81 ``claude --help``:
``-p`` (print, prompt on stdin), ``--tools``/``--allowedTools``, ``--permission-mode``,
``--strict-mcp-config``/``--mcp-config``, ``--max-turns``, ``--output-format json``,
``--json-schema``, ``--model``, ``--effort`` (low, medium, high, max).

Tools (P1-T10): read is ``Read``, edit ``Edit``, write ``Write``, search ``Glob,Grep`` and
shell ``Bash``. ``--tools`` limits the built-in tools to that list and ``--allowedTools``
lets them run without a prompt.

``vesper doctor`` (P1-T11) checks these flags against ``claude --help``. ``--max-turns`` is
accepted but not listed there (Claude Code 2.1.327, the image's pinned version), so it is
declared hidden. ``--restricted`` is listed there, but Claude Code 2.1.81 rejects it
("unknown option"), so a host CLI that old fails ``vesper doctor`` (finding 37).

Usage (P2-T3, P4-T0): ``--output-format json`` ends with a result object whose ``usage`` block
holds ``input_tokens``, ``cache_creation_input_tokens``, ``cache_read_input_tokens`` and
``output_tokens``, and whose ``modelUsage`` maps each model the call used (a helper model can
sit beside the main one) to its ``inputTokens``, ``outputTokens``, ``cacheReadInputTokens`` and
``cacheCreationInputTokens`` (Claude Code 2.1.327). The call's model is the one with the most
weighted tokens (cache reads at ``usage.CACHE_READ_WEIGHT``).

Typed hand-off (P4-T9): a sandboxed worker gets Vesper's hand-off server in ``--mcp-config``
and its tools in ``--allowedTools`` (``mcp__vesper_handoff``), like any role server. Live on
Claude Code 2.1.327 in the Docker sandbox (6 Dec 2026), a worker called ``submit_handoff`` once.

Plan limits (P5-T9): a call that reaches a plan limit ends with exit 1 and the result text "You've
hit your session limit · resets 3:45pm" (P4-G saw "You've hit your 5-hour limit · resets 6:10pm
(UTC)"); no documented JSON code or timestamp. ``limit_hit`` reads it: a weekly limit says "week", any
other is the session window; a time with no zone is local time; a date ("Dec 24, 5pm") is read when
given. The result must be the message itself, so a worker's report that quotes it is not a limit.

Sessions (P5-T9): inside a sandbox each worker call gets its own session folder, mounted at
``/session`` with ``CLAUDE_CONFIG_DIR`` pointing there, so the transcript outlives the container
(its home is a tmpfs). A call starts with ``--session-id <uuid>`` and a resumed one passes
``--resume <uuid>`` with the same tool flags (``claude --help``, 2.1.352). The user's own config
folder is never mounted, read or copied.

Inside a sandbox it logs in with ``CLAUDE_CODE_OAUTH_TOKEN`` from ``claude setup-token``:
the Mac keeps the normal login in the Keychain, which a sandbox cannot reach.
"""
import json
import re
from datetime import UTC, datetime, timedelta

from .base import READ_TOOLS, WORKER_TOOLS, Adapter, Capabilities, Limit

# Each Vesper tool name as Claude Code tools, in a fixed order.
NAMES = (("read", ("Read",)), ("edit", ("Edit",)), ("write", ("Write",)), ("search", ("Glob", "Grep")),
         ("shell", ("Bash",)))


# Token fields of one model in ``modelUsage`` (cost and window fields are left out).
MODEL_TOKENS = ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")


def result_object(text):
    """The result object of ``--output-format json``: the whole text, else the last line that is one."""
    for candidate in (text, *reversed(text.splitlines())):
        try:
            data = json.loads(candidate)
        except (ValueError, RecursionError):
            continue
        if isinstance(data, dict) and isinstance(data.get("result"), str):
            return data
    return None


HIT = re.compile(r"You(?:'|’)ve hit your ([A-Za-z0-9 -]{0,40}?) ?limit\b([^\n\"]*)", re.IGNORECASE)
RESETS = re.compile(r"resets\s+(?:(?P<month>[A-Za-z]{3,9})\.?\s+(?P<day>\d{1,2}),?\s+(?:at\s+)?)?"
                    r"(?P<hour>\d{1,2})(?::(?P<minute>\d{2}))?\s*(?P<half>[ap]\.?m\.?)?"
                    r"(?:\s*\((?P<zone>[^)]{1,64})\))?", re.IGNORECASE)
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


# Old zone names a Mac still uses (Claude Code prints the system's own, e.g. "Asia/Calcutta"), which
# Linux distributions moved to a separate package (Ubuntu's tzdata-legacy): their current names.
LEGACY_ZONES = {"Asia/Calcutta": "Asia/Kolkata", "Asia/Saigon": "Asia/Ho_Chi_Minh", "Asia/Katmandu": "Asia/Kathmandu",
                "Asia/Rangoon": "Asia/Yangon", "Asia/Dacca": "Asia/Dhaka", "Europe/Kiev": "Europe/Kyiv",
                "America/Buenos_Aires": "America/Argentina/Buenos_Aires", "Pacific/Truk": "Pacific/Chuuk",
                "US/Eastern": "America/New_York", "US/Central": "America/Chicago", "US/Mountain": "America/Denver",
                "US/Pacific": "America/Los_Angeles", "US/Alaska": "America/Anchorage", "US/Hawaii": "Pacific/Honolulu"}
UNKNOWN_ZONE = object()


def zone_of(name, now):
    """The time zone a limit message names: UTC, an IANA name (an old name by its current one), this
    machine's local zone when it names none, or UNKNOWN_ZONE for a name this machine cannot load (then
    the reset time is unknown, never guessed as local time)."""
    if not name:
        return now.astimezone().tzinfo
    name = name.strip()
    if name.upper() in ("UTC", "GMT"):
        return UTC
    from zoneinfo import ZoneInfo
    for candidate in dict.fromkeys((name, LEGACY_ZONES.get(name, name))):
        try:
            return ZoneInfo(candidate)
        except (ValueError, KeyError, OSError):
            continue
    return UNKNOWN_ZONE


def reset_time(text, now):
    """When a limit message says the window resets, as an aware datetime after ``now``, or None."""
    match = RESETS.search(text)
    if not match:
        return None
    hour, minute = int(match["hour"]), int(match["minute"] or 0)
    half = (match["half"] or "").replace(".", "").lower()
    if half:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if half == "pm" else 0)
    if hour > 23 or minute > 59:
        return None
    zone = zone_of(match["zone"], now)
    if zone is UNKNOWN_ZONE:
        return None
    here = now.astimezone(zone)
    try:
        if match["month"]:
            month = MONTHS.index(match["month"][:3].lower()) + 1
            when = here.replace(month=month, day=int(match["day"]), hour=hour, minute=minute, second=0,
                                microsecond=0)
            if when < here - timedelta(days=1):
                when = when.replace(year=when.year + 1)
        else:
            when = here.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if when <= here - timedelta(minutes=10):  # a time that has only just passed is today's
                when += timedelta(days=1)
    except ValueError:  # an unknown month, or a day the month does not have
        return None
    return when.astimezone(UTC)


def limit_message(text, now):
    """A ``Limit`` from Claude Code's words, or None."""
    match = HIT.search(text)
    if not match:
        return None
    kind = "week" if "week" in match.group(1).lower() else "session"
    return Limit(kind, reset_time(match.group(2), now), match.group(0).strip())


def mcp_config(servers):
    """``--mcp-config`` JSON: a stdio server as command and args, a hosted one as an http URL."""
    entries = {server.name: ({"type": "http", "url": server.url} if server.url else
                             {"command": server.command[0], "args": list(server.command[1:])})
               for server in servers}
    return json.dumps({"mcpServers": entries}, separators=(",", ":"))


def tool_list(tools, read_only=False):
    granted = set(tools) - ({"edit", "write"} if read_only else set())
    return ",".join(name for tool, names in NAMES if tool in granted for name in names)


class ClaudeCode(Adapter):
    name = "claude-code"
    binary = "claude"
    capabilities = Capabilities(edit_files=True, run_shell=True, strict_output=True, model_select=True,
                                effort_select=True, usage_report=True,
                                sandbox_login=("env", "CLAUDE_CODE_OAUTH_TOKEN"), mcp_servers=True,
                                typed_handoff=True)
    credentials = ("ANTHROPIC_API_KEY", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_OAUTH_TOKEN")
    sandbox_hosts = ("api.anthropic.com",)
    sandbox_env = (("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC", "1"), ("DISABLE_AUTOUPDATER", "1"))
    # Opus 5.5 (owner, 5 Dec 2026). The full id, as `--model` takes it and `modelUsage` reports it.
    top_model = "claude-opus-5-5"
    login_help = ("run `claude setup-token` once, then store the token: security add-generic-password "
                  "-s vesper-relay -a CLAUDE_CODE_OAUTH_TOKEN -w (or add it to ~/.config/vesper/secrets.env)")
    install_help = "npm install -g @anthropic-ai/claude-code"
    hidden_flags = ("--max-turns",)
    session_mount = "/session"
    session_env = (("CLAUDE_CONFIG_DIR", "/session"),)
    session_keep = ("projects",)  # the transcripts; settings, hooks and the rest are dropped before a resume

    def session_flags(self, session_id, resume):
        return ["--resume" if resume else "--session-id", session_id]

    def session_id(self, text):
        data = result_object(text)
        value = data.get("session_id") if data else None
        return value if isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F-]{8,64}", value) else None

    def limit_hit(self, text, now=None):
        """The plan limit a stopped call reported (P5-T9). With a result object, its result must be the
        message; with none (text on stderr), one of the log's last lines must hold it."""
        now = now or datetime.now(UTC)
        data = result_object(text)
        if data is not None:
            said = data["result"].strip()
            return limit_message(said, now) if HIT.match(said) else None
        for line in text.splitlines()[-20:]:
            if HIT.match(line.strip()):
                return limit_message(line.strip(), now)
        return None

    def command(self, tools, output, model, effort, max_turns, program, mcp=()):
        choice = (["--model", model] if model else []) + (["--effort", effort] if effort else [])
        # dontAsk denies every tool without an allow rule. --tools limits the built-in tools only;
        # each granted MCP server's tools are allowed by its ``mcp__<name>`` rule (P4-T2).
        allowed = ",".join((tools, *(f"mcp__{server.name}" for server in mcp)))
        return [program or self.executable(), "--restricted", "-p", "--strict-mcp-config", "--mcp-config",
                mcp_config(mcp), "--permission-mode", "dontAsk", "--tools", tools,
                "--allowedTools", allowed, "--max-turns", str(max_turns), *output, *choice]

    def worker_command(self, *, model=None, effort=None, max_turns=20, program=None, tools=WORKER_TOOLS, mcp=()):
        # JSON output carries a usage block for the ledger (P2-T3); summary() keeps the human text.
        return self.command(tool_list(tools), ["--output-format", "json"], model, effort, max_turns, program, mcp)

    def summary(self, text, whole=False):
        """The result text of ``--output-format json``. The log holds stderr too, so a whole-log
        parse failing falls back to the last line that is a result object (P3-T1: the worker's
        hand-off's labelled claims are read from it)."""
        data = result_object(text)
        return data["result"] if data else text

    def reviewer_command(self, *, response=None, schema=None, model=None, effort=None, max_turns=20,
                         program=None, tools=READ_TOOLS):
        output = ["--output-format", "json"]
        if schema is not None:
            output += ["--json-schema", json.dumps(schema, separators=(",", ":"))]
        return self.command(tool_list(tools, read_only=True), output, model, effort, max_turns, program)

    def consult_command(self, *, response=None, model=None, effort=None, max_turns=20, program=None,
                        tools=READ_TOOLS, mcp=()):
        return self.command(tool_list(tools, read_only=True), [], model, effort, max_turns, program, mcp)

    def model(self, text):
        """The model in ``modelUsage`` with the most weighted tokens, or None (P4-T0)."""
        from ..usage import CACHE_READ_WEIGHT
        data = result_object(text)
        models = data.get("modelUsage") if data else None
        if not isinstance(models, dict):
            return None

        def weight(counts):
            return sum(value * (CACHE_READ_WEIGHT if key == "cacheReadInputTokens" else 1)
                       for key, value in counts.items() if key in MODEL_TOKENS and type(value) is int)
        found = [(weight(counts), name) for name, counts in models.items()
                 if isinstance(name, str) and name and isinstance(counts, dict)]
        return max(found)[1] if found else None

    def turns(self, text):
        """``num_turns`` of the result object, or None (P5-T22)."""
        data = result_object(text)
        value = data.get("num_turns") if data else None
        return value if type(value) is int and value >= 0 else None

    def usage(self, text):
        try:
            data = json.loads(text)
        except (ValueError, RecursionError):
            return None
        counts = data.get("usage") if isinstance(data, dict) else None
        if not isinstance(counts, dict):
            return None
        # Token counts only: Vesper never estimates in dollars.
        return {key: value for key, value in counts.items()
                if key.endswith("tokens") and type(value) is int} or None
