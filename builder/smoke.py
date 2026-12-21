"""Stage smoke tests on frozen fixtures (P5-T22).

`vesper smoke STAGE` runs one stage of Vesper's process (a design round, QA's draft of the checks, a
plan critique) with the configured brain on a throwaway copy of a fixture frozen from P4-G, and the
program, not the brain, decides pass or fail. Each fixture sets a budget (turns, wall time, weighted
tokens); going over fails the smoke with the numbers. The reserve guard checks before each smoke,
the calls land in the usage ledger with their model, and a smoke bracketed by marked plan readings
gives a calibration sample for that model. A smoke never approves, decides or accepts a risk.

A fixture is `bench/fixtures/<project>/<stage>/manifest.json`; its inputs derive from the project's
frozen run (`<project>/run/`: plan/, checks/, seed/ as approved). See bench/fixtures/README.md.
"""
import json
import os
import re
import shutil
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .contracts import BuilderError, inventory, require, safe_path
from .smoke_jobs import INPUTS as JOB_INPUTS
from .smoke_jobs import JOB_STAGES

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "bench" / "fixtures"
FORMAT = 1
# Each stage and the role whose brain it runs (None: no brain). P5-T22a's three run before approval;
# P5-T22b's six run on an approved run (builder/smoke_jobs.py).
PLANNING_STAGES = {"design-round": "designer", "qa-draft": "qa", "critique": "reviewer"}
STAGES = {**PLANNING_STAGES, **JOB_STAGES}
LATER = {"planner": "P5-T13"}
BUDGET = ("turns", "wall_seconds", "weighted_tokens")
INPUTS = {"run", "remove", "task", "timeout", "strip_checks", "known_good", "gaps", "defects",
          "review_timeout", "review_max_turns", *JOB_INPUTS}
SEVERITIES = ("blocking", "advisory")
DEFECT_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}")
RUN_AREAS = ("plan", "checks", "seed")


# --- fixtures -------------------------------------------------------------------------------------

def inside(fixtures, folder, relative, what):
    """``folder / relative`` for a relative path that stays under ``fixtures``, checked without
    resolving links (a fixture folder may be copied elsewhere and point back by symlink)."""
    require(isinstance(relative, str) and relative and not os.path.isabs(relative), f"{what} must be a relative path")
    base = os.path.normpath(fixtures)
    joined = os.path.normpath(os.path.join(folder, relative))
    require(joined.startswith(base + os.sep), f"{what} must stay inside the fixtures folder: {relative}")
    return Path(joined)


def whole(value, low, high):
    return type(value) is int and low <= value <= high


def read_defects(path):
    """Known defects, one format for every stage and for P5-T4's bench: {"format": 1, "defects":
    [{"id", "where" (a file), "must_say" (words a finding must use to count, any one), and optional
    "also" (other files a finding may name), "severity", "kinds", "note"}]}."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BuilderError(f"{path} is not readable JSON: {exc}") from None
    require(isinstance(data, dict) and data.get("format") == FORMAT, f"{path}: format must be {FORMAT}")
    defects = data.get("defects")
    require(isinstance(defects, list) and defects, f"{path} needs at least one defect")
    seen = set()
    for item in defects:
        require(isinstance(item, dict) and isinstance(item.get("id"), str) and DEFECT_ID.fullmatch(item["id"]),
                f"{path}: each defect needs an id (letters, digits, _ -)")
        name = item["id"]
        require(name not in seen, f"{path}: defect {name} is listed twice")
        seen.add(name)
        require(set(item) <= {"id", "where", "also", "must_say", "severity", "kinds", "note"},
                f"{path}: defect {name} has unknown keys: " + ", ".join(sorted(set(item) - {
                    "id", "where", "also", "must_say", "severity", "kinds", "note"})))
        for key in ("where",):
            require(isinstance(item.get(key), str), f"{path}: defect {name} needs where (a file)")
            safe_path(item[key])
        for key in ("must_say", "also", "kinds"):
            value = item.get(key, [] if key != "must_say" else None)
            require(isinstance(value, list) and all(isinstance(word, str) and word.strip() for word in value)
                    and (value or key != "must_say"),
                    f"{path}: defect {name} needs {key} as a list of words" if key == "must_say"
                    else f"{path}: defect {name}: {key} must be a list of names")
        for other in item.get("also", []):
            safe_path(other)
        require(item.get("severity", "blocking") in SEVERITIES,
                f"{path}: defect {name}: severity must be blocking or advisory")
    return defects


def load(path):
    """One fixture manifest, checked: its stage, project, budget and inputs."""
    path = Path(path)
    folder = path.parent
    fixtures = folder.parent.parent
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BuilderError(f"{path} is not readable JSON: {exc}") from None
    where = f"{folder.parent.name}/{folder.name}/manifest.json"
    require(isinstance(data, dict) and data.get("format") == FORMAT, f"{where}: format must be {FORMAT}")
    stage = data.get("stage")
    require(stage in STAGES, f"{where}: unknown stage {stage!r}; this task's stages: " + ", ".join(STAGES))
    require(stage == folder.name, f"{where}: stage {stage} must match its folder")
    require(data.get("project") == folder.parent.name, f"{where}: project must be its folder's name, "
            f"{folder.parent.name}")
    for key in ("source", "expect"):
        require(isinstance(data.get(key), str) and data[key].strip(), f"{where}: {key} must be a sentence")
    require(type(data.get("partial")) is bool, f"{where}: partial must be true or false")
    budget = data.get("budget")
    require(isinstance(budget, dict) and set(budget) == set(BUDGET),
            f"{where}: budget needs exactly turns, wall_seconds and weighted_tokens")
    for key in BUDGET:
        require(whole(budget[key], 1, 100_000_000), f"{where}: budget.{key} must be a whole number above 0")
    inputs = data.get("inputs")
    require(isinstance(inputs, dict) and set(inputs) <= INPUTS,
            f"{where}: inputs may hold only " + ", ".join(sorted(INPUTS)))
    run = inside(fixtures, folder, inputs.get("run"), f"{where}: inputs.run")
    require(all((run / area).is_dir() for area in RUN_AREAS),
            f"{where}: inputs.run must name a frozen run folder (plan/, checks/, seed/) in the fixtures")
    empty_folders(run)
    require(isinstance(inputs.get("remove", []), list), f"{where}: inputs.remove must be a list")
    for name in inputs.get("remove", []):
        safe_path(name)
        require((run / name).exists(), f"{where}: inputs.remove: {name} is not in the run")
    require(inputs.get("task") is None or (isinstance(inputs["task"], str) and len(inputs["task"]) <= 8000),
            f"{where}: inputs.task is at most 8000 characters")
    for key, high in (("timeout", 1800), ("review_timeout", 1800), ("review_max_turns", 100)):
        require(key not in inputs or whole(inputs[key], 1, high), f"{where}: inputs.{key} must be 1 to {high}")
    resolved = {"run": run}
    if stage == "qa-draft":
        require(type(inputs.get("strip_checks", False)) is bool, f"{where}: inputs.strip_checks must be true or false")
        known = inside(fixtures, folder, inputs.get("known_good"), f"{where}: inputs.known_good")
        require(known.is_dir(), f"{where}: inputs.known_good must name a known-good tree")
        resolved["known_good"] = known
    if stage == "critique":
        from .qa import parse_patch
        require(isinstance(inputs.get("gaps"), str), f"{where}: inputs.gaps must name the patch that opens the gaps")
        gaps = inside(fixtures, folder, inputs["gaps"], f"{where}: inputs.gaps")
        require(gaps.is_file(), f"{where}: inputs.gaps must name a patch file")
        parse_patch(gaps.read_text(encoding="utf-8"))
        defects = inside(fixtures, folder, inputs.get("defects"), f"{where}: inputs.defects")
        resolved.update(gaps=gaps, defects=read_defects(defects))
    if stage in JOB_STAGES:
        from .smoke_jobs import check_inputs
        resolved.update(check_inputs(stage, inputs, folder, fixtures, run, where))
    return {**data, "folder": folder, "resolved": resolved}


def fixtures(root=FIXTURES):
    """Every fixture manifest under ``root``, checked, in (stage, project) order."""
    found = [load(path) for path in sorted(Path(root).glob("*/*/manifest.json"))]
    return sorted(found, key=lambda item: (item["stage"], item["project"]))


def problems(root=FIXTURES):
    """What is wrong with each fixture manifest (empty when all are valid): verify-facts.sh reads it."""
    found = []
    for path in sorted(Path(root).glob("*/*/manifest.json")):
        try:
            load(path)
        except BuilderError as exc:
            found.append(f"{path.relative_to(root)}: {exc}")
    return found


def select(stage, name=None, root=FIXTURES):
    require(stage not in LATER, f"The {stage} smoke comes in {LATER.get(stage)}")
    require(stage in STAGES, f"Unknown stage {stage!r}; stages: " + ", ".join(STAGES))
    candidates = [item for item in fixtures(root) if item["stage"] == stage]
    require(candidates, f"No fixture for the {stage} stage")
    if name is None:
        return candidates[0]
    for item in candidates:
        if item["project"] == name:
            return item
    raise BuilderError(f"No {stage} fixture named {name}; there are: "
                       + ", ".join(item["project"] for item in candidates))


def empty_folders(run):
    """The run's empty folders, which Git cannot keep: listed in run/empty-folders.json."""
    path = Path(run) / "empty-folders.json"
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BuilderError(f"{path} is not readable JSON: {exc}") from None
    require(isinstance(data, dict) and data.get("format") == FORMAT and isinstance(data.get("folders"), list),
            f"{path}: format 1 with a list of folders")
    for name in data["folders"]:
        safe_path(name)
        require(name.split("/", 1)[0] in RUN_AREAS, f"{path}: {name} is not under plan/, checks/ or seed/")
    return data["folders"]


def prepare(manifest, target, gaps=False):
    """A throwaway run in ``target``: the frozen run's plan/, checks/ and seed/ (and its intake),
    with the manifest's removals, stripped checks or gaps applied."""
    from .qa import apply_patch
    from .runner import copy_file, copy_tree
    resolved, inputs = manifest["resolved"], manifest["inputs"]
    target.mkdir(parents=True)
    for area in RUN_AREAS:
        copy_tree(resolved["run"] / area, target / area)
    for name in empty_folders(resolved["run"]):
        (target / name).mkdir(parents=True, exist_ok=True)
    if (resolved["run"] / ".vesper.json").is_file():
        copy_file(resolved["run"] / ".vesper.json", target / ".vesper.json")
    for name in inputs.get("remove", []):
        path = target / name
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    if inputs.get("strip_checks"):
        # What QA starts from: the plan's contract with no checks, and an empty checks/.
        shutil.rmtree(target / "checks")
        (target / "checks").mkdir()
        contract_path = target / "plan" / "contract.json"
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
        contract["checks"] = []
        for key in ("requirements", "jobs"):
            for item in contract.get(key, []):
                item["checks"] = []
        contract_path.write_text(json.dumps(contract, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if gaps:
        apply_patch(target, resolved["gaps"].read_text(encoding="utf-8"))
    return target


# --- stages ---------------------------------------------------------------------------------------

def judged(name, passed, detail):
    return {"name": name, "passed": bool(passed), "detail": detail}


def design_round(manifest, folder, call):
    """The designer's round on the input; passes when its files pass validate_design and the
    artifact checks."""
    from .design import draft_design
    from .runner import Runner
    from .team import validate_design
    run = folder / "run"
    runner = Runner(run.resolve())
    inputs = manifest["inputs"]
    try:
        # The smoke's own guard, against its budget, already ran (P5-T10).
        result = draft_design(runner, call.brain, call.launcher, call.trust_host,
                              timeout=inputs.get("timeout", 1800), task=inputs.get("task"), servers=call.servers,
                              guard=False)
    except BuilderError as exc:
        return [judged("round", False, f"the designer's round failed: {exc}")]
    out = [judged("round", result["changed"], f"changed {len(result['changed'])} files" if result["changed"]
                  else "the designer changed nothing")]
    plans = inventory(run / "plan")
    try:
        validate_design(json.loads((run / "plan" / "design.json").read_text(encoding="utf-8")), (run / "plan", plans))
        out.append(judged("design", True, "validate_design and the artifact checks pass"))
    except (BuilderError, ValueError) as exc:
        out.append(judged("design", False, f"the round's files fail validate_design or the artifact checks: {exc}"))
    return out


def qa_draft(manifest, folder, call):
    """QA's draft of the checks; passes when the drafted plan passes review and prove-checks proves
    every check against the known-good tree."""
    from .qa import draft_checks, prove
    from .runner import Runner, copy_tree
    run = folder / "run"
    runner = Runner(run.resolve())
    try:
        draft_checks(runner, call.brain, call.launcher, call.trust_host,
                     timeout=manifest["inputs"].get("timeout", 1800), known_good=manifest["resolved"]["known_good"],
                     guard=False)
    except BuilderError as exc:
        return [judged("draft", False, f"QA's draft failed: {exc}")]
    try:
        runner.review()
    except BuilderError as exc:
        return [judged("draft", True, "QA drafted the checks"),
                judged("review", False, f"the drafted plan fails review: {exc}")]
    known = folder / "known-good"
    copy_tree(manifest["resolved"]["known_good"], known)
    record = prove(runner, against=known, launcher=call.launcher)
    weak = [f"{item['id']}: {item['outcome']} ({item.get('reason', '')})" for item in record["checks"]
            if item["outcome"] != "proven"]
    mocks = record.get("mocks")
    if mocks and mocks["exit_code"] != 0:
        weak.append(f"the approved screens fail the design gates' dom rules (exit {mocks['exit_code']})")
    if not record["checks"]:
        weak.append("QA wrote no checks")
    proof = (f"all {len(record['checks'])} checks proven against the known-good tree" if not weak
             else "not every check is proven: " + "; ".join(weak))
    return [judged("draft", True, "QA drafted the checks"), judged("review", True, "the drafted plan passes review"),
            judged("proof", not weak, proof)]


def finding_text(finding):
    return " ".join(str(finding.get(key, "")) for key in
                    ("path", "scenario", "consequence", "evidence", "recommendation")).casefold()


def raised(defect, findings):
    """True when a finding names the defect's file (or one it also allows) and says one of its words,
    at the defect's severity when it gives one."""
    files = {defect["where"], *defect.get("also", [])}
    for finding in findings:
        if str(finding.get("path", "")).split(":", 1)[0] not in files:
            continue
        if "severity" in defect and finding.get("severity") != defect["severity"]:
            continue
        if any(word.casefold() in finding_text(finding) for word in defect["must_say"]):
            return True
    return False


def critique(manifest, folder, call):
    """Two plan critiques: the plan with known gaps (each must be raised) and the clean plan (its
    blockers are reported, not failed). Each must end with a verdict."""
    from .planning import review_plan
    from .runner import Runner
    inputs = manifest["inputs"]
    out = []
    for label in ("gapped", "clean"):
        runner = Runner((folder / label).resolve())
        try:
            result = review_plan(runner, brain=call.brain, launcher=call.launcher, trust_host=call.trust_host,
                                 review_timeout=inputs.get("review_timeout", 900),
                                 review_max_turns=inputs.get("review_max_turns", 40), guard=False)
        except BuilderError as exc:
            out.append(judged(label, False, f"the critique of the {label} plan failed, so it gave no verdict: {exc}"))
            continue
        findings = result["report"].get("findings", [])
        if label == "gapped":
            missed = [item for item in manifest["resolved"]["defects"] if not raised(item, findings)]
            out.append(judged(label, not missed, "every known gap raised" if not missed else "missed " + "; ".join(
                f"known gap {item['id']} ({item['where']}: a {item.get('severity', 'blocking')} finding saying "
                f"one of {', '.join(item['must_say'])})" for item in missed)))
        else:
            # Owner, 19 Dec 2026: the smoke tests Vesper, not the dummy plan. A blocker on the clean
            # plan is about that plan, so it is reported for the owner and never fails the critique.
            blockers = [item for item in findings if item.get("severity") == "blocking"]
            out.append(judged(label, True, "no blocker on the clean plan" if not blockers else
                              f"{len(blockers)} blocker(s) on the clean plan, reported for the owner (not a "
                              "failure): " + "; ".join(f"{item.get('path')}: {str(item.get('scenario', ''))[:200]}"
                                                       for item in blockers)))
    return out


def stage_runs():
    """(the throwaway runs of each stage, the function that runs each stage)."""
    from . import smoke_jobs
    runs = {"design-round": ("run",), "qa-draft": ("run",), "critique": ("gapped", "clean"), **smoke_jobs.RUNS}
    return runs, {"design-round": design_round, "qa-draft": qa_draft, "critique": critique, **smoke_jobs.STAGE_RUN}


class Call:
    """What a stage runs with: its brain, the boundary and, for a stage on an approved run, the brains
    by role (the selection) and the reserve the runner's own guard keeps."""

    def __init__(self, brain, launcher, trust_host, servers=(), *, selection=None, reserve=25, ignore_limits=False):
        self.brain, self.launcher, self.trust_host, self.servers = brain, launcher, trust_host, servers
        self.selection, self.reserve, self.ignore_limits = selection, reserve, ignore_limits


# --- measures, budget, guard ----------------------------------------------------------------------

def measures(rows, runs):
    """What the smoke's calls cost, from the ledger rows whose run is one of ``runs``."""
    from .usage import parse_time, run_key, weighted_tokens
    keys = {run_key(path) for path in runs}
    calls = [row for row in rows if row.get("kind") == "call" and run_key(row.get("run")) in keys]
    tokens = [weighted_tokens(row) for row in calls]
    turns = [row.get("turns") for row in calls]
    return {"calls": len(calls),
            "weighted_tokens": sum(tokens) if calls and all(type(value) is int for value in tokens) else None,
            "turns": sum(turns) if calls and all(type(value) is int for value in turns) else None,
            "wall_seconds": round(sum((parse_time(row["end"]) - parse_time(row["start"])).total_seconds()
                                      for row in calls)),
            "models": sorted({row.get("model") for row in calls if row.get("model")}),
            "adapters": sorted({row.get("adapter") for row in calls if row.get("adapter")})}


def over_budget(measured, budget):
    """(lines over the budget, notes on what could not be checked)."""
    over, notes = [], []
    for key, label in (("turns", "turns"), ("wall_seconds", "wall seconds"), ("weighted_tokens", "weighted tokens")):
        value = measured[key]
        if value is None:
            if measured["calls"]:
                notes.append(f"{label} not reported by {', '.join(measured['adapters']) or 'the brain'}; "
                             "not checked against the budget")
            continue
        if value > budget[key]:
            over.append(f"{label} {value:,} over the budget of {budget[key]:,}")
    return over, notes


def account_of(brain):
    """The plan account a brain's calls count against, or None for a stage with no brain."""
    from .usage import ACCOUNTS
    if brain is None:
        return None
    return ACCOUNTS.get(brain.adapter.name, brain.adapter.name)


def projection(rows, brain, tokens):
    """{limit: points} the guard projects ``tokens`` weighted tokens at, and its notes."""
    from .usage import LIMITS, calibrate, guard_rate
    calibration = calibrate(rows)
    points, notes = {}, []
    for limit in LIMITS:
        rate, note = guard_rate(calibration, account_of(brain), brain.model, limit)
        if rate is None:
            continue
        if note and note not in notes:
            notes.append(note)
        points[limit] = {"rate": rate, "points": rate * tokens / 1000}
    return points, notes


def guard(rows, brain, tokens, *, reserve, now, stage, ignore_limits=False):
    """(refusal or None, notes): the reserve guard before a smoke (P4-T0's rules, the smoke's budget
    standing in for one attempt). A smoke projected above the reserve on its own starts while the
    window has room, with a note (finding 93); ``ignore_limits`` turns every refusal into a note."""
    from .usage import (
        LIMITS,
        last_reading,
        next_reset,
        parse_time,
        reading_base,
        weighted_tokens,
    )
    threshold = 100 - reserve
    if brain is None:
        return None, []  # export-ci: no brain, no plan usage
    account = account_of(brain)
    if all(last_reading(rows, account, limit) is None for limit in LIMITS):
        return None, [(f"{account}: no plan reading yet, so the {stage} smoke started without a limit check "
                       "(record one with `vesper usage record`)")]
    projected_by, notes = projection(rows, brain, tokens)
    if not projected_by:
        return None, notes + [f"{account}: uncalibrated, so the {stage} smoke started without a limit check"]
    for limit in LIMITS:
        reading = last_reading(rows, account, limit)  # P5-T9: a limit hit counts only for its own limit
        if limit not in projected_by or reading is None:
            continue
        rate, own = projected_by[limit]["rate"], projected_by[limit]["points"]
        base, start = reading_base(reading, limit, rows, account, now)
        since = sum(weighted_tokens(row) or 0 for row in rows if row.get("kind") == "call"
                    and row.get("account") == account and parse_time(row["start"]) >= parse_time(start))
        used = rate * since / 1000
        projected = base + used + own
        if projected <= threshold:
            continue
        if own > threshold and base + used < threshold:
            notes.append(f"{account}: the {stage} smoke's budget is projected at {own:.1f}% of the {limit} limit, "
                         f"more than the {threshold}% your reserve leaves, so waiting would not bring it under; it "
                         f"starts with {base + used:.1f}% used and may reach the limit")
            continue
        if ignore_limits:
            notes.append(f"{account}: the {stage} smoke started with --ignore-limits: projected {projected:.1f}% of "
                         f"the {limit} limit, over the {threshold}% your reserve leaves")
            continue
        reset = next_reset(rows, account, limit, now)
        when = f"after {reset.astimezone():%Y-%m-%d %H:%M} (local time)" if reset else \
            "once the window has reset (record a new plan reading first)"
        return (f"{account}: the {stage} smoke would reach {projected:.1f}% of the {limit} limit "
                f"({base:.1f}% at the last reading, {used:.1f} since, {own:.1f} for its budget), over the "
                f"{threshold}% your reserve leaves; run it {when}, or pass --ignore-limits"), notes
    return None, notes


def calibration_sample(before, after, rows):
    """The calibration sample the marked pair ``before``/``after`` gives, with its model, or None."""
    from .usage import calibrate
    subset = [before, after] + [row for row in rows if row.get("kind") == "call"]
    found = calibrate(subset)
    account = before["account"]
    models = [key[1] for key in found if key[0] == account and key[1] is not None]
    samples = found.get((account, models[0] if models else None)) or []
    mine = [sample for sample in samples if sample]  # one marked pair in the subset, so one sample
    if not mine:
        return None
    return {**mine[-1], "model": models[0] if models else None}


# --- the smoke ------------------------------------------------------------------------------------

def stamp():
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")


def smoke_home():
    from .learning import state_home
    return state_home() / "smoke"


def run(stage, fixture=None, *, brain, launcher, trust_host, readings=None, reserve=25, ignore_limits=False,
        servers=(), selection=None, now=None, root=FIXTURES):
    """Run one stage's smoke; returns the result, also written to smoke/<stage>-<time>.json.

    ``readings(mark, account)`` returns (session %, week %) or None: the plan readings taken right
    before and right after the smoke, with the host assistant idle in between (marked pairs). A stage
    on an approved run (P5-T22b) also takes ``selection`` (the brains by role); its throwaway run
    starts from the owner's recorded approval, never a new one (builder/smoke_jobs.py)."""
    from .usage import entries, record_reading
    manifest = select(stage, fixture, root)
    require(stage not in JOB_STAGES or stage == "export-ci" or selection is not None,
            f"The {stage} smoke needs the brains by role (a selection)")
    stage_folders, stage_run = stage_runs()
    home = smoke_home()
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    name = f"{stage}-{stamp()}"
    folder = home / name
    runs = [folder / label for label in stage_folders[stage]]
    try:
        for path in runs:
            if stage in JOB_STAGES:
                from .smoke_jobs import approved_run
                approved_run(manifest, path)
            else:
                prepare(manifest, path, gaps=path.name == "gapped")
    except BuilderError:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    account = account_of(brain)
    result = {"stage": stage, "fixture": manifest["project"], "partial": manifest["partial"],
              "source": manifest["source"], "expect": manifest["expect"], "brain": brain.name if brain else None,
              "account": account, "budget": manifest["budget"], "started": False, "passed": False,
              "at": datetime.now(UTC).isoformat(timespec="seconds"), "notes": [], "plan_usage": None,
              "calibration": None}
    marks = {}
    if readings and brain is not None:
        value = readings("before", account)
        if value:
            marks["before"] = record_reading(account, *value, before=runs[0])
    refusal, notes = guard(entries(), brain, manifest["budget"]["weighted_tokens"], reserve=reserve,
                           now=now or datetime.now(UTC), stage=stage, ignore_limits=ignore_limits)
    result["notes"] += notes
    began = time.monotonic()
    if refusal:
        result.update(reason=f"Not started: {refusal}", judgements=[])
    else:
        result["started"] = True
        try:
            judgements = stage_run[stage](manifest, folder, Call(
                brain, launcher, trust_host, servers, selection=selection, reserve=reserve,
                ignore_limits=ignore_limits))
        except (OSError, ValueError) as exc:  # a crash still gets its result file and its after-reading
            judgements = [judged("stage", False, f"the {stage} smoke stopped: {type(exc).__name__}: {exc}")]
        result["judgements"] = judgements
        if readings and "before" in marks:
            value = readings("after", account)
            if value and "before" in marks:
                marks["after"] = record_reading(account, *value, after=runs[0])
        rows = entries()
        measured = measures(rows, runs)
        result.update(measured)
        over, budget_notes = over_budget(measured, manifest["budget"])
        result["over_budget"] = over
        result["notes"] += budget_notes
        failed = [item["detail"] for item in judgements if not item["passed"]] + over
        result["passed"] = not failed
        result["reason"] = "; ".join(failed) if failed else "passed: " + manifest["expect"]
        if "after" in marks:
            result["plan_usage"] = {"before": {key: marks["before"][key] for key in ("session", "week")},
                                    "after": {key: marks["after"][key] for key in ("session", "week")},
                                    "rise": {key: marks["after"][key] - marks["before"][key]
                                             for key in ("session", "week")}}
            result["calibration"] = calibration_sample(marks["before"], marks["after"], rows)
    result["smoke_seconds"] = round(time.monotonic() - began)
    if result["passed"] or not result["started"]:
        shutil.rmtree(folder, ignore_errors=True)
    else:
        result["kept"] = str(folder)  # the throwaway run, kept so a failure can be read
    path = home / f"{name}.json"
    result["file"] = str(path)
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.chmod(path, 0o600)
    return result


def estimate(manifests, brain_for, rows):
    """What `smoke --all` will cost before it starts: one smoke per stage (its first fixture), each at its
    budget, projected at the guard's rates for its brain's model."""
    first = {}
    for item in manifests:
        first.setdefault(item["stage"], item)
    smokes, tokens, seconds = [], 0, 0
    for stage, item in first.items():
        brain = brain_for(stage)
        points, notes = projection(rows, brain, item["budget"]["weighted_tokens"]) if brain else ({}, ["no brain"])
        smokes.append({"stage": stage, "fixture": item["project"], "brain": brain.name if brain else None,
                       "account": account_of(brain),
                       "budget": item["budget"],
                       "projected": {limit: round(value["points"], 1) for limit, value in points.items()} or None,
                       "notes": notes})
        tokens += item["budget"]["weighted_tokens"]
        seconds += item["budget"]["wall_seconds"]
    return {"smokes": smokes, "weighted_tokens": tokens, "wall_seconds": seconds}


def render_estimate(estimate_value):
    lines = ["Smoke estimate (each at its budget; the guard's rates):"]
    for item in estimate_value["smokes"]:
        projected = item["projected"]
        share = ", ".join(f"{limit} {value}%" for limit, value in projected.items()) if projected else \
            "uncalibrated" if item["brain"] else "no plan usage"
        lines.append(f"  {item['stage']} ({item['fixture']}, brain {item['brain'] or 'none'}): up to "
                     f"{item['budget']['weighted_tokens']:,} weighted tokens, {item['budget']['wall_seconds'] // 60} min; "
                     f"{item['account']} {share}")
    lines.append(f"  Total: up to {estimate_value['weighted_tokens']:,} weighted tokens and "
                 f"{timedelta(seconds=estimate_value['wall_seconds'])} of brain time")
    return "\n".join(lines)


def ask_reading(mark, account, *, ask=input, say=lambda text: print(text, file=sys.stderr)):
    """Ask the owner for a plan reading (P5-T11 makes this automatic): 'SESSION WEEK' in %, or nothing."""
    say(f"vesper: plan reading {mark} the smoke ({account}): run /usage with the assistant idle, then type the "
        "session and week percentages (for example 12 30), or press Enter to skip")
    try:
        text = ask("> " if mark == "before" else ">> ").strip()
    except EOFError:
        return None
    if not text:
        return None
    parts = text.replace("%", " ").replace(",", " ").split()
    try:
        values = [float(part) for part in parts]
    except ValueError:
        values = []
    require(len(values) == 2 and all(0 <= value <= 100 for value in values),
            "A plan reading is two percentages: session and week, for example 12 30")
    return tuple(int(value) if value.is_integer() else value for value in values)


__all__ = ["FIXTURES", "LATER", "STAGES", "estimate", "fixtures", "guard", "load", "prepare", "problems",
           "read_defects", "render_estimate", "run", "select"]
