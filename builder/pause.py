"""A plan limit is a pause (P5-T9, owner 11 Dec 2026).

A call that stops on a plan limit (its adapter's ``limit_hit`` reads the CLI's words) is never a failed
attempt and never a reviewer's verdict: the run or planning round pauses with ``resets_at`` (the time
the message gives, else the guard's ``next_reset``, else unknown), the work done so far is kept, and the
next ``run`` (or the same planning command) resumes it. The hit is recorded in the usage ledger as a
reading of 100 % for that limit, which the reserve guard reads until the reset.

Resuming: in a sandbox the CLI's session folder is kept beside the work, so a resumed call continues
the same session (``--resume``, the same tool flags, a short prompt) while its transcript is small
enough to be cheaper than a fresh start (``RESUME_BYTES``). Otherwise, on the host (whose session
files are the user's own, never read) and on an adapter with no session support, a fresh session gets
the kept workspace, its diff against the start and the last summary. Either way the gates, scope
checks, dependency check and independent review run on what the call finally hands off.

``wait_for`` sleeps until the reset plus ``WAIT_MARGIN`` (``--wait``), or with no reset time until a
fresh plan reading arrives; it never retries a call in a loop.
"""
import difflib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from .contracts import BuilderError, fingerprint, inventory, require

WAIT_MARGIN = timedelta(minutes=2)
READING_POLL = 60  # seconds between looks for a fresh reading when no reset time is known
SLEEP_STEP = 300  # the longest single sleep, so a moved clock (a sleeping Mac) is noticed
# A kept session whose transcript is larger than this costs more to resume than a fresh start that is
# given the kept files: a resumed call re-reads the whole transcript as its context.
RESUME_BYTES = 1_500_000
SUMMARY_LIMIT = 3000
DIFF_LIMIT = 20_000
LOG_LIMIT = 200_000
ROUNDS = "rounds"  # kept planning rounds, under the run's control folder
RESUME_PROMPT = ("The plan limit has reset; continue the task where you stopped. Your files are as you left "
                 "them. Finish the task exactly as first asked, then hand off as instructed.\n")


class LimitReached(BuilderError):
    """A call stopped on a plan limit: a pause, never a failure. ``pause`` says when to resume."""

    def __init__(self, pause):
        super().__init__(pause["message"])
        self.pause = pause


def stopped(brain, code, log, now=None):
    """The ``Limit`` a finished call stopped on, or None: only a call that failed, on an adapter that
    declares ``limit_hit``."""
    hit = brain.adapter.limit_hit
    if code == 0 or not callable(hit) or log is None or not Path(log).is_file() or Path(log).is_symlink():
        return None
    from .runner import read_tail
    return hit(read_tail(Path(log), limit=LOG_LIMIT), now or datetime.now(UTC))


def account_of(brain):
    from .usage import ACCOUNTS
    return ACCOUNTS.get(brain.adapter.name, brain.adapter.name)


def record_hit(brain, limit, now, resets_at=None):
    """The hit as a ledger reading: 100 % for that limit (the other limit's value is carried, never read
    for it), with the reset the pause waits for: the CLI's time, else the one the guard predicted."""
    from . import usage
    account = account_of(brain)
    last = usage.last_reading(usage.entries(), account)
    entry = {"kind": "reading", "account": account, "at": now.astimezone(UTC).isoformat(timespec="seconds"),
             "source": "limit", "limit": limit.limit,
             "resets_at": resets_at}
    for name in usage.LIMITS:
        entry[name] = 100 if name == limit.limit else (last[name] if last else 0)
    try:
        usage.append(entry)
    except (OSError, ValueError) as exc:
        print(f"vesper: the usage ledger could not record the limit: {exc}", file=sys.stderr)


def describe(pause_at, resets_at, account, limit, what):
    """The pause record's resume text and message."""
    local = resets_at.astimezone() if resets_at else None
    soon = bool(resets_at) and resets_at - pause_at < timedelta(hours=23)
    after = (local + WAIT_MARGIN) if local else None
    resume = (f"run the same command again after {local:%Y-%m-%d %H:%M} (local time), or add --wait to sleep "
              "until then" if local else
              "record a new plan reading (vesper usage record) once the window has reset, then run the same "
              "command again, or add --wait")
    message = (f"{what} stopped on the {account} {limit} limit; it resets {local:%Y-%m-%d %H:%M} (local time). "
               f"The work so far is kept; {resume}" if local else
               f"{what} stopped on the {account} {limit} limit; its reset time is unknown. The work so far is "
               f"kept; {resume}")
    return {"resets_at_local": local.strftime("%Y-%m-%d %H:%M") if local else None,
            "start_after": after.strftime("%H:%M") if soon else None, "resume": resume, "message": message}


def pause_for(brain, limit, what, now, job=None, attempt=None):
    """The pause record for a call that stopped on ``limit``, shaped like the reserve guard's pause."""
    from . import usage
    account = account_of(brain)
    resets_at = limit.resets_at
    if resets_at and not (now < resets_at <= now + usage.WINDOWS[limit.limit] + timedelta(hours=1)):
        resets_at = None  # a time already past, or beyond the window, is not one to wait for
    resets_at = resets_at or usage.next_reset(usage.entries(), account, limit.limit, now)
    return {"reason": "limit_hit", "job": job, "attempt": attempt, "account": account, "limit": limit.limit,
            "text": limit.text[:300], "at": now.astimezone(UTC).isoformat(timespec="seconds"),
            "resets_at": resets_at.astimezone(UTC).isoformat(timespec="minutes") if resets_at else None,
            **describe(now, resets_at, account, limit.limit, what)}


def hit(brain, code, log, what, now=None, job=None, attempt=None):
    """The pause record when the call stopped on a plan limit (and the ledger reading), else None."""
    now = now or datetime.now(UTC)
    limit = stopped(brain, code, log, now)
    if limit is None:
        return None
    pause = pause_for(brain, limit, what, now, job, attempt)
    record_hit(brain, limit, now, pause["resets_at"])
    return pause


def not_yet(pause, now):
    """True while a recorded pause's reset time is still ahead."""
    when = pause.get("resets_at") if pause else None
    return bool(when) and now < datetime.fromisoformat(when)


def wait_for(pause, clock=None, sleep=None):
    """Sleep until the pause's reset plus WAIT_MARGIN; with no reset time, until a plan reading of its
    account newer than the pause arrives (`vesper usage record`). Never retries a call itself."""
    from . import usage
    clock = clock or (lambda: datetime.now(UTC))
    sleep = sleep or time.sleep
    if pause.get("resets_at"):
        target = datetime.fromisoformat(pause["resets_at"]) + WAIT_MARGIN
        print(f"vesper: waiting until {target.astimezone():%Y-%m-%d %H:%M} (local time) for the "
              f"{pause.get('account')} {pause.get('limit')} limit to reset", file=sys.stderr, flush=True)
        while clock() < target:
            sleep(min(SLEEP_STEP, max(1.0, (target - clock()).total_seconds())))
        return target
    account = pause.get("account")
    require(account, "This pause names no reset time and no account to read: record a plan reading, then run again")
    since = datetime.fromisoformat(pause["at"]) if pause.get("at") else clock()
    print(f"vesper: the {account} limit's reset time is unknown; waiting for a fresh plan reading "
          f"(vesper usage record --account {account} --session N --week N)", file=sys.stderr, flush=True)
    while True:
        fresh = [row for row in usage.entries() if row.get("kind") == "reading" and row.get("account") == account
                 and row.get("source") != "limit" and usage.parse_time(row["at"]) > since]
        if fresh:
            return clock()
        sleep(READING_POLL)


def notify(message):
    """A macOS notification that Vesper is waiting for the owner; nothing elsewhere, never an error.
    VESPER_NOTIFY=off turns it off (the tests set it)."""
    if sys.platform != "darwin" or os.environ.get("VESPER_NOTIFY", "on") == "off":
        return
    binary = shutil.which("osascript")
    if binary is None:
        return
    script = f"display notification {json.dumps(message[:200])} with title \"Vesper Relay\""
    try:
        subprocess.run([binary, "-e", script], capture_output=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        pass


# Sessions ------------------------------------------------------------------------------------------

def session_size(folder):
    """The bytes of every file in a kept session folder (its transcript and the CLI's own files)."""
    total = 0
    for path in Path(folder).rglob("*"):
        if path.is_file() and not path.is_symlink():
            total += path.stat().st_size
    return total


def new_session(brain, parent):
    """A fresh session for a call in a sandbox: a new id and its own new folder under ``parent`` (named
    by the id, so a call that was interrupted before it returned never blocks the next), or None when
    the adapter has no session support."""
    from .brains import Session
    if not brain.adapter.session_mount:
        return None
    session = str(uuid4())
    folder = Path(parent) / ("session-" + session[:8])
    folder.mkdir(mode=0o700, parents=True)
    return Session(session, folder, False)


def resumable(brain, kept, sandboxed):
    """The kept session to resume, or None: only in a sandbox, on the same adapter, with a transcript in
    its folder small enough (RESUME_BYTES)."""
    from .brains import Session
    if not (sandboxed and brain.adapter.session_mount and kept and kept.get("id")):
        return None
    if kept.get("adapter") not in (None, brain.adapter.name):
        return None
    folder = Path(kept["folder"])
    if not folder.is_dir() or folder.is_symlink() or not any(folder.rglob(kept["id"] + "*")):
        return None
    prune(folder, brain.adapter.session_keep)
    if session_size(folder) > RESUME_BYTES or not any(folder.rglob(kept["id"] + "*")):
        return None
    return Session(kept["id"], folder, True)


def prune(folder, keep):
    """Remove everything in a kept session folder but the entries ``keep`` names (P5-T9)."""
    for entry in Path(folder).iterdir():
        if entry.name in keep and entry.is_dir() and not entry.is_symlink():
            continue
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry, ignore_errors=True)
        else:
            entry.unlink(missing_ok=True)


def reported_session(brain, session, log):
    """The session id the call reported (Claude Code's JSON reply), else the one Vesper gave it."""
    from .runner import read_tail
    if session is None:
        return None
    try:
        reported = brain.adapter.session_id(read_tail(Path(log), limit=LOG_LIMIT)) if Path(log).is_file() else None
    except (OSError, ValueError):
        reported = None
    return reported or session.id


def changes(base, work, ignore=(), prefix=""):
    """The kept work's diff against where it started: changed paths, and a unified diff of the text
    files, cut to DIFF_LIMIT. ``prefix`` goes before every path shown."""
    before, after = inventory(base, ignore) if Path(base).is_dir() else {}, inventory(work, ignore)
    changed = sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path)
                     and (after.get(path) or before.get(path))[0] is not None)
    parts = []
    for path in changed:
        old, new = Path(base) / path, Path(work) / path
        try:
            a = old.read_text(encoding="utf-8").splitlines(keepends=True) if path in before else []
            b = new.read_text(encoding="utf-8").splitlines(keepends=True) if path in after else []
        except (OSError, UnicodeError):
            parts.append(f"Binary or unreadable file changed: {path}\n")
            continue
        parts.append("".join(difflib.unified_diff(a, b, f"a/{prefix}{path}", f"b/{prefix}{path}")))
    changed = [prefix + path for path in changed]
    text = "".join(parts)
    if len(text) > DIFF_LIMIT:
        text = text[:DIFF_LIMIT] + "\n[diff cut at the size limit; read the files themselves]\n"
    return changed, text


def continuation(prompt, changed, diff, summary):
    """The fresh session's prompt: the task as first given, then what the stopped session left."""
    listed = "\n".join(f"- {path}" for path in changed) or "- (none)"
    return (prompt + "\n\nYou are continuing work a plan limit stopped. Your workspace holds the files as "
            "the earlier session left them: check them before you change anything, keep what is right and "
            "finish the task. Files it changed:\n" + listed + "\n\nIts diff against the start:\n" +
            (diff or "(no text changes)\n") + "\nIts last words:\n" + (summary or "(none)")[-SUMMARY_LIMIT:] + "\n")


# Kept planning rounds ------------------------------------------------------------------------------

def round_folder(runner, role):
    return runner.control / ROUNDS / role


def inputs_of(runner, areas):
    """A fingerprint of the run's planning inputs a round started from: a kept round resumes only
    while they are unchanged (before approval, the plan's digest is not fixed yet)."""
    return fingerprint({name: inventory(runner.root / name) for name in areas})


def kept_round(runner, role, inputs):
    """(folder, record) of the role's kept round, or None. A round kept over other inputs (the plan
    changed since) is dropped with a warning: a session is never resumed across a changed plan."""
    folder = round_folder(runner, role)
    record_path = folder / "round.json"
    if not folder.is_dir():
        return None
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
        valid = isinstance(record, dict) and record.get("inputs") == inputs and (folder / "workspace").is_dir()
    except (OSError, ValueError):
        valid = False
    if not valid:
        print(f"vesper: the {role}'s kept round no longer matches the plan, so it was dropped and this round "
              "starts afresh", file=sys.stderr)
        shutil.rmtree(folder, ignore_errors=True)
        return None
    return folder, record


def keep_round(runner, role, directory, record):
    """Keep a stopped round's folder (workspace, log, session) as the role's kept round."""
    folder = round_folder(runner, role)
    folder.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    (Path(directory) / "round.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    if Path(directory).resolve() != folder.resolve():
        shutil.rmtree(folder, ignore_errors=True)
        os.replace(directory, folder)
    return folder


def round_call(runner, brain, launcher, role, directory, prompt, kept, areas):
    """(prompt, session) for a planning round: a kept round resumes its session when it can, else a
    fresh session gets the kept work; a new round starts a fresh session (in a sandbox only)."""
    from .sandbox import Sandbox
    sandboxed = isinstance(launcher, Sandbox)
    if kept is not None:
        record = kept[1]
        session = resumable(brain, {"id": record.get("session"), "folder": record.get("session_folder"),
                                    "adapter": record.get("adapter")}, sandboxed)
        if session is not None:
            return RESUME_PROMPT, session
        changed, diffs = [], []
        for area in areas:
            paths, diff = changes(runner.root / area, Path(directory) / "workspace" / area, prefix=area + "/")
            changed += paths
            diffs.append(diff)
        prompt = continuation(prompt, changed, "".join(diffs)[:DIFF_LIMIT], record.get("summary"))
    return prompt, new_session(brain, directory) if sandboxed else None


def stop_round(runner, brain, role, directory, code, log, session, inputs, timeout, what):
    """Keep a round that stopped on a limit (raises LimitReached) or its time limit (raises BuilderError
    naming the kept folder); return None for any other ending."""
    from .runner import TIMED_OUT, read_tail
    pause = hit(brain, code, log, what)
    if pause is None and code != TIMED_OUT:
        return
    said = brain.adapter.summary(read_tail(Path(log), limit=LOG_LIMIT)) if Path(log).is_file() else ""
    record = {"role": role, "inputs": inputs, "adapter": brain.adapter.name,
              "session": reported_session(brain, session, log), "summary": said[-SUMMARY_LIMIT:],
              "session_folder": None, "reason": "limit" if pause else "timeout",
              "at": datetime.now(UTC).isoformat(timespec="seconds")}
    folder = round_folder(runner, role)
    if session is not None:
        record["session_folder"] = str(folder / Path(session.folder).name)
    kept = keep_round(runner, role, directory, record)
    if pause is not None:
        pause = {**pause, "kept": str(kept.relative_to(runner.root))}
        raise LimitReached(pause)
    raise BuilderError(f"{what} timed out after {timeout} s; its work is kept in "
                       f"{kept.relative_to(runner.root)}, and the next round resumes it")


__all__ = ["LimitReached", "hit", "notify", "stopped", "wait_for"]
