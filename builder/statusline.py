"""Plan readings from Claude Code's status line (P5-T11), so nobody has to paste `/usage`.

Claude Code runs the user's ``statusLine`` command after each answer with a JSON description of the
session on stdin; for a plan login it holds ``rate_limits``: each window's ``used_percentage`` and
``resets_at`` (code.claude.com/docs/en/statusline). ``vesper setup`` offers this file as that command:

    python -I -B builder/statusline.py LEDGER [PREVIOUS COMMAND]

It reads the two rate-limit windows and nothing else, adds one reading to the usage ledger (at most one a
minute), then runs the status line that was there before with the same stdin; its output and exit code pass
through. A failure to record never disturbs the status line.

Each session shows the figures of its own last answer, so an idle session can redraw old ones at any
time. A reading taken as of now would hide the calls Vesper made since, so figures count as of when they
were first seen, and are no reading when they are not newer than what the hook or the ledger knows. Each
window is judged on its own. The status line runs only in an interactive session, never under ``claude -p``
(spike, 23 Dec 2026), so Vesper's own calls add none.
"""
import contextlib
import fcntl
import json
import os
import shlex
import sys
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

SCRIPT = Path(__file__).resolve()
FLAGS = ["-I", "-B"]
WINDOWS = {"session": ("five_hour", timedelta(hours=5)), "week": ("seven_day", timedelta(days=7))}
INTERVAL = timedelta(minutes=1)
JITTER = timedelta(minutes=5)  # two reset times this close name the same window


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def observed(data, now):
    """{limit: (percent, reset time)} for each window the input gives that has not reset yet."""
    limits = data.get("rate_limits") if isinstance(data, dict) else None
    found = {}
    for limit, (name, length) in WINDOWS.items():
        window = limits.get(name) if isinstance(limits, dict) else None
        if not isinstance(window, dict):
            continue
        percent, reset = window.get("used_percentage"), window.get("resets_at")
        if not (number(percent) and 0 <= percent <= 100 and number(reset)):
            continue
        try:
            reset = datetime.fromtimestamp(reset, UTC)
        except (OverflowError, OSError, ValueError):
            continue
        if now < reset <= now + length + timedelta(hours=1):
            found[limit] = (percent, reset)
    return found


def remembered(text):
    """The hook's memory: for each window the newest figures any session showed (``value``: percent, reset),
    when they were first ``seen`` and whether they still ``wait`` to be written; and when a reading was last
    ``written``."""
    try:
        data = json.loads(text)
        return {"windows": {limit: {"value": (item["value"][0], datetime.fromisoformat(item["value"][1])),
                                    "seen": datetime.fromisoformat(item["seen"]), "waits": bool(item["waits"])}
                            for limit, item in data["windows"].items() if limit in WINDOWS and number(item["value"][0])},
                "written": datetime.fromisoformat(data["written"]) if data["written"] else None}
    except (ValueError, KeyError, TypeError, AttributeError, IndexError):
        return {"windows": {}, "written": None}


def compare(new, last):
    """-1 when ``new`` (percent, reset) is from before ``last``: an earlier window, or less used in the same
    one; 1 when it is from after it; 0 for the same figure of the same window, which says nothing new."""
    if abs(new[1] - last[1]) > JITTER:
        return 1 if new[1] > last[1] else -1
    return (new[0] > last[0]) - (new[0] < last[0])


def compare_ledger(new, limit, rows):
    """``compare`` with the ledger's newest reading of ``limit``, whoever took it. A reading taken before the
    new figure's window can have begun is of an earlier one. A limit hit filled its window; its own reset time
    may be a guess, so a full figure, which gives the real one, is newer unless the two agree."""
    from builder import usage
    last = usage.last_reading(rows, "claude", limit)
    if last is None or usage.parse_time(last["at"]) < new[1] - WINDOWS[limit][1]:
        return 1
    if last.get("source") == "limit":
        told = usage.hit_reset(last, limit)
        return -1 if new[0] < 100 else 0 if told and abs(told - new[1]) <= JITTER else 1
    reset = usage.window_reset(usage.readings_for(rows, "claude", limit), last, limit)
    return compare(new, (last[limit], reset or new[1]))


def newer(orders):
    """The windows a set of figures says something new about, from each one's order (``compare``): one that is
    ahead shows the whole set is later, so an equal one is confirmed as of now; one that is behind is not
    believed, and never holds the others back."""
    return [limit for limit, order in orders.items() if order >= 0] if max(orders.values(), default=0) > 0 else []


def record(text, ledger, now=None):
    """Note the figures in one status-line input and, at most once a minute, add those not yet written to
    ``ledger`` as of when they were first seen; True when it added a reading."""
    now = now or datetime.now(UTC)
    try:
        found = observed(json.loads(text), now)
    except ValueError:
        return False
    if not found:
        return False
    ledger = Path(ledger)
    ledger.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(ledger.with_name(ledger.name + ".statusline"), os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(descriptor, "r+", encoding="utf-8") as stamp:
        fcntl.flock(stamp, fcntl.LOCK_EX)  # held for a moment: two sessions can redraw at once
        state = remembered(stamp.read())
        windows = state["windows"]
        for limit in newer({limit: compare(value, windows[limit]["value"]) if limit in windows else 1
                            for limit, value in found.items()}):
            windows[limit] = {"value": found[limit], "seen": now, "waits": True}
        waiting = {limit: item for limit, item in windows.items() if item["waits"]}
        if not waiting:
            return False
        due = state["written"] is None or not timedelta(0) <= now - state["written"] < INTERVAL
        added = due and add(waiting, windows, ledger)
        if due:
            for item in waiting.values():
                item["waits"] = False
        if added:
            state["written"] = now
        stamp.seek(0)
        stamp.truncate()
        json.dump({"windows": {limit: {"value": [item["value"][0], item["value"][1].isoformat()],
                                       "seen": item["seen"].isoformat(), "waits": item["waits"]}
                               for limit, item in windows.items()},
                   "written": state["written"].isoformat() if state["written"] else None}, stamp)
    return added


def add(waiting, windows, ledger):
    """Append one reading of the ``waiting`` windows the ledger holds nothing newer or equal for; True when
    it did."""
    from builder import usage
    rows = usage.entries(ledger)
    given = newer({limit: compare_ledger(item["value"], limit, rows) for limit, item in waiting.items()})
    if not given:
        return False
    # The earliest sighting: a call since then may be counted twice, never missed.
    at = min(waiting[limit]["seen"] for limit in given)
    usage.append({"kind": "reading", "account": "claude", "source": "statusline",
                  # A window not in ``resets`` carries its last value, which nothing reads for that limit.
                  **{limit: windows[limit]["value"][0] if limit in windows else 0 for limit in WINDOWS},
                  "at": at.astimezone(UTC).isoformat(timespec="seconds"),
                  "resets": {limit: waiting[limit]["value"][1].isoformat(timespec="seconds") for limit in given}}, ledger)
    return True


def main(argv):
    """The status-line command: record the reading, then become the previous status line."""
    text = sys.stdin.buffer.read()
    sys.path.insert(0, str(SCRIPT.parents[1]))  # -I leaves the checkout off the path
    with contextlib.suppress(Exception):  # a reading is never worth a broken status line
        record(text, argv[0])
    if len(argv) < 2:
        return 0
    with tempfile.TemporaryFile() as again:
        again.write(text)
        again.seek(0)
        os.dup2(again.fileno(), 0)
    os.execv("/bin/sh", ["/bin/sh", "-c", argv[1]])


# Installing ----------------------------------------------------------------------------------------

def command(ledger, previous=None):
    """The ``statusLine`` command that records into ``ledger`` and then runs ``previous``."""
    return shlex.join([sys.executable, *FLAGS, str(SCRIPT), str(ledger), *([previous] if previous else [])])


def ours(text):
    """(True, the command it wraps or None) when ``text`` is this hook, from any checkout."""
    try:
        parts = shlex.split(text)
    except ValueError:
        return False, None
    if len(parts) in (5, 6) and parts[1:3] == FLAGS and Path(parts[3]).parts[-2:] == ("builder", "statusline.py"):
        return True, parts[5] if len(parts) == 6 else None
    return False, None


def plan_install(settings, ledger):
    """What installing the hook in Claude Code's ``settings`` file would do, changing nothing:
    ``previous`` is the owner's own status-line command (kept, run by the hook), ``installed`` whether the
    hook is already there as it would be written. Settings it cannot read are refused."""
    from .contracts import BuilderError
    settings = Path(settings)
    original = settings.read_bytes() if settings.exists() else None
    try:
        data = json.loads(original) if original is not None and original.strip() else {}
    except ValueError as exc:
        raise BuilderError(f"{settings} is not valid JSON, so Vesper leaves it alone ({exc})") from None
    if not isinstance(data, dict):
        raise BuilderError(f"{settings} is not a JSON object, so Vesper leaves it alone")
    line = data.get("statusLine")
    text = line.get("command") if isinstance(line, dict) and line.get("type") == "command" else None
    if line is not None and not (isinstance(text, str) and text.strip()):
        raise BuilderError(f"{settings} has a statusLine that is not a command, so Vesper leaves it alone")
    hook, previous = ours(text) if text else (False, None)
    if text and not hook:
        previous = text
    wanted = command(ledger, previous)
    return {"settings": settings, "previous": previous, "installed": text == wanted, "original": original,
            "backup": settings.with_name(settings.name + ".before-vesper") if original is not None and not hook else None,
            "data": {**data, "statusLine": {**(line or {}), "type": "command", "command": wanted}}}


def install(plan):
    """Write what ``plan_install`` planned, once the owner said yes: every other setting kept, the file as
    it was saved beside it, and nothing written when it changed since."""
    from .contracts import BuilderError
    settings = plan["settings"]
    if (settings.read_bytes() if settings.exists() else None) != plan["original"]:
        raise BuilderError(f"{settings} changed since it was read; run vesper setup again")
    target = settings.resolve()  # a settings file linked from a dotfiles folder stays a link
    mode = target.stat().st_mode & 0o777 if target.exists() else 0o600
    if plan["backup"]:
        plan["backup"].write_bytes(plan["original"])
        os.chmod(plan["backup"], mode)
    handle, temporary = tempfile.mkstemp(prefix=".settings-", suffix=".json", dir=target.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as output:
            output.write(json.dumps(plan["data"], indent=2, ensure_ascii=False) + "\n")
        os.chmod(temporary, mode)
        os.replace(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
