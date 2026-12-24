"""Exploratory QA session (P3-T5): QA tries to break a frontend candidate the way people do.

Gates check what the plan promised; an exploratory session looks for what nobody wrote down.
After a frontend job's candidate passes its gates, at focused and full depth, QA explores a
throwaway copy of it (with a shell and Playwright only inside a sandbox backend) and tries
each probe in PROBES. QA's folder holds:

    app/       a copy of the tested candidate: QA may build and run it there; it is never promoted
    plan/      the approved plan, for what the product promises
    report/    what QA writes:
                 exploratory.md    the report people read, with each bug's repro steps
                 exploratory.json  the same findings, structured (below), and an account of every probe
                 proposed-checks/  optional: <CHECK_ID>.py, a gate script for a bug that matters

exploratory.json is {"summary", "probes": {probe: what was tried and seen}, "findings": [...]};
each finding has severity (blocking: a bug that matters; advisory), category (the review
categories), probe, path (a screen or file), scenario, evidence, recommendation, repro (the
steps), optionally consequence and proposed_check (a check ID with its script in
proposed-checks/).

Findings enter the backlog (P2-T7) with their category, severity, probe and repro, under P2-T7's
rule: an advisory is `noted`; a blocker, or a security or data finding, waits for the owner. Such a
finding joins the candidate's decisions when its independent review finishes (the session runs
before the review and cannot be run after it), so a candidate the reviewer approves still waits for
`decide`; QA's findings are never returned to the worker without the owner. A bug that matters
becomes a check only through `add-check` (P2-T6), which the owner confirms; the session keeps the
proposed script and prints the command. The report and proposals are kept under
`.builder/attempts/<attempt>/exploratory/<session>/` and recorded on the attempt in the run's state.

P3-T5b (finding 68): at P3-G one empty repro rejected a whole report and lost every finding. QA's
report files are now kept before anything is checked; repro may be a list of steps; and a finding
that fails its checks never discards the others: it reaches the owner as a blocker carrying the
reason and QA's raw JSON. Only a report that can't be read at all ends the session.

P5-T27 (finding 114): in a sandbox Vesper (no AI) installs the candidate's packages in app/ before
the session, from its lockfiles only and reaching the package registries only, as it does for a
worker (`worker_dependencies`); QA itself still has no network. The prompt says what was installed
or why not, and a preparation that failed is a warning, never the end of the session. A session cut
off by its time limit after it wrote a complete report has that report recorded, with a warning.
A probe QA adds to the named ones is kept with its account, and never costs the report.
"""
import json
import re
import stat
import subprocess
import sys
import tempfile
from hashlib import sha256
from pathlib import Path, PurePosixPath
from uuid import uuid4

from .contracts import BuilderError, fingerprint, inventory, require

PROBES = ("empty-input", "long-text", "emoji", "double-click", "back-button", "slow-network", "two-tabs",
          "keyboard-only")
DEPTHS = ("focused", "full")
REPORT, FINDINGS, PROPOSED = "exploratory.md", "exploratory.json", "proposed-checks"
SEVERITIES = ("blocking", "advisory")
REQUIRED = ("severity", "category", "probe", "path", "scenario", "evidence", "recommendation", "repro")
OPTIONAL = ("consequence", "proposed_check")
REPORT_LIMIT = 200_000
SCRIPT_LIMIT = 256_000
TEXT_LIMIT = 4000
FINDING_LIMIT = 50
TIMEOUT = 600
CHECK_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")
NUMBERED = re.compile(r"\d+[.)]\s")

TASK = """You are QA, running an exploratory session on job {job}'s candidate. Its gates passed; your
job is to find what they do not check, the way real people break things.

Your folder holds app/ (a throwaway copy of the candidate: build and run it there; it is never
shipped), plan/ (the approved plan: what the product promises) and report/ (where you write).
{tools}
Try every probe on the main journeys, on a phone and a laptop viewport:

- empty-input: submit empty and whitespace-only fields
- long-text: very long text (thousands of characters, one unbroken word)
- emoji: emoji, combined emoji (family, flags, skin tones) and right-to-left text
- double-click: double clicks and repeated submits on every action
- back-button: the browser back and forward buttons in the middle of a journey
- slow-network: a slow or failing network (delay or abort requests with Playwright's route)
- two-tabs: the same data open in two tabs, changed in both
- keyboard-only: every journey with the keyboard alone: focus order, visible focus, Enter and Escape

Write, in report/:

1. {report}: a short report people read. For each bug: a title, the probe, the repro steps
   (numbered, from a fresh start), what you saw and what the plan promises instead.
2. {findings}: {{"summary": "...", "probes": {{<each probe above>: "what you tried and saw, or why
   it could not be run"}}, "findings": [{{"severity": "blocking" (a bug that matters) or "advisory",
   "category": one of {categories}, "probe": a probe above or "other", "path": the screen or file,
   "scenario", "consequence", "evidence" (what you observed), "recommendation", "repro" (the
   numbered steps: one string, or a list with one step per item), and optionally
   "proposed_check"}}]}}.
3. For a bug that matters, a gate that fails on it: report/{proposed}/<CHECK_ID>.py (a Python
   gate run as `python3 -I <script> <candidate dir>`, exit 0 for pass), named by the finding's
   "proposed_check". The owner decides whether to add it with add-check; nothing is added for you.

Label each claim [verified] (you ran it), [inferred] or [assumed]. Do not report a probe you did
not run as passed.
"""
SHELL = ("You have a shell inside the sandbox: run the app from app/ as plan/architecture.md says, on\n"
         "127.0.0.1, and drive it with Playwright (installed for Node and Python, with Chromium).\n")
PREPARED = ("Vesper installed the candidate's packages in app/ from its lockfiles before you started ({steps}).\n"
            "You have no network: nothing else can be fetched, so do not install or add packages; `pnpm run`,\n"
            "`pnpm exec` and Go builds use what is there. Build and run the app, and try the probes in the browser.\n")
UNPREPARED = ("Vesper did not install all of app/'s packages before you started, and you have no network to\n"
              "install them. Run what you can with what is there; a probe that needed the running app and\n"
              "could not be run is not run. Why they are missing: {reason}\n")
NOTHING_TO_PREPARE = "You have no network: a package that is not in app/ or in the sandbox cannot be fetched.\n"
NO_SHELL = ("You have no shell in this session (no sandbox backend), so you cannot run the app: read the\n"
            "code, label what you find [inferred], and say for each probe that it was not run.\n")


def why_not(bundle, job):
    """Why this job's candidate (in a run approved with ``bundle``) gets no exploratory session, or None."""
    if job["role"] != "frontend":
        return (f"The exploratory session explores a frontend job's candidate; job {job['id']} is a "
                f"{job['role']} job")
    depth = bundle.get("planning", {}).get("depth")
    if depth not in DEPTHS:
        return ("The exploratory session runs at focused and full depth; this run is at "
                + (f"{depth} depth" if depth else "no planning depth"))
    return None


def target(runner, state):
    """(job, attempt, tested candidate) for the session, or a refusal saying why not."""
    attempt = state["active"]
    require(attempt and "review" in attempt,
            "No tested candidate: the exploratory session runs once a frontend job's candidate passes its "
            "gates (submit it, or use run --explore)")
    contract = runner.frozen_contract(state)
    job = next(item for item in contract["jobs"] if item["id"] == attempt["job"])
    reason = why_not(state["bundle"], job)
    require(not reason, reason)
    require("verdict" not in attempt["review"],
            "This candidate was already reviewed: the exploratory session runs between its gates and its review")
    candidate, _ = runner.reviewed_candidate(state, attempt)
    return job, attempt, candidate


def text(value, name, limit=TEXT_LIMIT):
    require(isinstance(value, str) and value.strip(), f"{FINDINGS}: {name} must be non-empty text")
    require(len(value) <= limit, f"{FINDINGS}: {name} is longer than {limit} characters")
    return value


def steps(value, name):
    """The repro: one string, or a list of steps stored as numbered text (P3-T5b, finding 68)."""
    if not isinstance(value, list):
        return text(value, name)
    require(value and all(isinstance(step, str) and step.strip() for step in value),
            f"{FINDINGS}: {name} must be non-empty text or a list of non-empty steps")
    lines = [step.strip() if NUMBERED.match(step.strip()) else f"{number}. {step.strip()}"
             for number, step in enumerate(value, 1)]
    return text("\n".join(lines), name)


def check_finding(item, where, scripts, named):
    """One finding, checked, with its repro as text; raises BuilderError saying what is wrong."""
    from .review_gate import CATEGORIES
    require(isinstance(item, dict), f"{FINDINGS}: {where} must be an object")
    unknown = set(item) - set(REQUIRED) - set(OPTIONAL)
    require(not unknown, f"{FINDINGS}: {where} has unknown keys: " + ", ".join(sorted(unknown)))
    require(item.get("severity") in SEVERITIES, f"{FINDINGS}: {where} severity must be blocking or advisory")
    require(item.get("category") in CATEGORIES,
            f"{FINDINGS}: {where} category must be one of " + ", ".join(CATEGORIES))
    require(item.get("probe") in (*PROBES, "other"), f"{FINDINGS}: {where} probe must be one of "
            + ", ".join((*PROBES, "other")))
    for name in ("path", "scenario", "evidence", "recommendation"):
        text(item.get(name), f"{where} {name}")
    checked = {**item, "repro": steps(item.get("repro"), f"{where} repro")}
    if "consequence" in item:
        text(item["consequence"], f"{where} consequence")
    if "proposed_check" in item:
        check = item["proposed_check"]
        require(isinstance(check, str) and CHECK_ID.fullmatch(check),
                f"{FINDINGS}: {where} proposed_check must be a check ID (a letter, then letters, digits, _ or -)")
        require(check in scripts, f"{FINDINGS}: {where} proposes {check}, but report/{PROPOSED}/{check}.py "
                                  "is missing")
        require(check not in named, f"{FINDINGS}: {check} is proposed twice")
        require(scripts[check].stat().st_size <= SCRIPT_LIMIT,
                f"{FINDINGS}: {where} proposes {check}, but report/{PROPOSED}/{check}.py is larger than "
                f"{SCRIPT_LIMIT} bytes")
    return checked


def unreadable(item, number, reason):
    """What the owner sees for a finding that failed its checks (P3-T5b): a blocker, so it waits for
    the owner under P2-T7's rule, with the reason and QA's raw JSON as evidence. It proposes nothing."""
    from .review_gate import CATEGORIES
    raw = json.dumps(item, ensure_ascii=False)  # what QA wrote, whatever its shape (review of PR #70)
    item = item if isinstance(item, dict) else {}

    def said(name, limit):
        value = item.get(name)
        return value.strip()[:limit] if isinstance(value, str) and value.strip() else None

    return {"severity": "blocking",
            "category": item.get("category") if item.get("category") in CATEGORIES else "other",
            "probe": item.get("probe") if item.get("probe") in (*PROBES, "other") else "other",
            "path": said("path", 200) or f"{FINDINGS} finding {number}",
            "scenario": said("scenario", TEXT_LIMIT) or f"QA's finding {number} could not be read",
            "evidence": f"{reason}. As QA wrote it: {raw}"[:TEXT_LIMIT],
            "recommendation": (f"Read finding {number} in the kept {REPORT} and {FINDINGS}, then decide it: "
                               "--fix sends it back to the worker, --accept-risk records it as a risk"),
            "repro": said("repro", TEXT_LIMIT) or f"See finding {number} in the kept {REPORT}"}


def validate(data, scripts):
    """(the checked report, [(finding number, why it could not be read)]); ``scripts`` are the
    proposed check scripts QA wrote ({check ID: path}). A report that can't be read at all is
    refused; one bad finding never discards the others (P3-T5b): it is replaced by what
    `unreadable` gives the owner."""
    require(isinstance(data, dict), f"{FINDINGS} must hold a JSON object")
    require(set(data) <= {"summary", "probes", "findings"}, f"{FINDINGS}: unknown keys "
            + ", ".join(sorted(set(data) - {"summary", "probes", "findings"})))
    text(data.get("summary"), "summary")
    probes = data.get("probes")
    require(isinstance(probes, dict), f"{FINDINGS}: probes must be an object with an account of each probe")
    missing = [name for name in PROBES if name not in probes]
    require(not missing, f"{FINDINGS}: say what was tried for every probe; missing: " + ", ".join(missing))
    for name in PROBES:
        text(probes[name], f"probes.{name}")
    # A probe of QA's own never loses the report (P5-T27): its account is kept beside the others.
    own = [name for name in probes if name not in PROBES and isinstance(probes[name], str) and probes[name].strip()]
    probes = {**{name: probes[name] for name in PROBES},
              **{name[:200]: probes[name][:TEXT_LIMIT] for name in own[:FINDING_LIMIT]}}
    findings = data.get("findings")
    require(isinstance(findings, list) and len(findings) <= FINDING_LIMIT,
            f"{FINDINGS}: findings must be a list of at most {FINDING_LIMIT}")
    named, checked, malformed = set(), [], []
    for number, item in enumerate(findings, 1):
        try:
            finding = check_finding(item, f"finding {number}", scripts, named)
        except BuilderError as exc:
            malformed.append((number, str(exc)))
            checked.append(unreadable(item, number, str(exc)))
            continue
        if "proposed_check" in finding:
            named.add(finding["proposed_check"])
        checked.append(finding)
    return {**data, "probes": probes, "findings": checked}, malformed


def regular(path, limit):
    """A plain file (never a link) of at most ``limit`` bytes."""
    try:
        info = path.lstat()
    except OSError:
        return False
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= limit


def keep_report(source, folder):
    """Copy what QA wrote in report/ into the session's folder before anything is checked, so a
    report is never lost (P3-T5b, finding 68): the two report files and proposed check scripts,
    plain files within their limits only. Returns the paths kept, relative to ``folder``."""
    from .runner import copy_file
    if not source.is_dir() or source.is_symlink():
        return []
    kept = []
    for name in (REPORT, FINDINGS):
        if regular(source / name, REPORT_LIMIT):
            kept.append(name)
    proposed = source / PROPOSED
    if proposed.is_dir() and not proposed.is_symlink():
        scripts = [path for path in sorted(proposed.iterdir())
                   if path.suffix == ".py" and CHECK_ID.fullmatch(path.stem) and regular(path, SCRIPT_LIMIT)]
        # At most one script per finding QA may report; explore() also keeps every script a finding uses.
        kept += [f"{PROPOSED}/{path.name}" for path in scripts[:FINDING_LIMIT]]
    for name in kept:
        (folder / name).parent.mkdir(exist_ok=True)
        copy_file(source / name, folder / name)
    return kept


def read_report(folder):
    """(markdown, report data, {check ID: script path}, [(finding number, why it could not be
    read)]) from QA's report/ folder, checked."""
    manifest = inventory(folder)  # refuses links and special files
    files = {path for path, (digest, _) in manifest.items() if digest is not None}
    for name in (REPORT, FINDINGS):
        require(name in files, f"QA wrote no report/{name}")
    for name in (REPORT, FINDINGS):
        require((folder / name).stat().st_size <= REPORT_LIMIT, f"report/{name} is larger than {REPORT_LIMIT} bytes")
    try:
        markdown = (folder / REPORT).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise BuilderError(f"report/{REPORT} is not readable UTF-8 text: {exc}") from exc
    require(markdown.strip(), f"report/{REPORT} is empty")
    try:
        data = json.loads((folder / FINDINGS).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:  # UnicodeDecodeError is a ValueError
        raise BuilderError(f"report/{FINDINGS} is not valid JSON: {exc}") from exc
    # Half an emoji is valid JSON that no file can store: each becomes "?", QA's own file keeps it.
    data = json.loads(json.dumps(data, ensure_ascii=False).encode("utf-8", "replace"))
    scripts = {}
    for path in files:
        parts = PurePosixPath(path).parts
        if len(parts) == 2 and parts[0] == PROPOSED and parts[1].endswith(".py"):
            scripts[parts[1][:-3]] = folder / path
    data, malformed = validate(data, scripts)
    used = {item["proposed_check"] for item in data["findings"] if "proposed_check" in item}
    return markdown, data, {check: scripts[check] for check in used}, malformed


def prepare(runner, state, job, app, folder, launcher):
    """(note for the prompt, dependency cache or None, the steps, warning or None): the candidate's
    packages, installed in QA's copy ``app`` from its lockfiles before a session in a sandbox (P5-T27).

    The session is prepared as a job of its own that owns only the go.mod files. So
    `worker_dependencies` installs Node packages with a frozen lockfile and downloads the modules each
    go.mod names, and never adds, removes or updates a package, whatever the candidate's job owns; its
    refusal of a copy the dependency check does not accept, and its registries-only network, stay."""
    from .worker_dependencies import prepare as prepare_dependencies
    contract = runner.frozen_contract(state)
    ignore = tuple(contract.get("build", {}).get("ignore", ()))
    cache, modules = runner.control / "cache", []
    try:
        modules = [name for name, (digest, _) in inventory(app, ignore).items()
                   if digest is not None and PurePosixPath(name).name == "go.mod"]
        # The id is no job's (it has a space), so no decision's packages are this one's to add.
        done = prepare_dependencies(
            state["bundle"], contract, {"id": f"{job['id']} exploratory session", "paths": modules}, app,
            launcher=launcher, directory=folder, cache=cache,
            baseline=(runner.snapshot(state), runner.check_snapshot(state)),
            git_mode=bool(state["bundle"].get("intake", {}).get("repository")))
    except (BuilderError, OSError, UnicodeError, subprocess.SubprocessError) as exc:  # an engine command may hang
        done = {"ok": False, "steps": [], "cache": cache if cache.is_dir() else None, "reason": str(exc), "skipped": ""}
    folders = iter(sorted(str(PurePosixPath(name).parent) for name in modules))  # the order prepare takes them in
    steps = [{**step, "folder": str(PurePosixPath("app", next(folders))) if step["command"][0] == "go" else "app",
              "log": str(Path(step["log"]).relative_to(runner.root))} for step in done["steps"]]
    reason = done["skipped"] or ("" if done["ok"] else done["reason"])
    if reason:
        return (UNPREPARED.format(reason=reason[-1500:]), done["cache"], steps,
                f"The exploratory session's packages were not all installed: {reason}"[:2000])
    if not steps:
        return NOTHING_TO_PREPARE, done["cache"], steps, None
    return (PREPARED.format(steps=", ".join(f"`{' '.join(step['command'])}` in {step['folder']}/" for step in steps)),
            done["cache"], steps, None)


def warn(attempt, text):
    """Keep a warning on the attempt, once, and show it."""
    if text not in attempt.setdefault("warnings", []):
        attempt["warnings"].append(text)
    print(f"{attempt['job']} | warning: {text}", file=sys.stderr, flush=True)


def explore(runner, brain, launcher, trust_host, timeout=TIMEOUT, state=None, ignore_limits=False, guard=True):
    """One exploratory session on the active tested candidate. Run under the runner's lock.
    Returns what was found, where the report is, and the add-check command for each proposed check.
    As the `explore` command (no ``state``) the reserve guard checks the session before it starts
    (P5-T10; ``guard``, and ``ignore_limits`` the owner's override); inside `run` the attempt's guard
    already counted it."""
    from .brains import launch, tools
    from .decisions import record_exploratory
    from .qa import boundary
    from .runner import TIMED_OUT, copy_file, copy_tree, read_tail, stamp
    from .sandbox import Sandbox
    from .team import profile, render
    require(type(timeout) is int and 1 <= timeout <= 1800, "--timeout must be 1 to 1800 seconds")
    notes = []
    if state is None and guard:
        from .pause import guard as reserve_guard
        notes = reserve_guard(brain, "worker", "explore", f"The exploratory session (brain {brain.name})",
                              ignore_limits=ignore_limits)
    state = state if state is not None else runner.state()
    job, attempt, candidate = target(runner, state)
    session = uuid4().hex
    folder = runner.attempt_dir(attempt) / "exploratory" / session
    folder.mkdir(parents=True)
    relative = lambda path: str(path.relative_to(runner.root))
    sandboxed = isinstance(launcher, Sandbox)
    shell = "shell" in tools(brain, "worker", None, sandboxed)
    log = folder / "qa.log"
    with tempfile.TemporaryDirectory(prefix="explore-", dir=folder) as temporary:
        work = Path(temporary) / "workspace"
        work.mkdir()
        copy_tree(candidate, work / "app")
        copy_tree(runner.approval(state) / "plan", work / "plan")
        (work / "report").mkdir()
        packs = runner.knowledge_copy(state, Path(temporary) / "knowledge")
        from .review_gate import CATEGORIES
        note, cache, steps = "", None, []
        if sandboxed:
            note, cache, steps, problem = prepare(runner, state, job, work / "app", folder, launcher)
            if problem:  # saved now: a session that then fails leaves it too
                warn(attempt, problem)
                runner.save(state)
        prompt = render(profile("qa")) + "\n\n" + TASK.format(
            job=job["id"], tools=(SHELL if shell else NO_SHELL) + note, report=REPORT, findings=FINDINGS,
            proposed=PROPOSED, categories=", ".join(CATEGORIES))
        # QA writes its report, so it runs as a worker (shell only in a sandbox), in a copy it may change.
        code = launch(brain, "worker", launcher, trust_host, work=work, input_text=prompt, log=log, timeout=timeout,
                      ledger={"run": runner.root, "job": job["id"], "role": "qa"}, knowledge=packs,
                      dependencies=cache)
        said = brain.adapter.summary(read_tail(log, limit=REPORT_LIMIT)) if log.is_file() else ""
        # P3-T5b: keep what QA wrote before checking any of it, so a report is never lost.
        where = (f" (QA's report files are kept in {relative(folder)})"
                 if keep_report(work / "report", folder) else "")
        # P5-T9: a session stopped on a plan limit is a pause, not a failed session.
        from .pause import LimitReached, hit
        stop = hit(brain, code, log, f"The exploratory session on {job['id']}", runner.now(), job=job["id"])
        if stop:
            raise LimitReached({**stop, "message": stop["message"] + where})
        failed = f"QA brain {brain.name} exited {code}{where}\n{said[-3500:]}"
        require(code in (0, TIMED_OUT), failed)
        try:
            markdown, data, scripts, malformed = read_report(work / "report")
        except BuilderError as exc:
            raise BuilderError(f"{exc}{where}" if code == 0 else failed) from exc
        kept = {check: folder / PROPOSED / f"{check}.py" for check in scripts}
        for check, path in kept.items():  # a script a finding proposes is never lost (review of PR #70)
            if not path.is_file():
                path.parent.mkdir(exist_ok=True)
                copy_file(scripts[check], path)
    # The session worked on a copy: the tested candidate and its baseline must be as they were.
    runner.reviewed_candidate(state, attempt)
    require(fingerprint(inventory(candidate)) == attempt["review"]["candidate_digest"],
            "Tested candidate changed during the exploratory session")
    ids, waiting = record_exploratory(runner.root, attempt, session, data["findings"])
    unread = [{"finding": ids[number - 1], "reason": reason} for number, reason in malformed]
    if unread:
        many = len(unread) > 1
        warning = (f"{len(unread)} finding{'s' if many else ''} could not be read in the exploratory session's "
                   f"{FINDINGS} and {'wait' if many else 'waits'} for the owner: "
                   + "; ".join(f"{entry['finding']}: {entry['reason']}" for entry in unread))[:1500]
        warn(attempt, warning)
    if code == TIMED_OUT:
        warn(attempt, f"The exploratory session {session[:8]} was cut off at its {timeout} s time limit after it wrote "
                      "a complete report; its findings are recorded, and it may have had more to try")
    by_check = {item["proposed_check"]: finding_id for item, finding_id in zip(data["findings"], ids)
                if "proposed_check" in item}
    proposals = [{"check": check, "finding": by_check[check], "script": relative(path),
                  "command": (f"vesper --project {runner.root} add-check --id {check} --script {path} "
                              f"--jobs <unfinished jobs> --reason \"{by_check[check]}: exploratory session bug\"")}
                 for check, path in kept.items()]
    record = {"session": session, "at": stamp(), "brain": brain.name, "boundary": boundary(launcher), "shell": shell,
              "dependencies": steps, "timed_out": code == TIMED_OUT,
              "report": relative(folder / REPORT), "report_digest": sha256(markdown.encode("utf-8")).hexdigest(),
              "summary": data["summary"], "probes": data["probes"], "findings": ids, "awaiting": waiting,
              # The digest-bound text of each finding: decide reads it from here, never from the backlog.
              "items": data["findings"], "malformed": unread,
              "proposed_checks": {item["check"]: item["script"] for item in proposals}}
    attempt.setdefault("exploratory", []).append(record)
    runner.save(state)
    return {**({"limit_notes": notes} if notes else {}),
            "job": job["id"], "attempt": attempt["id"], "session": session, "report": record["report"],
            "boundary": record["boundary"], "shell": shell, "summary": data["summary"],
            "findings": [{"id": finding_id, **{key: item[key] for key in ("severity", "category", "probe", "path")}}
                         for item, finding_id in zip(data["findings"], ids)],
            "awaiting_decision": waiting, "malformed": unread, "proposed_checks": proposals,
            "next": ("Findings are in the backlog (status lists them). "
                     + (f"{', '.join(waiting)} wait for the owner: they join the candidate's decisions when its "
                        "review finishes (review-candidate), then decide each. " if waiting else "")
                     + ("To make a bug that matters a check, the owner runs the add-check command shown, after "
                        "this candidate's review." if proposals else ""))}


__all__ = ["PROBES", "explore", "why_not"]
