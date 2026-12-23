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
fresh plan reading arrives (yours, or the status line's, P5-T11); it never retries a call in a loop.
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
# P5-T10: a round whose files Vesper's checks refused is kept, and resumed with what to fix.
CHECKS_PROMPT = ("Vesper checked your files and refused them; nothing was copied into the run yet. Fix each "
                 "problem below in your files, keep everything else, then hand off as instructed.\n\n{problems}\n")
REFUSED = "refused"  # under ROUNDS: what a round changed outside its scope, kept for the owner
REFUSED_FILE_LIMIT = 5_000_000  # a larger refused file is named in not-kept.txt, not copied
REFUSED_LIMIT = 50_000_000  # the most a round's refused files take; the rest is named, not copied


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


def guard(brain, kind, name, what, *, ignore_limits=False, reserve=None, now=None, can_wait=True):
    """P5-T10 (finding 84): the reserve guard before a planning-stage writer starts (``draft-design``,
    ``draft-checks``, ``review-plan``, ``explore``, ``spike``), as before an attempt: its one call (``kind``
    worker or reviewer, on ``brain``) is projected, and when that would cross the reserve nothing starts
    and LimitReached carries the guard's pause, which ``--wait`` sleeps out like a limit hit. Returns the
    guard's notes (no reading, uncalibrated, over the reserve with ``ignore_limits``)."""
    from . import usage
    if reserve is None:
        from .brains import load_settings
        try:
            reserve = load_settings().get("limits.reserve_percent", 25)
        except BuilderError:
            reserve = 25
    now = now or datetime.now(UTC)
    pause, notes = usage.check_calls(name, name, [(kind, brain, 1)], usage.entries(), reserve=reserve, now=now,
                                     ignore_limits=ignore_limits)
    if pause is None:
        return notes
    local = pause["resets_at_local"]
    wait = ", or add --wait to sleep until then" if can_wait else ""
    resume = (f"run the same command again after {local} (local time){wait}"
              if local else "record a new plan reading (vesper usage record) once the window has reset, then run "
                            f"the same command again{', or add --wait' if can_wait else ''}")
    message = (f"{what} did not start: the {pause['account']} {pause['limit']} usage would reach "
               f"{pause['projected']}% (limit {pause['threshold']}% with your reserve); {resume}. Pass "
               "--ignore-limits to start it anyway")
    raise LimitReached({"reason": "reserve", "job": None, "stage": name,
                        "at": now.astimezone(UTC).isoformat(timespec="seconds"), **pause, "resume": resume,
                        "message": message})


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
        fresh = [row for row in usage.readings_for(usage.entries(), account, pause.get("limit"))
                 if row.get("source") != "limit" and usage.parse_time(row["at"]) > since]
        if fresh:
            # P5-T11: a status-line reading of a window still full says when it resets.
            told = usage.hit_reset(fresh[-1], pause.get("limit")) if fresh[-1].get(pause.get("limit"), 0) >= 100 else None
            if told and told > clock():
                return wait_for({**pause, "resets_at": told.isoformat()}, clock, sleep)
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
    fresh session gets the kept work; a new round starts a fresh session (in a sandbox only). A round
    kept because Vesper's checks refused its files (P5-T10) resumes with the problems to fix."""
    from .sandbox import Sandbox
    sandboxed = isinstance(launcher, Sandbox)
    if kept is not None:
        record = kept[1]
        fix = CHECKS_PROMPT.format(problems=record.get("problems") or "") if record.get("reason") == "checks" else None
        session = resumable(brain, {"id": record.get("session"), "folder": record.get("session_folder"),
                                    "adapter": record.get("adapter")}, sandboxed)
        if session is not None:
            return fix or RESUME_PROMPT, session
        changed, diffs = [], []
        for area in areas:
            paths, diff = changes(runner.root / area, Path(directory) / "workspace" / area, prefix=area + "/")
            changed += paths
            diffs.append(diff)
        prompt = continuation(prompt, changed, "".join(diffs)[:DIFF_LIMIT], record.get("summary"))
        if fix:
            prompt += "\n" + fix
    return prompt, new_session(brain, directory) if sandboxed else None


def fix_call(runner, brain, launcher, directory, prompt, session, log, problems, areas):
    """(prompt, session) for the call that fixes the problems Vesper's checks found at the end of a round
    (P5-T10): the same session resumed with the problems when it can (P5-T9), else a fresh session given
    the round's work so far and the problems."""
    from .runner import read_tail
    from .sandbox import Sandbox
    sandboxed = isinstance(launcher, Sandbox)
    fix = CHECKS_PROMPT.format(problems=problems)
    if session is not None:
        again = resumable(brain, {"id": reported_session(brain, session, log), "folder": str(session.folder),
                                  "adapter": brain.adapter.name}, sandboxed)
        if again is not None:
            return fix, again
    said = brain.adapter.summary(read_tail(Path(log), limit=LOG_LIMIT)) if Path(log).is_file() else ""
    changed, diffs = [], []
    for area in areas:
        paths, diff = changes(runner.root / area, Path(directory) / "workspace" / area, prefix=area + "/")
        changed += paths
        diffs.append(diff)
    return (continuation(prompt, changed, "".join(diffs)[:DIFF_LIMIT], said) + "\n" + fix,
            new_session(brain, directory) if sandboxed else None)


def round_record(runner, brain, role, log, session, inputs, reason, **extra):
    """What a kept round remembers: its inputs, adapter, session (and its folder once kept) and last words."""
    from .runner import read_tail
    said = brain.adapter.summary(read_tail(Path(log), limit=LOG_LIMIT)) if Path(log).is_file() else ""
    record = {"role": role, "inputs": inputs, "adapter": brain.adapter.name,
              "session": reported_session(brain, session, log), "summary": said[-SUMMARY_LIMIT:],
              "session_folder": None, "reason": reason, "at": datetime.now(UTC).isoformat(timespec="seconds"),
              **extra}
    if session is not None:
        record["session_folder"] = str(round_folder(runner, role) / Path(session.folder).name)
    return record


def keep_refused_round(runner, brain, role, directory, log, session, inputs, problems, what, failed=None):
    """Keep a round whose files still fail Vesper's checks after its fixes (P5-T10), or whose fix call
    failed (``failed``, what it said), and raise: nothing was copied; the next round resumes it with the
    problems."""
    record = round_record(runner, brain, role, log, session, inputs, "checks", problems=problems[:SUMMARY_LIMIT])
    kept = keep_round(runner, role, directory, record)
    cause = (f"{what}: the call fixing Vesper's checks failed ({failed})" if failed
             else f"{what} still fails Vesper's checks")
    raise BuilderError(f"{cause}, so nothing was copied into the run; its work is kept in "
                       f"{kept.relative_to(runner.root)}, and the next round resumes it with these problems:\n"
                       f"{problems}")


def stop_round(runner, brain, role, directory, code, log, session, inputs, timeout, what):
    """Keep a round that stopped on a limit (raises LimitReached) or its time limit (raises BuilderError
    naming the kept folder); return None for any other ending."""
    from .runner import TIMED_OUT
    pause = hit(brain, code, log, what)
    if pause is None and code != TIMED_OUT:
        return
    record = round_record(runner, brain, role, log, session, inputs, "limit" if pause else "timeout")
    kept = keep_round(runner, role, directory, record)
    if pause is not None:
        pause = {**pause, "kept": str(kept.relative_to(runner.root))}
        raise LimitReached(pause)
    raise BuilderError(f"{what} timed out after {timeout} s; its work is kept in "
                       f"{kept.relative_to(runner.root)}, and the next round resumes it")


# Scope (P5-T10) ------------------------------------------------------------------------------------

def changed_paths(before, after, prefix=""):
    """The paths whose content, mode or kind differ between two inventories, with ``prefix``: each file,
    and a folder (with a trailing /) only when no changed path lies below it."""
    diff = sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path))
    named = []
    for path in diff:
        if (after.get(path) or before.get(path))[0] is not None:
            named.append(prefix + path)
        elif not any(other.startswith(path + "/") for other in diff):
            named.append(prefix + path + "/")
    return named


def tree(path):
    """A folder's inventory, or {} when the round removed it."""
    path = Path(path)
    return inventory(path) if path.is_dir() and not path.is_symlink() else {}


def area_changes(before, path, prefix):
    """The refused paths of an out-of-scope area (seed/, kit/, known-good/): each changed path, or the
    area once (``prefix``) when the round removed or replaced it, or left a linked or unsafe path in it
    that cannot be read as a tree. Never raises for what the round wrote there."""
    path = Path(path)
    if path.is_symlink() or not path.is_dir():
        return [prefix] if before or path.is_symlink() or path.exists() else []
    try:
        return changed_paths(before, inventory(path), prefix)
    except (BuilderError, OSError):  # a linked, unsafe or unreadable path
        return [prefix]


def extra_entries(workspace, allowed):
    """A round's top-level entries beside its ``allowed`` areas, named as refused paths (a folder once,
    with a trailing /)."""
    return [entry.name + "/" if entry.is_dir() and not entry.is_symlink() else entry.name
            for entry in sorted(Path(workspace).iterdir(), key=lambda item: item.name) if entry.name not in allowed]


def keep_refused(runner, role, workspace, names):
    """Copy what a round left at each refused path (``names``, relative to its workspace; a deletion leaves
    nothing to copy) into a new folder under the run's kept rounds, for the owner. Returns that folder
    relative to the run, or None when nothing was refused."""
    from .runner import copy_file
    if not names:
        return None
    folder = runner.control / ROUNDS / REFUSED / f"{role}-{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{uuid4().hex[:6]}"
    folder.mkdir(mode=0o700, parents=True)
    workspace, kept, skipped = Path(workspace), 0, []
    for name in names:
        source = workspace / name.rstrip("/")
        parts = source.relative_to(workspace).parts
        if any((workspace.joinpath(*parts[:index])).is_symlink() for index in range(1, len(parts) + 1)):
            skipped.append(f"{name} (a link, never followed)")
            continue  # never read through a link the round made
        if not source.exists():
            continue
        if source.is_file():
            files = [source]
        else:
            files = []
            for folder_path, folders, names_here in os.walk(source, followlinks=False):
                folders[:] = sorted(item for item in folders if not Path(folder_path, item).is_symlink())
                files += [Path(folder_path, item) for item in sorted(names_here)
                          if Path(folder_path, item).is_file() and not Path(folder_path, item).is_symlink()]
        if source.is_dir():
            (folder / name.rstrip("/")).mkdir(parents=True, exist_ok=True)
        for path in files:
            relative = path.relative_to(workspace).as_posix()
            try:
                size = path.stat().st_size
            except OSError:
                skipped.append(relative)
                continue
            if size > REFUSED_FILE_LIMIT or kept + size > REFUSED_LIMIT:
                skipped.append(relative)
                continue
            target = folder / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                copy_file(path, target)
            except OSError:  # an unreadable file is named, never the end of the round
                skipped.append(relative)
                continue
            kept += size
    if skipped:
        (folder / "not-kept.txt").write_text("Not kept (refused, not copied: too large, unreadable or a link):\n" + "\n".join(skipped) + "\n",
                                             encoding="utf-8")
    return folder.relative_to(runner.root).as_posix()


def staged_copy(original, draft, staged, before, after, scope):
    """Build ``staged``: a copy of ``original`` (inventory ``before``) with only the changes of ``draft``
    (inventory ``after``) at paths ``scope`` accepts. Returns the inventory ``staged`` must have."""
    from .runner import copy_file, copy_tree
    copy_tree(original, staged)
    diff = sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path) and scope(path))
    for path in reversed(diff):  # children before their folder
        if path in before and (path not in after or (before[path][0] is None) != (after[path][0] is None)):
            target = staged / path
            if target.is_dir() and not target.is_symlink():
                shutil.rmtree(target)
            else:
                target.unlink(missing_ok=True)
    for path in diff:  # a folder before its children
        if path not in after:
            continue
        if after[path][0] is None:
            (staged / path).mkdir(exist_ok=True)
        else:
            copy_file(Path(draft) / path, staged / path)
    for path in reversed(diff):
        if path in after:
            os.chmod(staged / path, after[path][1])
    return {**{path: record for path, record in before.items() if not scope(path)},
            **{path: record for path, record in after.items() if scope(path)}}


__all__ = ["LimitReached", "guard", "hit", "notify", "stopped", "wait_for"]
