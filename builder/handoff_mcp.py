"""The typed worker hand-off (P4-T9): a standard-library MCP server over stdio with one tool.

A worker's hand-off used to be free text in its final message, its labelled claims found with
regular expressions (``providers.handoff_claims``), and each brain has its own output mode. Claude
Code and Codex can both call MCP tools, so this one local tool gives them the same typed hand-off
(owner, 23 Nov 2026, after P3-G; 00-context, "Reuse before building").

    python3 -I -B handoff_mcp.py OUTPUT

speaks JSON-RPC 2.0 on stdin and stdout, one message per line (the MCP stdio transport):
``initialize``, ``ping``, ``tools/list`` and ``tools/call``. Its one tool, ``submit_handoff``,
takes a summary, labelled claims (text, label, evidence), and optionally the changed paths and a
blocker; it checks them and writes them as JSON to OUTPUT, the one path it was started with. A
later valid call replaces the file. Invalid input is refused with a JSON-RPC error and writes
nothing. The server has no other tool, reads no file, and opens no connection. (``read``, below,
is the runner's; the server never calls it.) The schema has no
reasoning, thinking or notes field: workers write no reasoning note (P3-T1b, finding 65).

The sandbox mounts this file read-only at /opt/vesper/handoff_mcp.py and the attempt's hand-off
folder at /handoff, and the brain CLI starts the server for a worker only (``brains.job``). The
runner reads the file with ``read``, which checks it again: a worker with a shell can write the
folder itself. The module imports only the standard library and nothing from ``builder``, so it
runs alone in the sandbox.
"""
import json
import os
import stat
import sys

NAME = "vesper_handoff"
TOOL = "submit_handoff"
VERSION = "1"
# Oldest first; a client asking for another version gets the newest, and decides.
PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
LABELS = ("verified", "inferred", "assumed")
SUMMARY_LIMIT = 2000
CLAIMS_LIMIT = 60       # as many claims as the text path keeps (providers.CLAIMS_LIMIT)
# A claim reaches the reviewer as "TEXT [LABEL: EVIDENCE]", at most 493 characters: within the
# text path's 500 (providers.CLAIM_LENGTH), so a typed claim is never cut.
TEXT_LIMIT = 300
EVIDENCE_LIMIT = 180
CHANGED_LIMIT = 200
PATH_LIMIT = 300
BLOCKED_LIMIT = 1000
MESSAGE_LIMIT = 1_000_000  # characters in one JSON-RPC message
FILE_LIMIT = 200_000       # bytes of handoff.json the runner reads

INVALID_REQUEST, NO_METHOD, INVALID_PARAMS, PARSE_ERROR, FAILED = -32600, -32601, -32602, -32700, -32603

SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "minLength": 1, "maxLength": SUMMARY_LIMIT,
                    "description": "What you did, in a few sentences."},
        "claims": {
            "type": "array", "maxItems": CLAIMS_LIMIT,
            "description": "Each factual claim about your work, one per item, for the independent reviewer.",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "minLength": 1, "maxLength": TEXT_LIMIT,
                             "description": "The claim."},
                    "label": {"type": "string", "enum": list(LABELS),
                              "description": "verified: you checked it (say how in evidence); inferred: it "
                                             "follows from what you checked; assumed: you did not check it."},
                    "evidence": {"type": "string", "maxLength": EVIDENCE_LIMIT,
                                 "description": "The command and its result, or the file you read; may be "
                                                "empty for an assumed claim."},
                },
                "required": ["text", "label", "evidence"],
                "additionalProperties": False,
            },
        },
        "changed": {"type": "array", "maxItems": CHANGED_LIMIT,
                    "items": {"type": "string", "minLength": 1, "maxLength": PATH_LIMIT},
                    "description": "The workspace paths you changed."},
        "blocked": {"type": "string", "minLength": 1, "maxLength": BLOCKED_LIMIT,
                    "description": "Only when you could not finish: what stopped you."},
    },
    "required": ["summary", "claims"],
    "additionalProperties": False,
}
DESCRIPTION = ("Hand off your finished job to Vesper: a short summary and each factual claim about your work, "
               "labelled verified, inferred or assumed, with its evidence. Call it once, at the end.")


class Invalid(ValueError):
    """Input the tool refuses."""


def text(value, field, limit, empty=False):
    if not isinstance(value, str):
        raise Invalid(f"{field} must be a string")
    value = value.strip()
    if not value and not empty:
        raise Invalid(f"{field} must not be empty")
    if len(value) > limit:
        raise Invalid(f"{field} is longer than {limit} characters")
    return value


def fields(value, where, allowed, required):
    if not isinstance(value, dict):
        raise Invalid(f"{where} must be an object")
    extra = sorted(set(value) - set(allowed))
    if extra:
        raise Invalid(f"{where} has unknown field {', '.join(map(str, extra))} (allowed: {', '.join(allowed)})")
    missing = [name for name in required if name not in value]
    if missing:
        raise Invalid(f"{where} needs {', '.join(missing)}")


def validate(arguments):
    """The hand-off as written, checked against SCHEMA (strings stripped); raises Invalid."""
    fields(arguments, "the hand-off", tuple(SCHEMA["properties"]), SCHEMA["required"])
    claims = arguments["claims"]
    if not isinstance(claims, list):
        raise Invalid("claims must be a list")
    if len(claims) > CLAIMS_LIMIT:
        raise Invalid(f"claims has more than {CLAIMS_LIMIT} items")
    handoff = {"summary": text(arguments["summary"], "summary", SUMMARY_LIMIT), "claims": []}
    for number, claim in enumerate(claims, 1):
        where = f"claim {number}"
        fields(claim, where, ("text", "label", "evidence"), ("text", "label", "evidence"))
        if claim["label"] not in LABELS:
            raise Invalid(f"{where}: label must be one of {', '.join(LABELS)}")
        handoff["claims"].append({"text": text(claim["text"], f"{where} text", TEXT_LIMIT),
                                  "label": claim["label"],
                                  "evidence": text(claim["evidence"], f"{where} evidence", EVIDENCE_LIMIT, True)})
    if "changed" in arguments:
        changed = arguments["changed"]
        if not isinstance(changed, list) or len(changed) > CHANGED_LIMIT:
            raise Invalid(f"changed must be a list of at most {CHANGED_LIMIT} paths")
        handoff["changed"] = [text(path, "a changed path", PATH_LIMIT) for path in changed]
    if "blocked" in arguments:
        handoff["blocked"] = text(arguments["blocked"], "blocked", BLOCKED_LIMIT)
    return handoff


def one_line(value):
    return " ".join(value.split())


def claim_lines(handoff):
    """Each claim as the reviewer gets it, in the text path's shape: "TEXT [LABEL: EVIDENCE]"."""
    lines = []
    for claim in handoff["claims"]:
        evidence = one_line(claim["evidence"])
        lines.append(f"{one_line(claim['text'])} [{claim['label']}{': ' + evidence if evidence else ''}]")
    return lines


def write(path, handoff):
    """Write the hand-off to ``path`` only: never through a symlink, never another file."""
    data = json.dumps(handoff, indent=2).encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o644)
    with os.fdopen(descriptor, "wb") as file:
        file.write(data)


def read(path):
    """(hand-off, None) from a handoff.json, (None, None) when there is none, or (None, problem).
    Only a regular file is read: the worker can put anything at the path, and opening a FIFO would
    block the runner (review round 1 on PR #103). It is opened without following a symlink and
    without blocking, then checked again on the open file, so a swap in between changes nothing."""
    try:
        try:
            found = os.lstat(path)
        except FileNotFoundError:
            return None, None
        if stat.S_ISLNK(found.st_mode):
            return None, "handoff.json is a symlink"
        if not stat.S_ISREG(found.st_mode):
            return None, "handoff.json is not a regular file"
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(descriptor, "rb") as file:
            if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                return None, "handoff.json is not a regular file"
            raw = file.read(FILE_LIMIT + 1)
        if len(raw) > FILE_LIMIT:
            return None, f"handoff.json is too large (over {FILE_LIMIT} bytes)"
        return validate(json.loads(raw.decode("utf-8"))), None
    except Invalid as exc:
        return None, str(exc)
    except (OSError, ValueError, RecursionError) as exc:
        return None, f"handoff.json could not be read: {exc}"


def error(ident, code, message):
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": code, "message": message}}


class Server:
    def __init__(self, output):
        self.output = output

    def handle(self, message):
        """The reply to one decoded message, or None for a notification."""
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" \
                or not isinstance(message.get("method"), str):
            ident = message.get("id") if isinstance(message, dict) else None
            return error(ident if isinstance(ident, (str, int)) else None, INVALID_REQUEST, "Invalid request")
        if "id" not in message:
            return None  # a notification (notifications/initialized, cancelled): nothing to answer or do
        ident, method = message["id"], message["method"]
        params = message.get("params") if isinstance(message.get("params"), dict) else {}
        if method == "initialize":
            asked = params.get("protocolVersion")
            return {"jsonrpc": "2.0", "id": ident, "result": {
                "protocolVersion": asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[-1],
                "capabilities": {"tools": {}}, "serverInfo": {"name": NAME, "version": VERSION}}}
        if method == "ping":
            return {"jsonrpc": "2.0", "id": ident, "result": {}}
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": ident, "result": {
                "tools": [{"name": TOOL, "description": DESCRIPTION, "inputSchema": SCHEMA}]}}
        if method == "tools/call":
            return self.call(ident, params)
        return error(ident, NO_METHOD, f"Method not found: {method}")

    def call(self, ident, params):
        if params.get("name") != TOOL:
            return error(ident, INVALID_PARAMS, f"Unknown tool: {params.get('name')}; the only tool is {TOOL}")
        try:
            handoff = validate(params.get("arguments", {}))
        except Invalid as exc:
            return error(ident, INVALID_PARAMS, f"Invalid hand-off: {exc}")
        try:
            write(self.output, handoff)
        except OSError as exc:
            return error(ident, FAILED, f"The hand-off could not be written: {exc.strerror or exc}")
        count = len(handoff["claims"])
        return {"jsonrpc": "2.0", "id": ident, "result": {
            "content": [{"type": "text", "text": f"Hand-off recorded: {count} claim{'' if count == 1 else 's'}."}],
            "isError": False}}


def serve(output, stdin, stdout):
    server = Server(output)
    while True:
        line = stdin.readline(MESSAGE_LIMIT + 1)
        if not line:
            return
        if len(line) > MESSAGE_LIMIT and not line.endswith("\n"):
            while line and not line.endswith("\n"):  # drop the rest of an over-long message
                line = stdin.readline(MESSAGE_LIMIT)
            reply = error(None, PARSE_ERROR, f"Message longer than {MESSAGE_LIMIT} characters")
        elif not line.strip():
            continue
        else:
            try:
                reply = server.handle(json.loads(line))
            except (ValueError, RecursionError):
                reply = error(None, PARSE_ERROR, "Parse error")
        if reply is not None:
            stdout.write(json.dumps(reply, separators=(",", ":")) + "\n")
            stdout.flush()


def main(argv):
    if len(argv) != 1 or not argv[0]:
        sys.stderr.write("usage: handoff_mcp.py OUTPUT\n")
        return 2
    # JSON-RPC over stdio is UTF-8 whatever the locale. A line that is not UTF-8 decodes to
    # replacement characters, so it is a parse error and the server goes on (review round 2 on PR #103).
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.reconfigure(encoding="utf-8")
    serve(argv[0], sys.stdin, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
