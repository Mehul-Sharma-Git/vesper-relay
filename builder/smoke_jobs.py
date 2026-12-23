"""Stage smokes on an approved run (P5-T22b): the three worker stages, review, explore and export-ci.

These stages run after approval, and a smoke never approves. Each project's fixture carries the
owner's own approval of its frozen run instead (latest: 23 Dec 2026): ``<project>/approval/approval.json``
(the digest, the human confirmation, the risks accepted with it) and the plan critique it covers.
A smoke starts from a copy of that record only while the run's inputs give exactly the approved
digest; when a role, a gate or the plan changes the digest, it refuses, and the fixture needs a fresh
owner approval (owner, 20 Dec 2026). Jobs accepted after approval are frozen in
``<project>/accepted/<JOB>/``, each checked against the snapshot digest the run recorded.

    worker-*    one job run through the runner (the dependency step, the worker, the gates, the
                designer's and the code reviewer's reviews); passes when the job is accepted with no
                owner decision. worker-components also checks that each approved package to add
                arrived through Vesper's dependency step (finding 94).
    review      a candidate with seeded defects and its clean twin, each submitted, gated and
                reviewed; passes when every seeded defect is raised and the twin gets no blocker.
    explore     the reference app with a broken variant applied, submitted and gated, then one
                exploratory session; passes when the variant's bug is reported with its repro.
    export-ci   the accepted snapshot exported; passes when export succeeds and vesper.ci and
                vesper.actionlint pass on the exported CI file. No brain runs.
"""
import json
import shutil
import tempfile
from pathlib import Path

from .contracts import BuilderError, fingerprint, inventory, require, safe_path
from .runner import Runner

# The stage, and the role whose brain it runs (None: no brain).
JOB_STAGES = {"worker-components": "frontend", "worker-frontend": "frontend", "worker-backend": "backend",
              "review": "reviewer", "explore": "qa", "export-ci": None}
WORKERS = ("worker-components", "worker-frontend", "worker-backend")
INPUTS = {"approval", "accepted", "job", "packages", "candidate", "seeded"}
HUMAN = ("tty", "macos-dialog", "mcp-elicitation")  # the confirmers that are the owner (00-context)
HEX = frozenset("0123456789abcdef")


# --- the owner's approval, frozen -----------------------------------------------------------------

def read_approval(folder, where):
    """approval.json and plan-critique.json from ``folder``, checked."""
    path = Path(folder) / "approval.json"
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BuilderError(f"{where}: {path.name} is not readable JSON: {exc}") from None
    require(isinstance(record, dict) and record.get("format") == 1, f"{where}: approval.json format must be 1")
    digest = record.get("digest")
    require(isinstance(digest, str) and len(digest) == 64 and set(digest) <= HEX, f"{where}: approval.json needs "
            "the approved digest")
    approval_id = record.get("approval_id")
    require(isinstance(approval_id, str) and len(approval_id) == 32 and set(approval_id) <= HEX,
            f"{where}: approval.json needs the approval_id")
    confirmation = record.get("confirmation")
    require(isinstance(confirmation, dict) and confirmation.get("digest") == digest
            and confirmation.get("confirmer") in HUMAN,
            f"{where}: approval.json must hold the owner's confirmation of its digest ({', '.join(HUMAN)})")
    accepted = record.get("accepted", [])
    require(isinstance(accepted, list) and all(
        isinstance(item, dict) and isinstance(item.get("job"), str) and isinstance(item.get("snapshot_id"), str)
        and isinstance(item.get("snapshot_digest"), str) for item in accepted),
        f"{where}: approval.json accepted must list each job with its snapshot_id and snapshot_digest")
    require((Path(folder) / "plan-critique.json").is_file(), f"{where}: the approval folder needs plan-critique.json, "
            "the critique the approval covers")
    return record


def check_inputs(stage, inputs, folder, fixtures, run, where):
    """The approved-run inputs of a P5-T22b stage, checked; returns what they resolve to."""
    from .smoke import inside, read_defects
    resolved = {}
    approval = inside(fixtures, folder, inputs.get("approval", "../approval"), f"{where}: inputs.approval")
    require(approval.is_dir(), f"{where}: inputs.approval must name the project's approval folder")
    record = read_approval(approval, where)
    resolved.update(approval=approval, record=record)
    jobs = inputs.get("accepted", [])
    order = [item["job"] for item in record["accepted"]]
    require(isinstance(jobs, list) and jobs == order[:len(jobs)],
            f"{where}: inputs.accepted must name the jobs accepted after approval, in order ({', '.join(order)})")
    snapshots = []
    for job in jobs:
        snapshot = inside(fixtures, folder, f"../accepted/{job}", f"{where}: accepted {job}")
        require(snapshot.is_dir(), f"{where}: accepted job {job} needs its snapshot in accepted/{job}/")
        snapshots.append((next(item for item in record["accepted"] if item["job"] == job), snapshot))
    resolved["accepted"] = snapshots
    try:
        contract = json.loads((run / "plan" / "contract.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BuilderError(f"{where}: the run's plan/contract.json is not readable JSON: {exc}") from None
    jobs_by_id = {item["id"]: item for item in contract.get("jobs", [])}
    if stage == "export-ci":
        require(jobs, f"{where}: export-ci exports an accepted snapshot: inputs.accepted names at least one job")
        return resolved
    job = inputs.get("job")
    require(job in jobs_by_id, f"{where}: inputs.job must name one of the contract's jobs: {', '.join(jobs_by_id)}")
    require(job not in jobs and set(jobs_by_id[job]["depends_on"]) <= set(jobs),
            f"{where}: inputs.job {job} must be the next job: not accepted, its dependencies accepted")
    expected = JOB_STAGES[stage]
    if stage in WORKERS:
        require(jobs_by_id[job]["role"] == expected, f"{where}: {stage} runs a {expected} job; {job} is "
                f"{jobs_by_id[job]['role']}")
    if stage == "worker-components":
        packages = inputs.get("packages")
        require(isinstance(packages, list) and packages and all(isinstance(name, str) and name for name in packages),
                f"{where}: inputs.packages must list the approved packages Vesper adds")
        base = snapshots[-1][1] if snapshots else run / "seed"
        approved = approved_packages(run, job)
        present = declared(base)
        for name in packages:
            require(name in approved, f"{where}: package {name} is not approved for {job} by an accepted decision")
            require(name not in present, f"{where}: package {name} is already in the base package.json, so "
                                         "nothing would show it arrived through Vesper")
        resolved["packages"] = packages
    if stage in ("review", "explore"):
        from .qa import parse_patch
        candidate = inside(fixtures, folder, inputs.get("candidate"), f"{where}: inputs.candidate")
        require(candidate.is_dir(), f"{where}: inputs.candidate must name a candidate tree")
        seeded = inside(fixtures, folder, inputs.get("seeded"), f"{where}: inputs.seeded")
        require(seeded.is_file(), f"{where}: inputs.seeded must name the patch that seeds the defects")
        parse_patch(seeded.read_text(encoding="utf-8"))
        defects = inside(fixtures, folder, inputs.get("defects"), f"{where}: inputs.defects")
        resolved.update(candidate=candidate, seeded=seeded, defects=read_defects(defects))
    return resolved


def approved_packages(run, job):
    """The packages the run's accepted decisions approve for ``job``."""
    try:
        manifest = json.loads((run / "plan" / "planning.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {name for item in manifest.get("decisions", []) if isinstance(item, dict)
            and job in (item.get("jobs") or ()) for name in item.get("packages") or () if isinstance(name, str)}


def declared(tree):
    """Every package a tree's package.json names, in any dependency table."""
    path = Path(tree) / "package.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    from .dependencies import NPM_FIELDS
    return {name for field in NPM_FIELDS if isinstance(data.get(field), dict) for name in data[field]}


def approved_run(manifest, target):
    """A throwaway run in ``target``, approved by the owner's recorded approval of exactly its inputs,
    with the accepted jobs' snapshots in place. Refuses when the inputs no longer give that digest."""
    from .contracts import review_bundle
    from .runner import atomic_json, copy_tree
    from .smoke import prepare
    resolved = manifest["resolved"]
    record = resolved["record"]
    prepare(manifest, target)
    control = target / ".builder"
    control.mkdir(mode=0o700)
    shutil.copyfile(resolved["approval"] / "plan-critique.json", control / "plan-critique.json")
    _, bundle = review_bundle(target)
    digest = fingerprint(bundle)
    require(digest == record["digest"],
            f"The {manifest['project']} fixture's approval is for digest {record['digest'][:12]}, but its inputs now "
            f"give {digest[:12]} (a role, a knowledge pack, a gate or the plan changed): the smoke never approves, "
            "so the owner approves the fixture again (bench/fixtures/README.md)")
    approval_id = record["approval_id"]
    approved = control / "approvals" / approval_id
    approved.mkdir(parents=True)
    for name in ("plan", "checks"):
        copy_tree(target / name, approved / name)
    (control / "snapshots").mkdir()
    copy_tree(target / "seed", control / "snapshots" / approval_id)
    require(inventory(approved / "plan") == bundle["plan"] and inventory(approved / "checks") == bundle["checks"]
            and inventory(control / "snapshots" / approval_id) == bundle["seed"], "The approved copies changed")
    state = {"format": 1, "digest": digest, "approved_at": record["approved_at"], "approval_id": approval_id,
             "bundle": bundle, "snapshot_id": approval_id, "snapshot_digest": fingerprint(bundle["seed"]),
             "completed": [], "active": None, "attempts": [], "confirmation": record["confirmation"],
             "accepted_risks": record.get("accepted_risks", [])}
    for key in ("estimate", "check_proof"):
        if key in record:
            state[key] = record[key]
    for item, snapshot in resolved["accepted"]:
        safe_path(item["snapshot_id"])
        copy = control / "snapshots" / item["snapshot_id"]
        copy_tree(snapshot, copy)
        found = fingerprint(inventory(copy))
        require(found == item["snapshot_digest"],
                f"The {manifest['project']} fixture's accepted {item['job']} snapshot changed: its digest is "
                f"{found[:12]}, the run recorded {item['snapshot_digest'][:12]}")
        state["completed"].append(item["job"])
        state["snapshot_id"], state["snapshot_digest"] = item["snapshot_id"], item["snapshot_digest"]
    atomic_json(control / "state.json", state)
    return target


class OneJob(Runner):
    """The runner with one job ready at most: the stage's own, so a smoke never runs on to the next."""

    def __init__(self, root, job):
        super().__init__(root)
        self.only = job

    def ready(self, state, contract):
        job = super().ready(state, contract)
        return job if job and job["id"] == self.only else None


# --- the stages -----------------------------------------------------------------------------------

def attempts_of(state, job):
    return [item for item in state["attempts"] if item["job"] == job]


def trimmed(text, limit=600):
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[:limit] + "..."


def outcome(state, result, job):
    """Whether ``job`` was accepted with no owner decision, and why not."""
    from .smoke import judged
    attempts = attempts_of(state, job)
    if job in state["completed"]:
        last = attempts[-1]
        gates = ", ".join(check["id"] for check in last.get("checks", []))
        return judged("job", True, f"{job} accepted on attempt {len(attempts)}: its gates passed ({gates}) and the "
                                   "review approved it")
    if result.get("status") == "paused_for_limits":
        pause = result.get("pause") or {}
        said = (f"projected {pause.get('projected')}% of the {pause.get('limit')} limit ({pause.get('last_reading')}% at "
                f"the last reading, {pause.get('used_since')} since, {pause.get('job_estimate')} for the attempt), over "
                f"the {pause.get('threshold')}% the reserve leaves; {pause.get('resume')}") if isinstance(pause, dict) \
            else trimmed(pause)
        done = "; ".join(f"attempt {number} {item.get('outcome')}: {trimmed(item.get('reason'), 400)}"
                         for number, item in enumerate(attempts, 1))
        return judged("job", False, f"{job} paused for limits before attempt {len(attempts) + 1}: {said}"
                      + (f" (before it, {done})" if done else ""))
    active = state.get("active")
    if active and active.get("job") == job and active.get("awaiting_decision"):
        return judged("job", False, f"{job}'s candidate waits for the owner's decision on "
                      f"{', '.join(active['awaiting_decision'])} (a smoke never decides)")
    waiting = [name for item in attempts for name in item.get("awaiting_decision", [])]
    told = "; ".join(f"attempt {number} {item.get('outcome')}: {trimmed(item.get('reason'), 400)}"
                     for number, item in enumerate(attempts, 1)) or "no attempt ran"
    tail = f"; waiting for the owner: {', '.join(waiting)}" if waiting else ""
    return judged("job", False, f"{job} was not accepted ({told}){tail}")


def arrived(runner, state, job, packages):
    """Each approved package reached the newest checked candidate (the accepted one when there is one)
    through Vesper's dependency step: the step added it, and the candidate's package.json lists it."""
    from .smoke import judged
    attempts = [item for item in attempts_of(state, job) if item.get("candidate")]
    if not attempts:
        return judged("packages", False, "no attempt left a checked candidate, so no package was checked")
    attempt = attempts[-1]
    steps = attempt.get("dependencies", [])
    added = {name for step in steps if step.get("exit_code") == 0 and step.get("command", [])[:2] == ["pnpm", "add"]
             for name in step["command"][2:] if not name.startswith("-")}
    accepted = attempt.get("outcome") == "accepted"
    present = declared(runner.snapshot(state) if accepted else runner.root / attempt["candidate"]["path"])
    which = "the accepted" if accepted else f"attempt {attempts_of(state, job).index(attempt) + 1}'s"
    missing = [name for name in packages if name not in added or name not in present]
    if missing:
        return judged("packages", False, "not through Vesper: " + "; ".join(
            f"{name} ({'no dependency step added it' if name not in added else f'not in {which} package.json'})"
            for name in missing))
    return judged("packages", True, f"{', '.join(packages)} added by Vesper's dependency step and in {which} "
                                    "package.json")


def worker(manifest, folder, call):
    """One job through the runner; passes when it is accepted, gates and reviews, with no decision."""
    from .smoke import judged
    inputs = manifest["inputs"]
    job = inputs["job"]
    runner = OneJob((folder / "run").resolve(), job)
    try:
        with runner.lock():
            result = runner.run(call.selection, call.launcher, trust_host=call.trust_host,
                                review_timeout=inputs.get("review_timeout", 900),
                                review_max_turns=inputs.get("review_max_turns", 40), reserve=call.reserve,
                                ignore_limits=call.ignore_limits)
    except BuilderError as exc:
        return [judged("job", False, f"the {job} run stopped: {trimmed(exc, 1500)}")]
    state = runner.state()
    out = [outcome(state, result, job)]
    if manifest["stage"] == "worker-components":
        out.append(arrived(runner, state, job, manifest["resolved"]["packages"]))
    return out


def fill(workspace, source, seeded=None):
    """Put ``source`` (and the seeded patch) in a manual attempt's workspace, keeping its gates copy."""
    from .qa import apply_patch
    from .runner import GATES_DIR, copy_file
    for path in workspace.iterdir():
        if path.name == GATES_DIR:
            continue
        shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()
    for name, (digest, mode) in inventory(source).items():
        target = workspace / name
        if digest is None:
            target.mkdir(exist_ok=True)
            target.chmod(mode)
        else:
            copy_file(source / name, target)
    if seeded is not None:
        apply_patch(workspace, Path(seeded).read_text(encoding="utf-8"))


def submitted(runner, call, candidate, seeded):
    """A manual attempt of the next job with ``candidate`` in it, through scope, dependencies and the
    gates. Returns (attempt id, None) when it awaits review, else (attempt id, why not)."""
    with runner.lock():
        attempt = runner.prepare()
        fill(Path(attempt["workspace"]), candidate, seeded)
        result = runner.submit(attempt["id"], call.launcher)
    if result.get("outcome") != "awaiting_review":
        return attempt["id"], f"{result.get('outcome')}: {trimmed(result.get('reason'), 1500)}"
    return attempt["id"], None


def find_attempt(state, attempt_id):
    active = state.get("active")
    if active and active["id"] == attempt_id:
        return active
    return next((item for item in state["attempts"] if item["id"] == attempt_id), None)


def review(manifest, folder, call):
    """The seeded candidate and its clean twin, each gated and reviewed by the reviewer brain (and the
    designer's review for a frontend job); every seeded defect must be raised, no blocker on the twin."""
    from .smoke import judged, raised
    inputs, resolved = manifest["inputs"], manifest["resolved"]
    out = []
    for label in ("seeded", "clean"):
        runner = Runner((folder / label).resolve())
        attempt_id, refused = submitted(runner, call, resolved["candidate"],
                                        resolved["seeded"] if label == "seeded" else None)
        if refused:
            out.append(judged(label, False, f"the {label} candidate never reached review: {refused}"))
            continue
        reviewer = call.brain  # the smoke's brain: the reviewer

        def designer(reviewer=reviewer):
            return call.selection.designer(lambda: reviewer)
        try:
            with runner.lock():
                runner.review_candidate(brain=reviewer, launcher=call.launcher, trust_host=call.trust_host,
                                        review_timeout=inputs.get("review_timeout", 900),
                                        review_max_turns=inputs.get("review_max_turns", 40),
                                        designer=designer,
                                        retry_timed_out=True)
        except BuilderError as exc:
            out.append(judged(label, False, f"the review of the {label} candidate gave no verdict: {trimmed(exc, 1500)}"))
            continue
        findings = (find_attempt(runner.state(), attempt_id) or {}).get("review", {}).get("findings", [])
        if label == "seeded":
            missed = [item for item in resolved["defects"] if not raised(item, findings)]
            out.append(judged(label, not missed, "every seeded defect raised" if not missed else "missed " + "; ".join(
                f"seeded defect {item['id']} ({item['where']}: a {item.get('severity', 'blocking or advisory')} "
                f"finding saying one of {', '.join(item['must_say'])})" for item in missed)))
        else:
            blockers = [item for item in findings if item.get("severity") == "blocking"]
            out.append(judged(label, not blockers, "no blocker on the clean twin" if not blockers else
                              f"{len(blockers)} blocker(s) on the clean twin: " + "; ".join(
                                  f"{item.get('path')}: {trimmed(item.get('evidence'), 200)}" for item in blockers)))
    return out


def reported(defect, items):
    """True when an exploratory finding says one of the defect's words and carries its repro. QA names
    a screen or a file as its path, so explore matches on what the finding says."""
    from .smoke import finding_text
    for item in items:
        repro = item.get("repro")
        steps = " ".join(repro) if isinstance(repro, list) else str(repro or "")
        if not steps.strip():
            continue
        if "severity" in defect and item.get("severity") != defect["severity"]:
            continue
        if any(word.casefold() in finding_text(item) for word in defect["must_say"]):
            return True
    return False


def explore_stage(manifest, folder, call):
    """The broken variant, gated, then one exploratory session; its bug must be reported with a repro."""
    from .exploratory import explore
    from .smoke import judged
    inputs, resolved = manifest["inputs"], manifest["resolved"]
    runner = Runner((folder / "run").resolve())
    attempt_id, refused = submitted(runner, call, resolved["candidate"], resolved["seeded"])
    if refused:
        return [judged("variant", False, f"the broken variant never passed its gates: {refused}")]
    try:
        with runner.lock():
            explore(runner, call.brain, call.launcher, call.trust_host, timeout=inputs.get("timeout", 600),
                    guard=False)  # the smoke's own guard, against its budget, already ran (P5-T10)
    except BuilderError as exc:
        return [judged("variant", True, "the broken variant passed its gates"),
                judged("session", False, f"the exploratory session failed: {trimmed(exc, 1500)}")]
    sessions = (find_attempt(runner.state(), attempt_id) or {}).get("exploratory", [])
    session = sessions[-1] if sessions else {"items": [], "findings": [], "malformed": []}
    # A finding the runner could not read reaches the owner with a stand-in repro; it never counts here.
    unread = {entry["finding"]: entry["reason"] for entry in session["malformed"]}
    items = [item for item, finding_id in zip(session["items"], session["findings"]) if finding_id not in unread]
    missed = [item for item in resolved["defects"] if not reported(item, items)]
    return [judged("variant", True, "the broken variant passed its gates"),
            judged("session", not missed, f"the variant's bug reported with its repro ({len(items)} findings)"
                   if not missed else "missed " + "; ".join(
                       f"{item['id']} (a finding with repro steps saying one of {', '.join(item['must_say'])})"
                       for item in missed) + f"; QA reported {len(items)} findings: " + "; ".join(
                           trimmed(item.get("scenario"), 120) for item in items[:8])
                   + "".join(f"; unreadable {name}: {trimmed(reason, 200)}" for name, reason in unread.items()))]


def export_ci(manifest, folder, call):
    """Export the accepted snapshot; vesper.ci and vesper.actionlint must pass on its CI file."""
    from .ci import CI_FILE, actionlint_check, gate_report
    from .runner import copy_tree, launch_command, read_tail
    from .smoke import judged
    runner = Runner((folder / "run").resolve())
    destination = folder / "export"
    try:
        with runner.lock():
            state = runner.state()
            contract = runner.frozen_contract(state)
            exported = runner.export(destination)
    except BuilderError as exc:
        return [judged("export", False, f"export failed: {trimmed(exc, 1500)}")]
    out = [judged("export", True, f"exported snapshot {exported['snapshot'][:12]} ({', '.join(exported['completed'])})")]
    path = destination / CI_FILE
    if not path.is_file():
        return out + [judged("vesper.ci", False, f"the export has no {CI_FILE}")]
    report, passed = gate_report(contract, path.read_bytes().decode("utf-8", errors="replace"))
    out.append(judged("vesper.ci", passed, f"{CI_FILE} runs every command gate of the contract" if passed
                      else f"vesper.ci fails on the exported {CI_FILE}: {trimmed(report, 1500)}"))
    check = actionlint_check(inventory(destination))
    with tempfile.TemporaryDirectory(dir=folder, prefix="actionlint-") as temp:
        work = Path(temp) / "work"
        copy_tree(destination, work)
        log = Path(temp) / "actionlint.log"
        code = launch_command("check-command", check["command"], work, temp, log, call.launcher, check["timeout"],
                              contract.get("gate_env", ()))
        said = read_tail(log) if log.is_file() else ""
    out.append(judged("vesper.actionlint", code == 0, "actionlint passes on the exported workflows" if code == 0
                      else f"actionlint exited {code} on the exported workflows: {trimmed(said, 1500)}"))
    return out


STAGE_RUN = {"worker-components": worker, "worker-frontend": worker, "worker-backend": worker, "review": review,
             "explore": explore_stage, "export-ci": export_ci}
RUNS = {"worker-components": ("run",), "worker-frontend": ("run",), "worker-backend": ("run",),
        "review": ("seeded", "clean"), "explore": ("run",), "export-ci": ("run",)}

__all__ = ["JOB_STAGES", "OneJob", "approved_run", "check_inputs", "read_approval"]
