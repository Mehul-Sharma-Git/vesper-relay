"""MCP servers per role (P4-T2), from the personal config.

Every brain call starts with an empty, strict MCP server list. A role may get named servers:

    [mcp.servers.mobbin]                 # a server: a command (stdio) or an https URL (hosted)
    url = "https://mcp.mobbin.com/mcp"
    [mcp.roles]
    designer = ["shadcn", "motion", "mobbin"]   # replaces the built-in list for that role

Built in: ``shadcn`` (``npx shadcn mcp``; it also reaches the Kokonut UI, Bklit and React Aria
registries through the shadcn registry index) and ``motion`` (Motion's free hosted server; the
``motion-ai`` npm package is only an installer that points agents at this URL). The designer
gets both by default; every other role gets none until the owner names some. Mobbin and any
other server exist only when the owner configures them. Reviewers never get servers.

Servers run inside the sandbox only: the brain CLI starts them in the container, and their
hosts join the brain's proxy allowlist. On the host or through an external launcher a brain
gets no servers (the core adapts, as it does for shell). An adapter declares
``capabilities.mcp_servers``; one without it (Gemini CLI, which reads servers only from its
settings file) gets none.
"""
import re
from typing import NamedTuple
from urllib.parse import urlsplit

from ..contracts import require

# Pinned like the image's CLIs (shadcn 4.24.1, npm, read 2026-12-05).
SHADCN = "shadcn@4.24.1"


class Server(NamedTuple):
    name: str
    command: tuple = ()   # a stdio server: argv, the program a bare name on the image's PATH
    url: str | None = None  # a hosted server (streamable HTTP)
    hosts: tuple = ()     # what it reaches through the proxy (HTTPS only)


BUILTIN = {
    "shadcn": Server("shadcn", ("npx", "-y", SHADCN, "mcp"),
                     hosts=("registry.npmjs.org", "ui.shadcn.com", "kokonutui.com", "ui.bklit.com",
                            "react-aria.adobe.com")),
    "motion": Server("motion", url="https://mcp.motion.dev", hosts=("mcp.motion.dev",)),
}
ROLE_DEFAULTS = {"designer": ("shadcn", "motion")}
# The typed hand-off (P4-T9): ``builder/handoff_mcp.py`` mounted read-only, writing only to the
# attempt's hand-off folder. ``brains.job`` adds it for a worker on a ``typed_handoff`` adapter;
# it is never a role server, so the config can neither define nor hand out its name.
HANDOFF_SCRIPT = "/opt/vesper/handoff_mcp.py"
HANDOFF_DIR = "/handoff"
HANDOFF = Server("vesper_handoff", ("python3", "-I", "-B", HANDOFF_SCRIPT, f"{HANDOFF_DIR}/handoff.json"))
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")
HOST = re.compile(r"[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")
PROGRAM = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._+-]{0,127}")


def configured(settings):
    """Every server: the built-in ones, then [mcp.servers.NAME] tables from the config."""
    servers = dict(BUILTIN)
    names = sorted({key.split(".")[2] for key in settings if key.startswith("mcp.servers.")
                    and len(key.split(".")) >= 3})
    for name in names:
        prefix = f"mcp.servers.{name}."
        fields = {key[len(prefix):]: value for key, value in settings.items() if key.startswith(prefix)}
        require(NAME.fullmatch(name), f"mcp.servers.{name}: a server name is letters, digits, _ and -")
        require(name != HANDOFF.name, f"mcp.servers.{name}: the name is reserved for Vesper's hand-off tool")
        unknown = sorted(set(fields) - {"command", "url", "hosts"})
        require(not unknown, f"mcp.servers.{name}: unknown key {', '.join(unknown)} (use command or url, and hosts)")
        require(("command" in fields) != ("url" in fields),
                f"mcp.servers.{name} needs exactly one of command (a stdio server) or url (a hosted server)")
        hosts = fields.get("hosts", [])
        require(isinstance(hosts, list) and all(isinstance(host, str) and HOST.fullmatch(host) for host in hosts),
                f"mcp.servers.{name}.hosts must list plain host names")
        if "command" in fields:
            command = fields["command"]
            require(isinstance(command, list) and command and all(isinstance(arg, str) and arg and "\0" not in arg
                                                                 for arg in command),
                    f"mcp.servers.{name}.command must be a list of argument strings")
            require(PROGRAM.fullmatch(command[0]),
                    f"mcp.servers.{name}.command must start with a bare program name on the sandbox PATH, "
                    f"not a path: {command[0]!r}")
            servers[name] = Server(name, tuple(command), hosts=tuple(hosts))
        else:
            url = fields["url"]
            parts = urlsplit(url) if isinstance(url, str) else None
            require(parts and parts.scheme == "https" and parts.hostname and HOST.fullmatch(parts.hostname),
                    f"mcp.servers.{name}.url must be an https URL")
            servers[name] = Server(name, url=url, hosts=tuple(dict.fromkeys((parts.hostname, *hosts))))
    return servers


def servers_for(role, settings):
    """The servers one role gets: [mcp.roles] ROLE in the config, else the built-in default."""
    servers = configured(settings)
    chosen = settings.get(f"mcp.roles.{role}", ROLE_DEFAULTS.get(role, ()))
    return tuple(servers[name] for name in chosen)


def validate(values):
    """Config check: every [mcp.roles] entry names a known role (never the reviewer) and known servers."""
    from ..team import PROFILES
    servers = configured(values)
    for key, value in values.items():
        section, *rest = key.split(".")
        if section != "mcp":
            continue
        require(rest and rest[0] in ("servers", "roles"), f"{key}: use [mcp.servers.NAME] or [mcp.roles]")
        if rest[0] != "roles":
            continue
        require(len(rest) == 2 and rest[1] in PROFILES,
                f"{key}: [mcp.roles] keys are role names (" + ", ".join(PROFILES) + ")")
        require(rest[1] != "reviewer", f"{key}: reviewers never get MCP servers")
        require(isinstance(value, list) and all(isinstance(name, str) for name in value)
                and len(value) == len(set(value)), f"{key} must list distinct server names")
        unknown = [name for name in value if name not in servers]
        require(not unknown, f"{key} names unknown MCP server {', '.join(unknown)}; define [mcp.servers.NAME]")


def hosts(servers):
    return tuple(host for server in servers for host in server.hosts)
