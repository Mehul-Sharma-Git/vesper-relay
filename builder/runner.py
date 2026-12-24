"""Single-writer state machine with frozen checks and verified snapshots."""
import fcntl
import json
import os
import shutil
import stat
import sys
import tempfile
from contextlib import ExitStack, contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from . import handoff_mcp
from .amendments import (
    package as checks_package,  # the approved checks plus any added after (P2-T6)
)
from .brains import REPLY_LIMIT, launch, parse_result, reply_path, typed_handoff, usage
from .brains import command as brain_command
from .brains import tools as brain_tools
from .brains.mcp import servers_for
from .contracts import (
    BuilderError,
    fingerprint,
    inventory,
    owned,
    read_json,
    require,
    review_bundle,
    reviewed_contract,
    safe_path,
)
from .knowledge import MOUNT as KNOWLEDGE_MOUNT
from .knowledge import write_tree
from .pause import LimitReached
from .process import kept_awake, run_process
from .providers import (
    CLAIM_LENGTH,
    CUT_MARK,
    GATES_DIR,
    design_deviations,
    labelled_claims,
    review_limits,
    worker_prompt,
)
from .review_gate import (
    DESIGN_LENS,
    LENS_FOCUS,
    LENS_PASSAGES,
    LENSES,
    PROMISE_LENSES,
    SECURITY_BASELINE,
    changed_line_count,
    coverage_warning,
    downgrade,
    needs_security,
    report_schema,
    security_checklist,
    size_note,
    source_files,
    touched_code,
    validate_report,
    with_design,
    write_diff,
)
from .review_gate import merge as merge_lenses
from .review_gate import prompt as review_prompt
from .sandbox import Sandbox, check_job, command_job

# VESPER_REGRESSION runs Vesper's whole baseline suite; 300 s stopped fitting on a Mac at P1-G
# (finding 40), and 900 s by P4-T13 (finding 82). 1800 s is the most a check may set.
# Near that limit (finding 112), P5-T24 split the gate into shards (builder/maintenance.py), not a higher number.
REGRESSION_TIMEOUT = 1800
# The reviewer's copy of each gate's log and of what gates saved (P2-T1).
REVIEW_LOG_LIMIT = 256_000
REVIEW_ARTIFACTS_LIMIT = 20_000_000
# A retry's review lists the blockers earlier reviews of its job raised (newest kept).
EARLIER_BLOCKERS_LIMIT = 20
DESIGN_SCREENS_LIMIT = 400  # side-by-side screenshots listed for the designer's review (P4-T3)
EARLIER_EVIDENCE_LIMIT = 600
HANDOFF_FOLDER = "handoff"  # an attempt's typed hand-off folder, mounted at /handoff (P4-T9)
# A retry's brief carries every earlier failure of its job, each cut to an equal share of this.
HISTORY_LIMIT = 12_000
FAILURE_LABELS = {"check": "failed a gate", "review": "rejected by the independent reviewer",
                  "provider": "the worker failed or timed out", "scope": "changed files outside the job's paths",
                  "integrity": "failed an integrity check", "environment": "hit a runner error",
                  "process": "skipped a required step",
                  "dependencies": "added a package no owner decision approves"}
TIMED_OUT = 124  # builder.process.run_process: the call hit its time limit


def owner_step(result):
    """What a run waits on its owner for, in words, or None (P5-T9: `run --wait` stops there)."""
    status = result.get("status")
    if status == "awaiting_decision":
        return ("Vesper is waiting for your decision on " + ", ".join(result.get("awaiting_decision") or ["a finding"])
                + ': run decide FINDING_ID --fix, or --accept-risk --reason "..."')
    if status == "blocked":
        return (f"Job {result.get('next_job')} has used its attempts: grant another with retry --reason \"...\", "
                "or decide what to change")
    if status == "complete":
        return "The run is complete: export it when you are ready (export DESTINATION)"
    return None


class ReviewTimedOut(BuilderError):
    """A launched review hit its time limit and wrote no reply: never a verdict (P4-T13)."""


def review_label(lens):
    return "Designer review" if lens == DESIGN_LENS else f"Reviewer ({lens} lens)" if lens else "Reviewer"


def replied(brain, response, log, launcher):
    """Whether a review call left a reply (its reply file, or a log that is its reply)."""
    output = reply_path(brain, response, log, launcher)
    try:
        return output is not None and output.is_file() and output.stat().st_size > 0
    except OSError:
        return False


def scope_changes(base, proposed, paths):
    """Paths that differ from the base, and those of them outside the job's paths (a new
    directory is allowed when it holds an owned path)."""
    changed = sorted(path for path in base.keys() | proposed.keys() if base.get(path) != proposed.get(path))
    denied = [
        path for path in changed
        if not owned(path, paths)
        and not (path not in base and proposed[path][0] is None
                 and any(item.startswith(path + "/") and item in proposed
                         and owned(item, paths) for item in changed))
    ]
    return changed, denied


def drop_python_caches(root, ignore=()):
    """Remove the __pycache__ folders a worker's own runs leave in its workspace. They are
    never product files (safe_path refuses the name), and one stray cache would otherwise
    reject the whole attempt unchecked (finding 49). A linked one is unlinked, never followed;
    ignored top-level folders are left alone."""
    for directory, folders, _ in os.walk(root):
        if Path(directory) == root:
            folders[:] = [name for name in folders if name not in ignore]
        if "__pycache__" in folders:
            folders.remove("__pycache__")
            cache = Path(directory) / "__pycache__"
            if cache.is_symlink():
                cache.unlink()
            else:
                shutil.rmtree(cache)


def copy_log_tail(source, destination, limit=REVIEW_LOG_LIMIT):
    """A gate log for the reviewer: whole, or its last part from a line start, under a first
    line that says how much was left out (failures are reported at the end)."""
    size = source.stat().st_size
    with source.open("rb") as file:
        if size <= limit:
            data = file.read()
        else:
            keep = limit - 120
            file.seek(size - keep)
            data = file.read()
            start = data.find(b"\n")
            data = data[start + 1:] if 0 <= start < 4096 else data
            data = (f"[earlier output omitted: showing the last {len(data)} of {size} bytes]\n").encode() + data
    destination.write_bytes(data)


def copy_artifacts(source, destination, limit=REVIEW_ARTIFACTS_LIMIT):
    """Copy the regular files gates saved, under safe names, until the size limit. Links are
    never followed. Returns the paths left out."""
    omitted, used = [], 0
    for folder, folders, files in os.walk(source):
        folders.sort()
        for name in sorted(files):
            path = Path(folder) / name
            relative = path.relative_to(source).as_posix()
            info = path.lstat()
            try:
                safe_path(relative)
            except BuilderError:
                omitted.append(relative)
                continue
            if not stat.S_ISREG(info.st_mode) or used + info.st_size > limit:
                omitted.append(relative)
                continue
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            copy_file(path, target)
            used += info.st_size
    return omitted


def attempt_history(previous, limit=HISTORY_LIMIT):
    """Every earlier failure of a job, oldest first; a long reason keeps its start and end."""
    if not previous:
        return None
    share = limit // len(previous)
    parts = []
    for number, item in enumerate(previous, 1):
        reason = (item.get("reason") or "").strip() or item["outcome"]
        if len(reason) > share:
            reason = reason[:share // 2] + "\n[...]\n" + reason[-(share // 2):]
        label = FAILURE_LABELS.get(item.get("failure_kind"), item["outcome"])
        parts.append(f"Attempt {number} ({label}):\n{reason}")
    return "\n\n".join(parts)


def stamp():
    return datetime.now(UTC).isoformat(timespec="seconds")


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_json(path, value):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            json.dump(value, file, indent=2, ensure_ascii=False)
            file.flush()
            os.fsync(file.fileno())
            os.replace(temporary, path)
            sync_dir(path.parent)
        finally:
            temporary.unlink(missing_ok=True)


def sync_tree(path):
    for directory, _, files in os.walk(path, topdown=False):
        for file in files:
            entry = Path(directory) / file
            # Only regular files: opening a link follows it, and opening a pipe blocks (P2-T1).
            if not stat.S_ISREG(entry.lstat().st_mode):
                continue
            with entry.open("rb") as stream:
                os.fsync(stream.fileno())
        sync_dir(Path(directory))
    sync_dir(path.parent)


def read_tail(path, limit=3500):
    with path.open("rb") as file:
        file.seek(max(0, path.stat().st_size - limit))
        return file.read().decode("utf-8", errors="replace").strip()


def copy_file(source, destination):
    shutil.copyfile(source, destination, follow_symlinks=False)
    if not Path(destination).is_symlink():
        shutil.copymode(source, destination, follow_symlinks=False)
    return destination


PLAN_NOTE = ("\n\nThe approved plan's files are in /plan, read-only: a path this brief writes as plan/X is "
             "/plan/X. Read the design there (screens, renders, components.json) and copy into your copy what "
             "the plan tells you to (fonts, images); copy nothing else from plan/ into the app.\n")


def copy_tree(source, destination, ignore=()):
    # copytree's directory copystat preserves extended attributes. Build the
    # tree from its recorded representation instead. Ignored top-level build
    # directories are left behind.
    destination.mkdir()
    entries = inventory(source, ignore)
    for name, (digest, _) in entries.items():
        if digest is None:
            (destination / name).mkdir()
        else:
            copy_file(source / name, destination / name)
    for name, (digest, mode) in reversed(list(entries.items())):
        if digest is None:
            (destination / name).chmod(mode)
    destination.chmod(stat.S_IMODE(source.stat().st_mode))


def remove_tree(path):
    """shutil.rmtree that also removes what sits in a folder without write permission (an approved
    snapshot may hold a read-only docs/; review note on #98)."""
    def opened(function, name, _):
        parent = Path(name).parent
        parent.chmod(stat.S_IMODE(parent.stat().st_mode) | stat.S_IRWXU)
        function(name)
    if path.exists():
        shutil.rmtree(path, **({"onexc": opened} if sys.version_info >= (3, 12) else {"onerror": opened}))


def discard_tree(path):
    """remove_tree as cleanup after a failure or a finished export: best effort, so it never hides the
    error that is already on its way out (round-1 note on #100)."""
    try:
        remove_tree(path)
    except OSError:
        pass


def gate_environment(temp, gate_env, path=os.defpath, dependencies=None):
    """The same fixed environment for every gate: home and tool caches live in the gate's temp dir.

    gate_env names approved host variables whose current values the gate also receives.
    dependencies is the run's shared dependency cache, given when the contract has build setup."""
    cache = Path(temp) / ".cache"
    env = {**{name: os.environ[name] for name in gate_env if name in os.environ},
           "PATH": path, "HOME": str(temp), "TMPDIR": str(temp),
           "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1", "GOTOOLCHAIN": "local",
           "XDG_CACHE_HOME": str(cache), "GOCACHE": str(cache / "go-build"), "GOPATH": str(Path(temp) / "go")}
    if dependencies is not None:
        # pnpm 10+ reads only pnpm_config_store_dir; older releases read npm_config_store_dir.
        store = str(dependencies / "pnpm-store")
        env.update(GOMODCACHE=str(dependencies / "go-mod"), PNPM_STORE_DIR=store,
                   pnpm_config_store_dir=store, npm_config_store_dir=store)
    return env


def launch_command(operation, command, work, temp, log, launcher, timeout, gate_env, dependencies=None,
                   extra_env=None, artifacts=None):
    """Run a bare-program argv in work: in the sandbox backend, through the launcher as
    `<operation> <work> -- argv`, or on the host with the program resolved on the runner's own PATH."""
    if isinstance(launcher, Sandbox):
        job = command_job(operation, command, work, dependencies=dependencies, gate_env=gate_env, extra=extra_env,
                          artifacts=artifacts)
        return launcher.run(job, input_text="", log=log, timeout=timeout)
    if launcher:
        argv, path = [launcher, operation, str(work), "--", *command], os.defpath
    else:
        program = shutil.which(command[0], path=os.environ.get("PATH", os.defpath))
        if not program:
            label = "Build setup" if operation == "setup" else "Command gate"
            log.write_text(f"{label} program not found on PATH: {command[0]}\n", encoding="utf-8")
            return 127
        argv = [program, *command[1:]]
        path = os.pathsep.join((os.path.dirname(program), os.defpath))
    env = gate_environment(temp, gate_env, path, dependencies)
    env.update(extra_env or {})
    if artifacts is not None:
        env["VESPER_ARTIFACTS"] = str(artifacts)
    return run_process(argv, cwd=work, input_text="", env=env, log=log, timeout=timeout)


def copy_build_dirs(source, target, ignore):
    """Copy what build setup left in ignored top-level entries, links kept as links."""
    for name in ignore:
        path = source / name
        if path.is_symlink():
            os.symlink(os.readlink(path), target / name)
        elif path.is_dir():
            shutil.copytree(path, target / name, symlinks=True)
        elif path.is_file():
            copy_file(path, target / name)


def execute_check(script_name, package_source, checks_manifest, candidate, candidate_manifest, log, launcher,
                  timeout=45, gate_env=(), artifacts=None, prepared=None, ignore=(), dependencies=None):
    """Give every gate the same isolated input layout, including baseline reproducers.

    The gate gets its own copy of the candidate, which it may write (a build's dist/, say), like a
    command gate's copy: prepared is the copy build setup ran in, whose ignored directories
    (node_modules and the like) are copied in too, and dependencies is the shared cache, read-only
    (P4-G finding 107). intact reports whether the check package and the verified candidate are
    unchanged afterwards."""
    mode = stat.S_IMODE(candidate.stat().st_mode)
    with tempfile.TemporaryDirectory(dir=log.parent, prefix="gate-") as temp:
        home = Path(temp)
        package, isolated = home / "checks", home / "candidate"
        copy_tree(package_source, package)
        copy_tree(candidate, isolated, ignore)
        require(inventory(package) == checks_manifest and inventory(isolated, ignore) == candidate_manifest,
                "Gate inputs changed during preparation")
        if prepared is not None:
            copy_build_dirs(prepared, isolated, ignore)
        script = package / script_name
        if isinstance(launcher, Sandbox):
            code = launcher.run(check_job(home, script_name, gate_env, artifacts, dependencies), input_text="",
                                log=log, timeout=timeout)
        else:
            command = ([launcher, "check", str(script), str(isolated)] if launcher
                       else [sys.executable, "-I", "-B", str(script), str(isolated)])
            env = gate_environment(temp, gate_env, dependencies=dependencies)
            if artifacts is not None:
                env["VESPER_ARTIFACTS"] = str(artifacts)
            code = run_process(command, cwd=home, input_text="", env=env, log=log, timeout=timeout)
        intact = (inventory(package) == checks_manifest and inventory(candidate, ignore) == candidate_manifest
                  and stat.S_IMODE(candidate.stat().st_mode) == mode)
        return code, intact


def merge_overlay(source, target):
    """Copy QA's overlay into the gate's work copy. Overlay files replace candidate files of the
    same name there; a file/directory clash is a candidate defect. Returns an error or None."""
    try:
        target.mkdir(parents=True, exist_ok=True)
        for name, (digest, _) in inventory(source).items():
            destination = target / name
            if digest is None:
                if destination.exists() and not destination.is_dir():
                    return f"Overlay directory {name} clashes with a candidate file"
                destination.mkdir(exist_ok=True)
            else:
                if destination.exists() and not destination.is_file():
                    return f"Overlay file {name} clashes with a candidate directory"
                destination.unlink(missing_ok=True)
                copy_file(source / name, destination)
    except OSError as exc:
        return f"Overlay could not be placed in the work copy: {exc}"
    return None


def execute_command_check(command, overlay, package_source, checks_manifest, candidate, candidate_manifest, log,
                          launcher, timeout=45, gate_env=(), prepared=None, ignore=(), dependencies=None,
                          artifacts=None):
    """Run an approved argv in a throwaway copy of the candidate, with QA's overlay copied in first.

    Tools may write caches and reports in that copy. The gate never gets checks/ or the verified
    candidate; intact reports whether both are unchanged afterwards. prepared is the copy build
    setup ran in: its ignored directories (node_modules and the like) are copied in too."""
    mode = stat.S_IMODE(candidate.stat().st_mode)

    def unchanged():
        return (inventory(package_source) == checks_manifest and inventory(candidate) == candidate_manifest
                and stat.S_IMODE(candidate.stat().st_mode) == mode)

    with tempfile.TemporaryDirectory(dir=log.parent, prefix="gate-") as temp:
        home = Path(temp)
        work = home / "work"
        copy_tree(candidate, work)
        require(inventory(work) == candidate_manifest, "Gate inputs changed during preparation")
        if prepared is not None:
            copy_build_dirs(prepared, work, ignore)
        if overlay:
            staging, prefix = home / "overlay", overlay["from"] + "/"
            copy_tree(package_source / overlay["from"], staging)
            require(inventory(staging) == {path.removeprefix(prefix): value for path, value
                                           in checks_manifest.items() if path.startswith(prefix)},
                    "Gate inputs changed during preparation")
            problem = merge_overlay(staging, work if overlay["to"] == "." else work / overlay["to"])
            shutil.rmtree(staging)
            if problem:
                log.write_text(problem + "\n", encoding="utf-8")
                return 1, unchanged()
        code = launch_command("check-command", command, work, temp, log, launcher, timeout, gate_env, dependencies,
                              artifacts=artifacts)
        return code, unchanged()


class Runner:
    def __init__(self, root):
        self.root = root
        self.control = root / ".builder"
        self.state_file = self.control / "state.json"
        self.run_clock = None

    def now(self):
        """The time a limit stop is dated at: ``run``'s clock while it runs (a test's fake one), else now."""
        return self.run_clock() if self.run_clock else datetime.now(UTC)

    @contextmanager
    def lock(self):
        require(self.root.is_dir() and (self.root / "plan").is_dir(), "Initialize a project first")
        self.control.mkdir(mode=0o700, exist_ok=True)
        sync_dir(self.root)
        with (self.control / "lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise BuilderError("Another runner is active for this project") from exc
            yield

    def review(self):
        from .planning import hosting_warnings
        contract, bundle = review_bundle(self.root)
        # P4-T7: the hosting pack's warnings, outside the digest-bound bundle; P4-T11: the CI's.
        warnings = hosting_warnings(bundle["planning"]["manifest"]) if "planning" in bundle else []
        warnings += self.ci_review(contract, bundle)
        return {"digest": fingerprint(bundle), "packet_digest": fingerprint({k: v for k, v in bundle.items() if k != "plan_critique"}), "contract": contract, "files": bundle,
                "warnings": warnings}

    def ci_review(self, contract, bundle):
        """The plan's CI (P4-T11). A build: a warning when the seed's ci.yml does not run the contract's
        command gates yet. Git mode: the repository's workflows read against the CI rule set, each gap an
        advisory in the backlog (listed once however often the plan is reviewed); its CI is never edited."""
        from .ci import CI_FILE, RULES, is_workflow, plan_warnings, rule_gaps
        seed = self.root / "seed"
        if bundle.get("intake", {}).get("mode") == "maintenance":
            return []  # Vesper's own checkout: its CI is P4-T10's, not the run's
        if bundle.get("intake", {}).get("repository"):
            files = {path: (seed / path).read_bytes().decode("utf-8", errors="replace")
                     for path, entry in bundle["seed"].items() if is_workflow(path) and entry[0] is not None}
            gaps = rule_gaps(files)
            if not gaps:
                return []
            from .decisions import record_ci_gaps
            # review runs unlocked, like plan_sheet's critique sync: a write lost to a racing command is
            # written again by the next review, since each gap's item is keyed by file and rule.
            ids = record_ci_gaps(self.root, gaps)
            return [(f"CI: the repository's workflows have {len(ids)} gaps against the CI rule set ({RULES}), "
                    f"listed as advisories {', '.join(ids)}. Vesper leaves its CI as it is unless the task is "
                    "about CI.")]
        if bundle["seed"].get(CI_FILE, [None])[0] is None:
            return []
        return plan_warnings(contract, (seed / CI_FILE).read_bytes().decode("utf-8", errors="replace"))

    def review_sheet(self):
        """The plain-language plan sheet (P2-T2). Printing it never moves the "what changed" baseline."""
        from .approvals import run_store
        from .sheets import plan_sheet
        from .usage import for_project, render
        contract, bundle = review_bundle(self.root)
        sheet = plan_sheet(self.root, contract, bundle, fingerprint(bundle), run_store(self.root)).full
        sheet += "".join(line + "\n" for line in self.ci_review(contract, bundle))
        estimate = for_project(contract, bundle)
        return sheet + "\n" + (render(estimate) if "error" not in estimate
                                else "Estimate: unavailable (" + estimate["error"] + ")") + "\n"

    def estimate(self):
        """Jobs, AI calls, tokens, wall time and % of plan limits for this plan (P2-T3)."""
        from .usage import for_project
        contract, bundle = review_bundle(self.root, estimating=True)
        return for_project(contract, bundle)

    def approve(self, digest):
        from .approvals import confirm, keep, run_store
        from .sheets import plan_sheet
        require(not self.state_file.exists(), "A contract is already approved for this run")
        contract, bundle = review_bundle(self.root)
        require(fingerprint(bundle) == digest, "Approval digest changed. Review the current draft again.")
        # P4-T6: the owner decides; no job starts on a decision the owner has not answered.
        from .planning import waiting_decisions
        waiting = waiting_decisions(bundle.get("planning", {}).get("manifest", {}))
        require(not waiting, "Approval waits for the owner's answer to: " + "; ".join(
            f"{name} (jobs {', '.join(jobs)})" for name, jobs in waiting.items()) + ". Put each decision to the "
            "owner (team/skills/owner-decisions/SKILL.md), record the answer in plan/adr/, set its record in "
            "plan/planning.json decisions, and have the changed plan critiqued again (review-plan)")
        critique = bundle.get("plan_critique")
        if bundle.get("planning", {}).get("depth") in ("full", "focused"):
            # P2-T7: a blocker no longer only refuses; the owner accepts it (decide --accept-risk) or
            # sends the plan back (decide --fix).
            from .decisions import undecided_plan_blockers
            require(critique, "Independent plan critique must approve this exact packet before implementation")
            waiting = undecided_plan_blockers(self.root, critique)
            require(not waiting, "Independent plan critique must approve this exact packet before implementation, "
                                 "or the owner must decide each blocker: " + "; ".join(waiting))
        # P3-T3: at focused and full depth every check must fail against its broken variant.
        from .qa import approval_proof
        check_proof = approval_proof(self, bundle)
        proof = None
        if "repair" in bundle:
            from .repair import reproduction_record
            proof = reproduction_record(self, digest, bundle)
        # P2-T9: keep the estimate the plan was approved on, so `usage check` can compare with it.
        from .usage import for_project
        estimate = for_project(contract, bundle)
        # Human-only (P2-T2): the owner confirms on the plan sheet before anything is locked.
        confirmation = confirm("approve-plan", str(self.root), digest,
                               plan_sheet(self.root, contract, bundle, digest, run_store(self.root)))
        approval_id = uuid4().hex
        approved = self.control / "approvals" / approval_id
        initial = self.control / "snapshots" / approval_id
        approved.mkdir(parents=True)
        initial.parent.mkdir(exist_ok=True)
        for name in ("plan", "checks"):
            copy_tree(self.root / name, approved / name)
        copy_tree(self.root / "seed", initial)
        require(inventory(approved / "plan") == bundle["plan"]
                and inventory(approved / "checks") == bundle["checks"]
                and inventory(initial) == bundle["seed"], "Files changed during approval")
        sync_tree(approved)
        sync_dir(approved.parent.parent)
        sync_tree(initial)
        state = {"format": 1, "digest": digest, "approved_at": stamp(), "approval_id": approval_id,
                 "bundle": bundle, "snapshot_id": approval_id, "snapshot_digest": fingerprint(bundle["seed"]),
                 "completed": [], "active": None, "attempts": [], "estimate": estimate}
        if proof:
            state["repair_reproduction"] = proof
        if check_proof:
            state["check_proof"] = check_proof
        state["confirmation"] = {key: confirmation[key] for key in ("digest", "confirmer", "at")}
        if critique:
            from .decisions import accepted_by_approval
            state["accepted_risks"] = accepted_by_approval(self.root, critique, digest)
        self.save(state)
        keep(run_store(self.root), confirmation)
        return self.status()

    def save(self, state):
        atomic_json(self.state_file, state)

    def state(self):
        require(self.state_file.is_file(), "Approve the reviewed contract before starting work")
        data = read_json(self.state_file)
        require(data.get("format") == 1, "Unsupported state format")
        return data

    def approval(self, state):
        return self.control / "approvals" / state["approval_id"]

    def frozen_contract(self, state):
        approval = self.approval(state)
        bundle = state["bundle"]
        require(fingerprint(bundle) == state["digest"]
                and inventory(approval / "plan") == bundle["plan"]
                and inventory(approval / "checks") == bundle["checks"],
                "Frozen approval files have changed")
        from .amendments import apply
        # Checks added after approval (P2-T6), each verified against its confirmed digest.
        return apply(self, state, reviewed_contract(approval / "plan", bundle["plan"], bundle["checks"]))

    def prove_checks(self, against=None, launcher=None):
        """Prove each check fails against its broken variant (P3-T3); `approve` reads the record."""
        from .qa import prove
        return prove(self, against=against, launcher=launcher)

    def decide(self, finding_id, *, fix=False, accept=False, dismiss=False, reason=None):
        """The owner's decision on a finding (P2-T7); accepting a risk or dismissing a finding
        (P3-T4) is a protected action."""
        from .decisions import decide
        return decide(self, finding_id, fix=fix, accept=accept, dismiss=dismiss, reason=reason)

    def add_check(self, check_id, *, script=None, command=None, jobs=None, reason=None):
        """Add a check after approval (P2-T6): a protected action the owner confirms."""
        from .amendments import add
        amendment = add(self, check_id, script=script, command=command, jobs=jobs, reason=reason)
        return {**self.status(), "amendment": amendment}

    def snapshot(self, state):
        return self.control / "snapshots" / state["snapshot_id"]

    def check_snapshot(self, state):
        contents = inventory(self.snapshot(state))
        require(fingerprint(contents) == state["snapshot_digest"], "Accepted snapshot has changed")
        return contents

    def delivery(self, state):
        """What Vesper delivers (export, the Git patch): the accepted snapshot plus the approved plan's
        decision records under docs/adr/ (P4-T7). Without records it is the snapshot itself."""
        from .planning import (
            ADR_DELIVERED,
            decision_records,
            delivered_records,
            record_numbers,
        )
        contents = self.check_snapshot(state)
        records = delivered_records(self.approval(state) / "plan", state["bundle"]["plan"])
        if not records:
            return self.snapshot(state)
        # Checked here too, so a run without a planning manifest never delivers an unchecked record.
        numbers = decision_records(self.approval(state), state["bundle"]["plan"], state["bundle"]["seed"])
        clash = sorted(name for name in records if name in contents)
        require(not clash, "A decision record must be a new file, but the accepted snapshot already has "
                + ", ".join(clash))
        blocked = sorted(folder for folder in ("docs", ADR_DELIVERED)
                         if folder in contents and contents[folder][0] is not None)
        require(not blocked, f"The accepted snapshot has a file at {', '.join(blocked)}, where the decision "
                f"records go ({ADR_DELIVERED}/)")
        prefix = ADR_DELIVERED + "/"
        made = record_numbers([name[len(prefix):] for name, entry in contents.items()
                               if name.startswith(prefix) and "/" not in name[len(prefix):] and entry[0] is not None])
        shared = sorted(set(made) & set(numbers))
        require(not shared, "The accepted snapshot already has " + ", ".join(
            f"{prefix}{made[number]}" for number in shared) + ", with the number of a plan record ("
            + ", ".join(f"ADR-{number}" for number in shared) + "); renumber the plan's record")
        target = self.control / "delivery" / state["snapshot_id"]
        remove_tree(target)
        target.parent.mkdir(mode=0o700, exist_ok=True)
        try:
            copy_tree(self.snapshot(state), target)
            # A folder on a record's path keeps the mode it was approved with (docs/ may be read-only):
            # open it to write the record, then put the mode back (review note on #98).
            modes = {}
            try:
                for name, source in records.items():
                    destination = target / name
                    for folder in (target, *(target / parent for parent in reversed(Path(name).parents[:-1]))):
                        if folder.is_dir() and folder not in modes:
                            modes[folder] = stat.S_IMODE(folder.stat().st_mode)
                            folder.chmod(modes[folder] | stat.S_IRWXU)
                        folder.mkdir(exist_ok=True)
                    copy_file(source, destination)
                    destination.chmod(0o644)
                    relative = source.relative_to(self.approval(state) / "plan").as_posix()
                    require(sha256(destination.read_bytes()).hexdigest() == state["bundle"]["plan"][relative][0],
                            f"Approved decision record changed: plan/{relative}")
            finally:
                for folder, mode in reversed(list(modes.items())):
                    folder.chmod(mode)
            require(fingerprint(inventory(self.snapshot(state))) == state["snapshot_digest"],
                    "Accepted snapshot changed while the delivery was prepared")
        except BaseException:
            discard_tree(target)
            raise
        return target

    def ready(self, state, contract):
        done = set(state["completed"])
        return next((job for job in contract["jobs"]
                     if job["id"] not in done and set(job["depends_on"]) <= done), None)

    def attempts_for(self, state, job):
        return [item for item in state["attempts"] if item["job"] == job["id"]
                and item["outcome"] != "interrupted"]

    def budget_for(self, state, job):
        return job.get("max_attempts", 2) + sum(
            grant["job"] == job["id"] for grant in state.get("retry_grants", []))

    def retry(self, reason):
        state = self.state()
        job = self.ready(state, self.frozen_contract(state))
        require(reason.strip(), "Give a reason for granting another attempt")
        require(not state["active"] and job
                and len(self.attempts_for(state, job)) >= self.budget_for(state, job),
                "The next job must be blocked by its attempt budget")
        state.setdefault("retry_grants", []).append({"job": job["id"], "reason": reason.strip(), "at": stamp()})
        self.save(state)
        return self.status()

    def status(self):
        from .decisions import load, open_decisions
        backlog = load(self.root)["items"]
        if not self.state_file.exists():
            return {"status": "planning", "project": str(self.root), "backlog": backlog,
                    "awaiting_decision": [item["id"] for item in backlog if item["status"] == "awaiting_decision"]}
        state = self.state()
        contract = self.frozen_contract(state)
        self.check_snapshot(state)
        job = self.ready(state, contract)
        # P2-T7: what waits for the owner comes from the state's own record of each attempt.
        waiting = [name for attempt in ([state["active"]] if state["active"] else []) + state["attempts"]
                   for name in open_decisions(attempt)]
        decisions = {"backlog": backlog, "awaiting_decision": waiting}
        previous = self.attempts_for(state, job) if job else []
        if state["active"]:
            phase = ("awaiting_decision" if open_decisions(state["active"])
                     else "paused_for_limits" if state["active"].get("paused")  # P5-T9
                     else "awaiting_review" if "review" in state["active"] else "active")
        elif job is None:
            # A run never completes with a finding that still waits for the owner.
            phase = "awaiting_decision" if waiting else "complete"
        elif previous and open_decisions(previous[-1]):
            phase = "awaiting_decision"
        elif len(previous) >= self.budget_for(state, job):
            phase = "blocked"
        else:
            phase = "ready"
        from .amendments import listed
        result = {"status": phase, "title": contract["title"], "delivery": contract["delivery"],
                  "digest": state["digest"], "snapshot": str(self.snapshot(state)),
                  "completed": state["completed"], "next_job": job and job["id"],
                  "active": state["active"], "attempts": state["attempts"],
                  "retry_grants": state.get("retry_grants", []), "amendments": listed(self, state), **decisions}
        # P3-T4: a job whose diff passed the 400-line guideline, with the note for the planner.
        notes = [{"job": item["job"], "attempt": item["id"], "note": item["review"]["size_note"]}
                 for item in state["attempts"] + ([state["active"]] if state["active"] else [])
                 if item.get("review", {}).get("size_note")]
        if notes:
            result["size_notes"] = notes
        if phase == "paused_for_limits":
            result["pause"] = state["active"]["paused"]["pause"]
        if phase == "complete":
            # P2-T9: once the run's marked readings exist, show how its usage compared with the estimate.
            from .usage import check_run, entries, has_marked_readings
            rows = entries()
            if has_marked_readings(self.root, state, rows):
                result["usage_check"] = check_run(self.root, state, rows)
        return result

    def attempt_dir(self, attempt):
        return self.control / "attempts" / attempt["id"]

    def begin(self, state, contract, provider, adapter=None, shell=False, sandboxed=False, model=None,
              handoff=False):
        from .decisions import open_decisions
        job = self.ready(state, contract)
        previous = self.attempts_for(state, job) if job else []
        for attempt in filter(None, (state["active"], previous[-1] if previous else None)):
            waiting = open_decisions(attempt)
            require(not waiting, f"Job {attempt['job']} awaits the owner's decision on {', '.join(waiting)}: run "
                                 'decide FINDING_ID --fix, or --accept-risk --reason "..."')
        require(not state["active"], "An attempt is active. Submit or abandon it first.")
        require(job, "No jobs remain")
        require(len(previous) < self.budget_for(state, job), f"Retry budget exhausted for {job['id']}")
        base = self.check_snapshot(state)
        require(GATES_DIR not in base, f"{GATES_DIR} is reserved for the workers' copy of the gates; "
                                       "rename it in the seed")
        # P4-T12: a launched attempt records the adapter and the model that ran.
        attempt = {"id": uuid4().hex, "job": job["id"], "provider": provider,
                   **({"adapter": adapter, "model": model} if adapter else {}),
                   "started_at": stamp(), "base": state["snapshot_id"], "checks": []}
        directory = self.attempt_dir(attempt)
        directory.mkdir(parents=True)
        if handoff:
            # P4-T9: the worker's hand-off server writes handoff.json here (mounted at /handoff).
            (directory / HANDOFF_FOLDER).mkdir()
        workspace = directory / "workspace"
        carried = self.carried_candidate(state, job, previous, base)
        if carried:
            number, source, proposed = carried
            attempt["started_from"] = previous[number - 1]["id"]
            copy_tree(source, workspace)
            require(inventory(workspace) == proposed, "Earlier candidate changed while copying")
        else:
            copy_tree(self.snapshot(state), workspace)
            require(inventory(workspace) == base, "Accepted snapshot changed while copying")
        # Workers read and run the gates (owner decision 2026-11-19). The copy is ignored by
        # verify, so it is never checked for scope or promoted; Vesper runs the approved gates.
        gates_copy = workspace / GATES_DIR
        package, manifest = checks_package(self, state)
        copy_tree(package, gates_copy)
        copied = inventory(gates_copy)
        require({path: record[0] for path, record in copied.items()}
                == {path: record[0] for path, record in manifest.items()},
                "Approved checks changed while copying")
        for path, (digest, mode) in copied.items():
            if digest is not None:
                (gates_copy / path).chmod(mode & ~0o222)  # read-only files; folders stay removable
        final = len(state["completed"]) + 1 == len(contract["jobs"])
        gates = [check for check in contract["checks"] if final or check["id"] in job["checks"]]
        origin = None
        if previous:
            origin = (f"Your workspace starts from attempt {carried[0]}'s files, not the accepted version: "
                      "keep what works and fix what failed." if carried else
                      "Your workspace starts from the accepted version: no earlier attempt left a checked "
                      "candidate that is still intact.")
        specialist = state["bundle"].get("team", {}).get("jobs", {}).get(job["id"])
        folder = self.knowledge_copy(state, directory / "knowledge")
        knowledge_path = (KNOWLEDGE_MOUNT if sandboxed else str(folder)) if folder else None
        prompt = worker_prompt(contract, job, self.approval(state) / "plan", state["bundle"]["plan"],
                               attempt_history(previous), state["bundle"].get("intake"), specialist,
                               state["bundle"].get("planning"), shell=shell, gates=gates, origin=origin,
                               knowledge_path=knowledge_path, typed_handoff=handoff)
        if "repair" in state["bundle"]:
            proof = state["repair_reproduction"]
            incident = state["bundle"]["repair"].get("source_incident")
            prompt += ("\n\nRepair evidence (data): "
                       + json.dumps({"baseline_reproducer_exit_code": proof["baseline_exit_code"],
                                     "source_incident": incident}))
        (directory / "job.md").write_text(prompt, encoding="utf-8")
        state["active"] = attempt
        self.save(state)
        return job, attempt, workspace, prompt

    @staticmethod
    def knowledge_copy(state, directory):
        """Write the run's frozen knowledge packs (team/knowledge/ as approved, P3-T2) read-only into
        ``directory`` for an agent to read; the sandbox mounts it at /knowledge. None when the run
        froze no packs (older runs, or no packs at all)."""
        packs = state["bundle"].get("team", {}).get("knowledge")
        return write_tree(packs, directory) if packs else None

    def carried_candidate(self, state, job, previous, base):
        """The newest earlier candidate of this job that passed the scope check, as
        (attempt number, path, inventory), or None when there is none or it changed since."""
        for number in range(len(previous), 0, -1):
            item = previous[number - 1]
            record = item.get("candidate")
            if not record or item.get("base") != state["snapshot_id"]:
                continue
            source = self.root / record["path"]
            try:
                proposed = inventory(source)
            except (BuilderError, OSError):
                return None
            unchanged = (fingerprint(proposed) == record["digest"]
                         and not scope_changes(base, proposed, job["paths"])[1])
            return (number, source, proposed) if unchanged else None
        return None

    def prepare(self):
        state = self.state()
        _, attempt, workspace, _ = self.begin(state, self.frozen_contract(state), "manual")
        return {**attempt, "workspace": str(workspace), "brief": str(workspace.parent / "job.md")}

    def finish(self, state, outcome, reason=None, failure_kind=None):
        attempt = state["active"]
        attempt = {**attempt, "outcome": outcome, "finished_at": stamp()}
        if reason:
            attempt["reason"] = reason
        if failure_kind:
            attempt["failure_kind"] = failure_kind
        state["attempts"].append(attempt)
        state["active"] = None
        self.save(state)
        return attempt

    def manual_attempt(self, state, attempt_id):
        attempt = state["active"]
        require(attempt and attempt["provider"] == "manual" and "adapter" not in attempt
                and attempt["id"] == attempt_id,
                "No matching manual attempt is active")
        return attempt

    def abandon(self, attempt_id):
        from .decisions import exploratory_waiting, open_decisions
        state = self.state()
        attempt = state["active"]
        require(attempt and attempt["id"] == attempt_id, "No matching attempt is active")
        require(not open_decisions(attempt), "This candidate awaits the owner's decision; only the owner sends it "
                                             "back, with decide FINDING_ID --fix")
        # P3-T5: QA's findings that the owner decides join the candidate's decisions at its review;
        # abandoning it first would leave them undecided.
        waiting = exploratory_waiting(attempt) if "verdict" not in attempt.get("review", {}) else []
        require(not waiting, f"The exploratory session's {', '.join(waiting)} wait for the owner: run "
                             "review-candidate, then decide them; only the owner sends this candidate back")
        return self.finish(state, "interrupted", "Attempt abandoned by the operator")

    def submit(self, attempt_id, launcher=None):
        state = self.state()
        attempt = self.manual_attempt(state, attempt_id)
        contract = self.frozen_contract(state)
        job = next(item for item in contract["jobs"] if item["id"] == attempt["job"])
        require("review" not in attempt, "Candidate already awaits independent review")
        return self.verify(state, contract, job, self.attempt_dir(attempt) / "workspace", launcher)

    def verify(self, state, contract, job, workspace, launcher):
        if "repair" in state["bundle"]:
            require(launcher, "Vesper repair gates require a confined launcher")
        attempt = state["active"]
        attempt["checks"] = []
        attempt.pop("setup", None)
        self.save(state)
        ignore = (*contract.get("build", {}).get("ignore", ()), GATES_DIR)
        try:
            base = self.check_snapshot(state)
            # Worker workspaces may hold build output in ignored directories; it is never promoted.
            drop_python_caches(workspace, ignore)
            proposed = inventory(workspace, ignore)
            if "repair" in state["bundle"]:
                from .repair import validate_git_candidate
                validate_git_candidate(base, proposed)
            mode = stat.S_IMODE(self.snapshot(state).stat().st_mode)
            require(stat.S_IMODE(workspace.stat().st_mode) == mode, "Workspace root mode has changed")
            changed, denied = scope_changes(base, proposed, job["paths"])
            require(not denied, "Changes outside job scope: " + ", ".join(denied))
            self.calibrate_fix(state, job, proposed)
            directory = self.attempt_dir(attempt) / ("verify-" + uuid4().hex)
            directory.mkdir()
            candidate = directory / "candidate"
            copy_tree(workspace, candidate, ignore)
            require(inventory(candidate) == proposed, "Attempt changed while copying")
            # A retry of this job starts from this candidate (finding 48).
            attempt["candidate"] = {"path": str(candidate.relative_to(self.root)), "digest": fingerprint(proposed)}
            self.check_dependencies(state, candidate, proposed, base)  # P4-T14: before build setup and the gates
            self.run_gates(state, contract, job, candidate, proposed, directory, launcher, changed)
            self.frozen_contract(state)
            attempt["changed"] = changed
            if "team" in state["bundle"]:
                return self.stage_review(state, job, candidate, directory, proposed)
            return self.accept_candidate(state, job["id"], candidate, proposed)
        except BuilderError as exc:
            from .dependencies import DependenciesRefused
            if isinstance(exc, DependenciesRefused):
                kind = "dependencies"
            elif any((item["exit_code"] and item.get("blocking", True)) or item.get("evidence_error")
                   for item in attempt["checks"] + attempt.get("setup", [])):
                kind = "check"
            elif str(exc).startswith("Changes outside job scope:"):
                kind = "scope"
            else:
                kind = "integrity"
            return self.finish(state, "rejected", str(exc), kind)
        except OSError as exc:
            return self.finish(state, "rejected", str(exc), "environment")

    def check_dependencies(self, state, candidate, proposed, base):
        """P4-T14 (builder/dependencies.py): every direct dependency, override, alias and registry the
        candidate's package-manager files name must be one an accepted owner decision approves. In
        Git mode only what the candidate adds over the accepted snapshot counts. A run whose plan has
        no version-2 manifest has no decisions and is not checked."""
        from .dependencies import DependenciesRefused, approved, check, refusal
        allowed = approved((state["bundle"].get("planning") or {}).get("manifest"))
        if allowed is None:
            return
        git_mode = bool(state["bundle"].get("intake", {}).get("repository"))
        problems = check(candidate, proposed, *allowed, baseline=(self.snapshot(state), base),
                         git_mode=git_mode)
        if problems:
            raise DependenciesRefused(refusal(problems))

    def promote(self, state, job_id, candidate, manifest):
        # Leave the staged candidate intact until the new snapshot and state are durable.
        next_id = uuid4().hex
        target = self.control / "snapshots" / next_id
        copy_tree(candidate, target)
        require(inventory(target) == manifest, "Candidate changed during promotion")
        sync_tree(target)
        state["snapshot_id"] = next_id
        state["snapshot_digest"] = fingerprint(manifest)
        state["completed"].append(job_id)
        return next_id

    def accept_candidate(self, state, job_id, candidate, manifest):
        state["active"]["snapshot_id"] = self.promote(state, job_id, candidate, manifest)
        return self.finish(state, "accepted")

    def reviewed_candidate(self, state, attempt):
        """The tested candidate a review judged, checked unchanged against an unchanged baseline."""
        packet = attempt["review"]
        self.frozen_contract(state)
        require(state["snapshot_id"] == attempt["base"] and state["snapshot_digest"] == packet["base_digest"],
                "Accepted baseline changed before the decision")
        self.check_snapshot(state)
        candidate = self.attempt_dir(attempt) / packet["directory"] / "candidate"
        manifest = inventory(candidate)
        require(fingerprint(manifest) == packet["candidate_digest"]
                and stat.S_IMODE(candidate.stat().st_mode) == packet["root_mode"],
                "Tested candidate changed after verification")
        return candidate, manifest

    def accept_decided(self, state, accepted):
        """Every finding the active candidate waited on is accepted by the owner (P2-T7)."""
        attempt = state["active"]
        candidate, manifest = self.reviewed_candidate(state, attempt)
        attempt["accepted_risks"] = accepted
        return self.accept_candidate(state, attempt["job"], candidate, manifest)

    def accept_rejected(self, state, job, attempt, accepted):
        """The owner accepted the open blockers of a job out of attempts: its last reviewed
        candidate is accepted with them recorded (P2-T7)."""
        candidate, manifest = self.reviewed_candidate(state, attempt)
        attempt["snapshot_id"] = self.promote(state, job["id"], candidate, manifest)
        attempt["outcome"] = "accepted"
        attempt["accepted_risks"] = accepted
        attempt["accepted_at"] = stamp()
        self.save(state)
        return attempt

    def stage_review(self, state, job, candidate, directory, proposed):
        attempt = state["active"]
        packet = {"attempt_id": attempt["id"], "job": job["id"], "paths": attempt["changed"],
                  "base_digest": state["snapshot_digest"], "candidate_digest": fingerprint(proposed),
                  "root_mode": stat.S_IMODE(candidate.stat().st_mode),
                  "checks": [dict(check, evidence=read_tail(self.root / check["log"], limit=1800))
                             for check in attempt["checks"]]}
        role_key = "security_reviewer" if needs_security(job, attempt["changed"]) else "reviewer"
        profile = state["bundle"]["team"][role_key]
        packet["reviewer_revision"] = profile["revision"]
        earlier = [{"attempt": number, "path": finding["path"],
                    "evidence": finding["evidence"][:EARLIER_EVIDENCE_LIMIT],
                    "recommendation": finding["recommendation"][:EARLIER_EVIDENCE_LIMIT]}
                   for number, item in enumerate(self.attempts_for(state, job), 1)
                   for finding in (item.get("review") or {}).get("findings", [])
                   if finding.get("severity") == "blocking"]
        if earlier:
            # A retry's reviewer checks these first, so the bar does not move between versions.
            packet["earlier_blockers"] = earlier[-EARLIER_BLOCKERS_LIMIT:]
        if state["bundle"].get("design_review") and job["role"] == "frontend":
            packet["design_review"] = True
        baseline = state["bundle"]["team"].get("knowledge", {}).get("backend", {}).get(SECURITY_BASELINE)
        if job["role"] == "backend" and baseline:
            # P4-T5: the reviewer works through the approved backend security baseline, item by item.
            packet["security_checklist"] = {"depth": state["bundle"].get("planning", {}).get("depth"),
                                            "items": security_checklist(baseline)}
        if "adapter" in attempt:
            # A launched worker's labelled claims, never a note-shaped section (P3-T1, P3-T1b;
            # 00-context, "One AI is enough": the reviewer has no access to the worker's reasoning).
            packet["claims"] = attempt.get("claims", [])
        workspace = directory / "review"
        workspace.mkdir()
        copy_tree(self.snapshot(state), workspace / "base")
        copy_tree(candidate, workspace / "candidate")
        copy_tree(self.approval(state) / "plan", workspace / "plan")
        require(fingerprint(inventory(workspace / "base")) == packet["base_digest"]
                and fingerprint(inventory(workspace / "candidate")) == packet["candidate_digest"]
                and inventory(workspace / "plan") == state["bundle"]["plan"],
                "Review copy changed during preparation")
        # Gate evidence (P2-T1): the approved scripts, each gate's log and what it saved. All of it
        # is inside the review view digest, so a changed copy is refused.
        package, manifest = checks_package(self, state)
        copy_tree(package, workspace / "checks")
        require(inventory(workspace / "checks") == manifest, "Review copy changed during preparation")
        (workspace / "logs").mkdir()
        for check in attempt["checks"]:
            copy_log_tail(self.root / check["log"], workspace / "logs" / (check["id"] + ".log"))
        (workspace / "artifacts").mkdir()
        if (directory / "artifacts").is_dir():
            omitted = copy_artifacts(directory / "artifacts", workspace / "artifacts")
            if omitted:
                packet["artifacts_omitted"] = omitted[:50]
            # The gates' raw folder may hold links or pipes; only the checked copy stays. A folder a
            # gate left unremovable must not reject the candidate (sync_tree skips non-files anyway).
            shutil.rmtree(directory / "artifacts", ignore_errors=True)
        if packet.get("design_review"):
            # P4-T3: the fidelity gate's mock-beside-candidate screenshots, and (P4-T4) the stories
            # gate's screenshot of every component story, for the designer's review.
            screens = sorted(path.relative_to(workspace).as_posix()
                             for pattern in ("*/*-side-by-side.png", "*/*-story.png")
                             for path in (workspace / "artifacts").glob(pattern))
            packet["design_screens"] = screens[:DESIGN_SCREENS_LIMIT]
            if len(screens) > DESIGN_SCREENS_LIMIT:
                # The designer names what it could not see, as for artifacts_omitted.
                packet["design_screens_omitted"] = screens[DESIGN_SCREENS_LIMIT:][:50]
            if attempt.get("deviations"):
                # P4-T4: what the worker departed from on purpose, for the designer to decide.
                packet["deviations"] = [{"id": name, "deviation": text} for name, text
                                        in zip(attempt["deviation_ids"], attempt["deviations"])]
        # The code the change touches, which the reviewer sweeps too (P2-T8, finding 53).
        packet["touched"] = touched_code(workspace / "base", workspace / "candidate", attempt["changed"])
        write_diff(workspace / "diff.patch", workspace / "base", workspace / "candidate", attempt["changed"],
                   packet["touched"])
        # P5-T28: the changed source files the correctness review goes through one by one.
        packet["sources"] = source_files(attempt["changed"], workspace / "candidate")
        # P3-T4: past 400 changed lines the packet carries a note suggesting smaller jobs; never a refusal.
        packet["changed_lines"] = changed_line_count(workspace / "base", workspace / "candidate", attempt["changed"])
        note = size_note(packet["changed_lines"])
        if note:
            packet["size_note"] = note
        (workspace / "review.json").write_text(json.dumps(packet, indent=2), encoding="utf-8")
        (workspace / "review.schema.json").write_text(json.dumps(report_schema(packet), indent=2), encoding="utf-8")
        (workspace / "review.md").write_text(review_prompt(profile, packet), encoding="utf-8")
        # Native adapters request read-only access. A user-supplied launcher must
        # enforce its own sandbox; the review copy can never be promoted.
        attempt["review"] = {**packet, "workspace": str(workspace), "directory": directory.name}
        attempt["review_view_digest"] = fingerprint(inventory(workspace))
        sync_tree(directory)
        sync_dir(self.attempt_dir(attempt).parent)
        self.save(state)
        return {**attempt, "outcome": "awaiting_review"}

    def review_candidate(self, report=None, *, brain=None, launcher=None, trust_host=False,
                         external_attested=False, review_timeout=180, review_max_turns=20, designer=None,
                         retry_timed_out=False):
        """Accept or reject the staged candidate on an attested report or a launched reviewer brain.
        ``designer`` (a Brain, or a callable giving one, asked only when the design review runs) is
        the brain for the designer's review of a frontend candidate; the reviewer brain by default.
        With ``retry_timed_out`` (``run``, P4-T13) a review that timed out with no reply is launched
        once more with the same limits."""
        review_limits(review_timeout, review_max_turns)
        from .decisions import open_decisions
        state = self.state()
        attempt = state["active"]
        require(not (attempt and open_decisions(attempt)),
                "This candidate was reviewed and awaits the owner's decision on "
                + ", ".join(open_decisions(attempt) if attempt else []) + ": run decide")
        require(attempt and "review" in attempt, "No tested candidate awaits review")
        packet = attempt["review"]
        self.frozen_contract(state)
        require(state["snapshot_id"] == attempt["base"] and state["snapshot_digest"] == packet["base_digest"],
                "Accepted baseline changed before review")
        self.check_snapshot(state)
        directory = self.attempt_dir(attempt) / packet["directory"]
        candidate = directory / "candidate"
        workspace = directory / "review"
        require(fingerprint(inventory(workspace)) == attempt["review_view_digest"],
                "Staged review evidence changed")
        if "repair" in state["bundle"]:
            require(launcher and report is None, "A Vesper repair requires a confined, separately launched reviewer")
        if report is not None:
            require("repair" not in state["bundle"], "A Vesper repair requires a separately launched reviewer")
            require(external_attested, "Attest that the report came from an independent reviewer")
        launched = {"provider": "operator"}
        code_review = report  # the report whose correctness evidence shows what was covered (P5-T28)
        reported = None
        downgraded = 0
        if report is None:
            require(brain, "Provide an independent JSON report or choose a reviewer brain")
            design = None
            if packet.get("design_review") and "designer" in state["bundle"]["team"]:
                # P4-T3: gates, then the designer, then the code reviewer. The designer runs with its
                # own frozen role on the designer brain (roles.designer, else the reviewer brain); a
                # design blocker returns the job here.
                look = (designer() if callable(designer) else designer) or brain
                raw, used = self.launch_review(state, attempt, packet, directory, workspace, look, launcher,
                                               trust_host, review_timeout, review_max_turns, DESIGN_LENS,
                                               retry=retry_timed_out)
                validate_report(raw, packet)
                design, count = downgrade(raw)
                downgraded += count
                design["findings"] = [{**item, "lenses": [DESIGN_LENS]} for item in design["findings"]]
                design_spent = {"provider": look.name, "adapter": look.adapter.name, "model": look.model,
                                "reported_verdict": raw["verdict"], "verdict": design["verdict"],
                                "findings": len(raw["findings"]), **({"usage": used} if used else {})}
                if packet.get("deviations"):
                    # P4-T4: the designer's accept or block, written back to each deviation's item.
                    from .decisions import designer_decides
                    designer_decides(self.root, packet["deviations"], design["findings"], attempt["id"])
            lenses = (LENSES if state["bundle"].get("planning", {}).get("depth") == "full" else (None,)) \
                if not (design and design["verdict"] == "request_changes") else ()
            reports, spent = {}, []
            for lens in lenses:
                raw, used = self.launch_review(state, attempt, packet, directory, workspace, brain, launcher,
                                               trust_host, review_timeout, review_max_turns, lens,
                                               retry=retry_timed_out)
                validate_report(raw, packet)
                reports[lens], count = downgrade(raw)
                downgraded += count
                spent.append({"lens": lens, "reported_verdict": raw["verdict"], "verdict": reports[lens]["verdict"],
                              "findings": len(raw["findings"]), **({"usage": used} if used else {})})
            launched = {"provider": brain.name, "adapter": brain.adapter.name, "model": brain.model}
            code_review = reports.get("correctness", reports.get(None))
            if not lenses:
                # The design review blocked: the code reviewer does not run on this candidate.
                report, reported = design, design_spent["reported_verdict"]
            elif lenses == LENSES:
                report = merge_lenses(reports, packet)
                reported = "request_changes" if any(item["reported_verdict"] == "request_changes"
                                                    for item in spent) else "approve"
                launched["lenses"] = spent
            else:
                report, reported = reports[None], spent[0]["reported_verdict"]
                if "usage" in spent[0]:
                    launched["usage"] = spent[0]["usage"]
            if design is not None:
                launched["design"] = design_spent
                if lenses:
                    report = with_design(report, design)
                    if design_spent["reported_verdict"] == "request_changes":
                        reported = "request_changes"
        require(len(json.dumps(report)) <= 256_000, "Reviewer output exceeded the report limit")
        if reported is None:
            # An attested report: checked as given, then its blockers without repro downgraded (P3-T4).
            validate_report(report, packet)
            reported = report["verdict"]
            report, downgraded = downgrade(report)
        blockers = validate_report(report, packet)
        attested = None
        if launched["provider"] == "operator":
            # Human-only (P2-T2): a person vouches that the supplied report is independent. The
            # candidate and contract checks below run after the confirmation.
            from .approvals import confirm, run_store
            from .sheets import attest_sheet
            sheet, report_digest = attest_sheet(
                run_store(self.root), f"{self.root}#{attempt['job']}",
                f"job {attempt['job']}, candidate {packet['candidate_digest'][:12]}", report)
            attested = confirm("attest-independence", f"{self.root}#{attempt['job']}", report_digest, sheet)
            require(fingerprint(inventory(workspace)) == attempt["review_view_digest"],
                    "Staged review evidence changed")
        contract = self.frozen_contract(state)
        manifest = inventory(candidate)
        require(fingerprint(manifest) == packet["candidate_digest"]
                and stat.S_IMODE(candidate.stat().st_mode) == packet["root_mode"],
                "Tested candidate changed after verification")
        attempt["review"] = {**packet, **{key: report[key] for key in ("verdict", "summary", "evidence", "findings")},
                             "reported_verdict": reported, "downgraded": downgraded, **launched}
        # P5-T28: shown to the owner; it never refuses the report or changes the verdict.
        missed = coverage_warning(packet.get("sources", ()), code_review) if code_review else None
        if missed:
            attempt.setdefault("warnings", []).append(missed)
            print(f"{attempt['job']} | warning: {missed}", file=sys.stderr, flush=True)
        from .decisions import exploratory_waiting, record_review
        # P3-T5: the exploratory session's blockers and security or data findings wait for the owner too.
        explored = exploratory_waiting(attempt)
        if blockers:
            result = self.finish(state, "rejected", "Review blockers: " + "; ".join(
                f"{item['path']}: {item['recommendation']}" for item in blockers), "review")
            job = next(item for item in contract["jobs"] if item["id"] == attempt["job"])
            # P2-T7: out of attempts, the open blockers wait for the owner instead of blocking; a
            # security or data advisory waits for the owner even on a rejected candidate.
            ids, waiting = record_review(self.root, result, report["findings"], rejected=True,
                                         exhausted=len(self.attempts_for(state, job)) >= self.budget_for(state, job))
            result["finding_ids"] = ids
            self.calibrate_review(result, report["findings"], ids)
            waiting += explored
            if waiting:
                result["awaiting_decision"] = waiting
            self.save(state)
        else:
            # P2-T7: a security or data advisory waits for the owner's decision.
            ids, waiting = record_review(self.root, attempt, report["findings"], rejected=False, exhausted=False)
            attempt["finding_ids"] = ids
            self.calibrate_review(attempt, report["findings"], ids)
            waiting += explored
            if waiting:
                attempt["awaiting_decision"] = waiting
                self.save(state)
                result = {**attempt, "outcome": "awaiting_decision"}
            else:
                result = self.accept_candidate(state, attempt["job"], candidate, manifest)
        if attested:
            from .approvals import keep, run_store
            keep(run_store(self.root), attested)
        return result

    def launch_review(self, state, attempt, packet, directory, workspace, brain, launcher, trust_host,
                      review_timeout, review_max_turns, lens=None, retry=False):
        """One launched review of the staged candidate, as one lens (P3-T4) or the whole review.
        Returns (report, usage or None). With ``retry`` (``run``, P4-T13) a review that timed out
        with no reply (a sleeping Mac, finding 71) is launched once more in a fresh copy with the
        same limits; a second timeout leaves the candidate pending. A review that returned, or
        wrote a reply, is never relaunched, and neither call is one of the job's attempts."""
        arguments = (state, attempt, packet, directory, workspace, brain, launcher, trust_host,
                     review_timeout, review_max_turns, lens)
        try:
            return self.review_session(*arguments)
        except ReviewTimedOut:
            if not retry:
                raise
        label = review_label(lens)
        note = f"{label} timed out after {review_timeout} s with no reply; it was launched once more"
        print(f"{attempt['job']} | warning: {note}", file=sys.stderr, flush=True)
        warnings = attempt.setdefault("warnings", [])
        if note not in warnings:  # a later run's timeouts on the same candidate add nothing new
            warnings.append(note)
        self.save(state)
        try:
            return self.review_session(*arguments)
        except ReviewTimedOut:
            pass
        reason = (f"{label} timed out twice with no reply (after {review_timeout} s, then again after "
                  f"{review_timeout} s). Tested candidate remains pending.")
        if reason not in warnings:
            warnings.append(reason)
        self.save(state)
        raise BuilderError(reason)

    def review_session(self, state, attempt, packet, directory, workspace, brain, launcher, trust_host,
                       review_timeout, review_max_turns, lens):
        """One review call in a fresh read-only copy of the review workspace."""
        with tempfile.TemporaryDirectory(prefix="review-session-", dir=directory) as temp:
            session = Path(temp)
            view = session / "workspace"
            copy_tree(workspace, view)
            require(fingerprint(inventory(view / "base")) == packet["base_digest"]
                    and fingerprint(inventory(view / "candidate")) == packet["candidate_digest"]
                    and inventory(view / "plan") == state["bundle"]["plan"],
                    "Reviewer inputs changed before launch")
            # Rebuild the prompt and evidence from the frozen role and recorded packet.
            role_key = "security_reviewer" if packet["reviewer_revision"] == (
                state["bundle"]["team"]["security_reviewer"]["revision"]) else "reviewer"
            if lens == DESIGN_LENS:
                role_key = "designer"  # P4-T3: the frozen designer reviews the design
            profile = state["bundle"]["team"][role_key]
            left_out = ("workspace", "directory", *(() if lens in PROMISE_LENSES else ("sources",)))  # P5-T28
            (view / "review.json").write_text(json.dumps({key: value for key, value in packet.items()
                                                       if key not in left_out}, indent=2))
            write_diff(view / "diff.patch", view / "base", view / "candidate", attempt["changed"],
                       packet.get("touched"))
            schema = report_schema(packet)
            (view / "review.schema.json").write_text(json.dumps(schema, indent=2))
            # The approved packs sit beside the review copy, never inside it (P3-T2).
            packs = self.knowledge_copy(state, session / "knowledge")
            sandboxed = isinstance(launcher, Sandbox)
            knowledge_path = (KNOWLEDGE_MOUNT if sandboxed else str(packs)) if packs else None
            passages = ()
            if lens in LENS_FOCUS:
                from .knowledge import search
                files = state["bundle"].get("team", {}).get("knowledge", {}).get("reviewer")
                passages = search(files, LENS_FOCUS[lens][1], LENS_PASSAGES) if files else ()
            # With a sandbox backend the reviewer may run commands to prove a finding (P1-T10, P3-T4).
            shell = "shell" in brain_tools(brain, "reviewer", None, sandboxed)
            text = review_prompt(profile, packet, knowledge_path, shell=shell, lens=lens, passages=passages)
            (view / "review.md").write_text(text)
            view_digest = fingerprint(inventory(view))
            response = session / "response.json"
            log = directory / ("reviewer-" + (lens + "-" if lens else "") + uuid4().hex + ".log")
            code = launch(brain, "reviewer", launcher, trust_host, work=view,
                          input_text=text, log=log, timeout=review_timeout,
                          response=response, schema=schema, max_turns=review_max_turns,
                          ledger={"run": self.root, "job": attempt["job"], "role": "reviewer"},
                          knowledge=packs)
            label = review_label(lens)
            # P5-T9: a review stopped on a plan limit is no verdict; the candidate stays pending.
            from .pause import hit
            stop = hit(brain, code, log, label, self.now(), job=attempt["job"])
            if stop:
                raise LimitReached(stop)
            # P4-T13: only a call that hit its limit and wrote nothing is a timeout to retry.
            if code == TIMED_OUT and not replied(brain, response, log, launcher):
                raise ReviewTimedOut(f"{label} exited {code}. Tested candidate remains pending.")
            require(code == 0, f"{label} exited {code}. Tested candidate remains pending.")
            require(fingerprint(inventory(view)) == view_digest, f"{label} modified its read-only input copy")
            # An adapter whose log is an event stream has no reply without the file (P2-T10).
            output = reply_path(brain, response, log, launcher)
            require(output is not None, f"Reviewer brain {brain.name} wrote no reply file. "
                    "Tested candidate remains pending.")
            require(not output.is_symlink() and output.stat().st_size <= 256_000,
                    "Reviewer output was linked or exceeded the report limit")
            reply = output.read_text(encoding="utf-8")
            report = parse_result(brain, reply)
            # The reply carries the usage, or else the call's log does (an event stream, P2-T10).
            spent = usage(brain, reply) or (usage(brain, read_tail(log, limit=REPLY_LIMIT))
                                            if output != log and log.is_file() and not log.is_symlink()
                                            else None)
            require(isinstance(report, dict) and len(json.dumps(report)) <= 256_000,
                    "Reviewer output exceeded the report limit")
            return report, spent

    def calibrate_review(self, attempt, findings, ids):
        """Record each job-review finding for calibration, its outcome unknown so far (P3-T4)."""
        from . import calibration
        calibration.append(self.root, [
            {"finding": finding_id, "job": attempt["job"], "attempt": attempt["id"],
             "lens": finding.get("lenses") or ["combined"], "category": finding["category"],
             "severity": finding["severity"], **({"suspected": True} if finding.get("suspected") else {}),
             "outcome": "unknown"} for finding, finding_id in zip(findings, ids)])

    def calibrate_fix(self, state, job, proposed):
        """When a job comes back, each finding that sent it back is confirmed if the new candidate
        changed that finding's path (P3-T4): a blocker returned automatically, or a finding the
        owner sent back with decide --fix."""
        from . import calibration
        previous = self.attempts_for(state, job)
        last = previous[-1] if previous else None
        if not last or last.get("failure_kind") != "review" or not last.get("candidate"):
            return
        try:
            before = inventory(self.root / last["candidate"]["path"])
        except (BuilderError, OSError):
            return
        known = calibration.outcomes(calibration.rows(self.root))
        decisions = last.get("decisions", {})
        rows = []
        for finding, finding_id in zip(last.get("review", {}).get("findings", []), last.get("finding_ids", [])):
            sent_back = finding["severity"] == "blocking" or (decisions.get(finding_id) or {}).get("kind") == "fix"
            path = calibration.finding_path(finding.get("path"))
            if (sent_back and known.get(finding_id, {}).get("outcome") == "unknown"
                    and before.get(path) != proposed.get(path)):
                rows.append({**known[finding_id], "attempt": state["active"]["id"], "outcome": "confirmed"})
        for row in rows:
            row.pop("at", None)
        calibration.append(self.root, rows)

    def typed_claims(self, attempt):
        """The claims of a typed hand-off (P4-T9) as the reviewer gets them, or None when the attempt
        had no hand-off tool or its hand-off is missing or invalid; then the attempt records why in a
        warning and the final message's labelled claims stand in."""
        folder = self.attempt_dir(attempt) / HANDOFF_FOLDER
        if not folder.is_dir():
            return None  # no hand-off tool: the final message is the hand-off, as before P4-T9
        data, problem = handoff_mcp.read(folder / "handoff.json")
        if data is None:
            attempt["handoff"] = {"via": "final message"}
            reason = (f"The worker's submit_handoff hand-off was invalid ({problem[:500]})" if problem
                      else "The worker gave no hand-off through submit_handoff")
            self.warn(attempt, reason + "; its claims were read from its final message instead")
            return None
        attempt["handoff"] = {"via": "submit_handoff", "summary": data["summary"],
                              **{key: data[key] for key in ("changed", "blocked") if key in data}}
        if "blocked" in data:
            self.warn(attempt, f"The worker reported it was blocked: {data['blocked']}")
        return handoff_mcp.claim_lines(data)

    @staticmethod
    def warn(attempt, warning):
        attempt.setdefault("warnings", []).append(warning)
        print(f"{attempt['job']} | warning: {warning}", file=sys.stderr, flush=True)

    def keep_claims(self, state, job, brain, log):
        """Keep the labelled claims of a launched worker's hand-off for the reviewer (P3-T1): the
        typed hand-off's (P4-T9) when the worker had the tool and used it, else the final message's.
        Workers write no reasoning note (P3-T1b, finding 65), so nothing else reaches the reviewer and
        nothing is rejected here: a hand-off with no labelled claim gives the attempt a warning at any
        depth."""
        attempt = state["active"]
        said = brain.adapter.summary(read_tail(log, limit=200_000) if log.is_file() else "")  # may keep no log
        typed = self.typed_claims(attempt)
        attempt["claims"], left_out = (typed, 0) if typed is not None else labelled_claims(said)
        deviations = design_deviations(said)
        if deviations:
            # P4-T4: each declared design deviation is a design backlog item the designer's review decides.
            from .decisions import record_deviations
            attempt["deviations"] = deviations
            attempt["deviation_ids"] = record_deviations(self.root, attempt, deviations)
        warnings = []
        if left_out:  # P3-T1c: a lone label with no list item above it is never sent bare
            warnings.append(f"{left_out} label{'s' if left_out > 1 else ''} in the worker's final message "
                            "stood alone with no list item above to label and "
                            f"{'were' if left_out > 1 else 'was'} left out of the claims")
        shortened = sum(claim.endswith(CUT_MARK) or CUT_MARK + " [" in claim for claim in attempt["claims"])
        if shortened:  # finding 73: say a claim was cut, so the owner and the reviewer know
            warnings.append(f"{shortened} claim{'s' if shortened > 1 else ''} in the worker's final message "
                            f"{'were' if shortened > 1 else 'was'} cut to {CLAIM_LENGTH} characters; the reviewer "
                            "sees each marked (cut)")
        if not attempt["claims"]:
            warnings.append("The worker's hand-off (submit_handoff) carried no claims; the reviewer treats "
                            "everything it says as unverified" if typed is not None else
                            "The worker's final message labelled no claims ([verified], [inferred] or [assumed]); "
                            "the reviewer treats everything it says as unverified")
        for warning in warnings:
            self.warn(attempt, warning)
        self.save(state)

    def run_gates(self, state, contract, job, candidate, proposed, directory, launcher, changed=()):
        """The job's gates (every gate on the final job). Build setup runs once, before the
        first gate, script or command (P4-G finding 107), in a prepared copy that is removed afterwards. The runner's own CI
        gates run first (P4-T11, builder/ci.py): vesper.ci and vesper.actionlint."""
        from .ci import CI_GATE, actionlint_check, runner_gates
        build = contract.get("build", {})
        gate_env = contract.get("gate_env", ())
        dependencies = self.control / "cache" if build.get("setup") else None
        mode = stat.S_IMODE(candidate.stat().st_mode)
        final = len(state["completed"]) + 1 == len(contract["jobs"])
        git_mode = bool(state["bundle"].get("intake", {}).get("repository"))
        for gate in runner_gates(git_mode=git_mode, final=final, changed=changed, candidate=proposed):
            if gate == CI_GATE:
                self.run_ci_gate(state, contract, candidate, directory)
            else:
                self.run_check(state, actionlint_check(proposed), candidate, directory, launcher, gate_env=gate_env)
            require(inventory(candidate) == proposed and stat.S_IMODE(candidate.stat().st_mode) == mode,
                    f"Check {gate} modified the candidate")
        with ExitStack() as cleanup:
            prepared = None
            for check in contract["checks"]:
                if not (final or check["id"] in job["checks"]):
                    continue
                if dependencies and prepared is None:
                    temp = cleanup.enter_context(tempfile.TemporaryDirectory(dir=directory, prefix="setup-"))
                    prepared = Path(temp) / "work"
                    self.run_setup(state, build, candidate, proposed, prepared, directory, launcher,
                                   gate_env, dependencies)
                self.run_check(state, check, candidate, directory, launcher, gate_env=gate_env,
                               prepared=prepared, ignore=build.get("ignore", ()), dependencies=dependencies)
                require(inventory(candidate) == proposed and stat.S_IMODE(candidate.stat().st_mode) == mode,
                        f"Check {check['id']} modified the candidate")

    def run_ci_gate(self, state, contract, candidate, directory):
        """vesper.ci (P4-T11): the candidate's .github/workflows/ci.yml runs exactly the contract's
        command gates. Read by the runner, no process; recorded and logged like a gate."""
        from .ci import CI_FILE, CI_GATE, gate_report
        logs = directory / "logs"
        logs.mkdir(exist_ok=True)
        log = logs / (CI_GATE + ".log")
        path = candidate / CI_FILE
        text = path.read_bytes().decode("utf-8", errors="replace") if path.is_file() else None
        from .amendments import verified
        later = frozenset(record["check"]["id"] for record, _ in verified(self, state))  # add-check (P2-T6)
        report, passed = gate_report(contract, text, later)
        log.write_text(report, encoding="utf-8")
        state["active"]["checks"].append({"id": CI_GATE, "exit_code": 0 if passed else 1,
                                          "log": str(log.relative_to(self.root))})
        self.save(state)
        require(passed, f"Check {CI_GATE} exited 1\n{read_tail(log)}")

    def run_setup(self, state, build, candidate, manifest, prepared, directory, launcher, gate_env, dependencies):
        """Install toolchain dependencies (pnpm install, go mod download) into a copy of the
        candidate. The only gate-side step a launcher may give network access. It must leave
        tracked files, lockfiles included, exactly as the candidate has them."""
        require("repair" not in state["bundle"], "Vesper repairs cannot run build setup")
        logs = directory / "logs"
        logs.mkdir(exist_ok=True)
        for name in ("go-mod", "pnpm-store"):
            (dependencies / name).mkdir(mode=0o700, parents=True, exist_ok=True)
        copy_tree(candidate, prepared)
        require(inventory(prepared) == manifest, "Gate inputs changed during preparation")
        results = state["active"].setdefault("setup", [])
        for index, command in enumerate(build["setup"], 1):
            log = logs / f"setup-{index}.log"
            with tempfile.TemporaryDirectory(dir=directory, prefix="setup-home-") as temp:
                # -modcacherw keeps Go's module cache deletable along with the run.
                goflags = " ".join(filter(None, (os.environ.get("GOFLAGS") if "GOFLAGS" in gate_env else None,
                                                 "-modcacherw")))
                code = launch_command("setup", command, prepared, temp, log, launcher, build.get("timeout", 600),
                                      gate_env, dependencies, {"GOFLAGS": goflags})
            results.append({"command": command, "exit_code": code, "log": str(log.relative_to(self.root))})
            self.save(state)
            require(code == 0, f"Build setup {command[0]} exited {code}\n{read_tail(log)}")
        after = inventory(prepared, build.get("ignore", ()))
        changed = sorted(path for path in manifest.keys() | after.keys() if manifest.get(path) != after.get(path))
        require(not changed, "Build setup changed tracked files: " + ", ".join(changed))
        require(inventory(candidate) == manifest, "Build setup modified the candidate")

    def run_check(self, state, check, candidate, directory, launcher, gate_env=(), prepared=None, ignore=(),
                  dependencies=None):
        logs = directory / "logs"
        logs.mkdir(exist_ok=True)
        log = logs / (check["id"] + ".log")
        # Whatever the gate saves here (screenshots, traces) reaches the reviewer (P2-T1).
        artifacts = directory / "artifacts" / check["id"]
        artifacts.mkdir(parents=True, exist_ok=True)
        limit = check.get("timeout", REGRESSION_TIMEOUT if check["id"] == "VESPER_REGRESSION" else 45)
        package, manifest = checks_package(self, state)
        if "command" in check:
            code, intact = execute_command_check(check["command"], check.get("overlay"), package, manifest,
                                                 candidate, inventory(candidate), log, launcher,
                                                 timeout=limit, gate_env=gate_env, prepared=prepared,
                                                 ignore=ignore, dependencies=dependencies, artifacts=artifacts)
        else:
            code, intact = execute_check(check["script"], package, manifest, candidate, inventory(candidate), log,
                                         launcher, timeout=limit, gate_env=gate_env, artifacts=artifacts,
                                         prepared=prepared, ignore=ignore, dependencies=dependencies)
        result = {"id": check["id"], "exit_code": code, "log": str(log.relative_to(self.root))}
        if check.get("blocking", True) is False:
            result["blocking"] = False  # recorded only, such as a mutation score (P3-T3)
        state["active"]["checks"].append(result)
        self.save(state)
        require(intact, f"Check {check['id']} modified the candidate or check package")
        require(code == 0 or not result.get("blocking", True), f"Check {check['id']} exited {code}\n{read_tail(log)}")
        failure_id = state["bundle"].get("repair", {}).get("failure_id")
        if check["id"] == "VESPER_REPRO" and failure_id:
            from .repair import read_repro_result
            try:
                read_repro_result(log, failure_id, "fixed")
            except BuilderError as exc:
                result["evidence_error"] = str(exc)
                self.save(state)
                raise

    def run(self, selection, launcher=None, *, trust_host=False, review_timeout=180, review_max_turns=20,
            start_after=None, clock=None, sleep=None, reserve=None, explore=False, ignore_limits=False,
            wait=False, notify=None):
        """Run every ready job unattended. ``selection`` (brains.Selection) picks each job's
        worker brain by role and the reviewer brain (by default the job's worker brain).

        With ``explore`` (P3-T5), a frontend job's candidate that passes its gates at focused or
        full depth gets an exploratory QA session (the qa brain) before its review; a session
        that fails is a warning on the attempt, and the review goes on.

        Before every attempt of a job, a retry included, the plan limits are checked (P2-T4,
        P4-T0): an attempt that would cross the reserve is not started and the run returns
        ``paused_for_limits``; the next ``run`` starts that attempt. A started attempt is never
        stopped. ``start_after`` ("HH:MM") waits for that local time first. With ``ignore_limits`` (the
        owner's override, P4-G, 15 Dec 2026, for this run only) the check still runs, but an attempt it
        would pause starts, and ``limit_notes`` names each limit it would cross.

        On macOS the Mac is kept awake until ``run`` returns (P4-T13), and a candidate review that
        timed out with no reply is launched once more in the same run.

        A plan limit is a pause (P5-T9): a worker or review call that stops on one is not an attempt, a
        failure or a verdict; the run returns ``paused_for_limits`` with ``resets_at`` and keeps the
        work, and the next ``run`` resumes the kept call. With ``wait`` it sleeps until the reset (or a
        fresh reading) and continues, keeping the Mac awake, and stops at the first owner step, which
        ``waiting_for_owner`` names and ``notify`` (a macOS notification) announces."""
        from . import pause as limits
        review_limits(review_timeout, review_max_turns)
        self.run_clock = clock  # a review or exploratory session stopped on a limit is dated by it too
        try:
            with kept_awake():
                while True:
                    result = self.run_jobs(selection, launcher, trust_host=trust_host,
                                           review_timeout=review_timeout, review_max_turns=review_max_turns,
                                           start_after=start_after, clock=clock, sleep=sleep, reserve=reserve,
                                           explore=explore, ignore_limits=ignore_limits)
                    start_after = None
                    if not (wait and result.get("status") == "paused_for_limits"):
                        break
                    limits.wait_for(result["pause"], clock=clock, sleep=sleep)
        finally:
            self.run_clock = None
        step = owner_step(result) if wait else None
        if step:
            result["waiting_for_owner"] = step
            (notify or limits.notify)(step)
        return result

    def paused(self, pause, notes):
        """The result of a run that stopped for the plan limits (P2-T4, P5-T9)."""
        return {**self.status(), "status": "paused_for_limits", "pause": pause,
                **({"limit_notes": notes} if notes else {})}

    def hold_review(self, pause, notes, stage="review"):
        """A review call (or, with ``stage`` explore, the exploratory session before it) stopped on a plan
        limit (P5-T9): no verdict; the candidate stays pending and the next run starts at that stage."""
        state = self.state()
        state["active"]["paused"] = {"pause": pause, "stage": stage, "digest": state["digest"]}
        self.save(state)
        return self.paused(pause, notes)

    def resumed_call(self, state, contract, attempt, brain, launcher, workspace):
        """(prompt, session) for the next call of an attempt a plan limit stopped (P5-T9): its own
        session with a short prompt when it can be resumed, else a fresh session given the kept
        workspace, its diff against the attempt's start and the last summary."""
        from . import pause as limits
        held = attempt["paused"]
        sandboxed = isinstance(launcher, Sandbox)
        kept = dict(held["session"], folder=str(self.root / held["session"]["folder"]),
                    adapter=held.get("adapter")) if held.get("session") else None
        session = limits.resumable(brain, kept, sandboxed)
        if session is not None:
            return limits.RESUME_PROMPT, session
        start = self.snapshot(state)
        origin = next((item for item in state["attempts"] if item["id"] == attempt.get("started_from")), None)
        if origin and origin.get("candidate"):
            start = self.root / origin["candidate"]["path"]
        ignore = (*contract.get("build", {}).get("ignore", ()), GATES_DIR)
        changed, diff = limits.changes(start, workspace, ignore)
        prompt = (self.attempt_dir(attempt) / "job.md").read_text(encoding="utf-8") + held.get("notes", "")
        fresh = limits.new_session(brain, self.attempt_dir(attempt)) if sandboxed else None
        return limits.continuation(prompt, changed, diff, held.get("summary")), fresh

    def run_jobs(self, selection, launcher, *, trust_host, review_timeout, review_max_turns, start_after, clock,
                 sleep, reserve, explore, ignore_limits=False):
        from . import usage as plan_usage
        if start_after:
            plan_usage.wait_until(start_after, clock=clock, sleep=sleep)
        if reserve is None:
            from .brains import load_settings
            try:
                reserve = load_settings().get("limits.reserve_percent", 25)
            except BuilderError:
                reserve = 25
        notes = []
        limits = {"review_timeout": review_timeout, "review_max_turns": review_max_turns, "retry_timed_out": True}
        state = self.state()
        contract = self.frozen_contract(state)
        if "repair" in state["bundle"]:
            require(launcher, "Vesper repairs require a confined launcher")
        jobs = {job["id"]: job for job in contract["jobs"]}

        def reviewer_for(job):
            return selection.reviewer(lambda: selection.worker(job["role"]))

        def designer_for(job):
            """The designer review's brain, or None when the job gets no design review (P4-T3)."""
            from .usage import design_reviewed
            if not design_reviewed(state["bundle"], job):
                return None
            return selection.designer(lambda: reviewer_for(job))

        from . import pause as plan_pause
        from .decisions import open_decisions

        def now():
            return clock() if clock else datetime.now(UTC)

        if state["active"] and open_decisions(state["active"]):
            return {**self.status(), **({"limit_notes": notes} if notes else {})}
        held = state["active"].get("paused") if state["active"] else None
        if held and held.get("digest") != state["digest"]:
            # P5-T9: a session is never resumed across a changed plan digest.
            self.finish(state, "interrupted", "The plan digest changed while a plan limit held this attempt; its "
                        "kept session was not resumed", "interrupted")
            state = self.state()
        elif held and plan_pause.not_yet(held["pause"], now()):
            return self.paused(held["pause"], notes)
        if state["active"]:
            if "review" in state["active"]:
                active_job = jobs[state["active"]["job"]]
                stopped = state["active"].pop("paused", None)
                if stopped:
                    self.save(state)
                if stopped and stopped.get("stage") == "explore" and explore:
                    # The exploratory session a plan limit stopped runs again, then the review.
                    from .exploratory import why_not
                    if why_not(state["bundle"], active_job) is None:
                        explorer = selection.worker("qa")
                        brain_command(explorer, "worker", launcher, trust_host)
                        try:
                            self.explore_candidate(state, explorer, launcher, trust_host)
                        except LimitReached as exc:
                            return self.hold_review(exc.pause, notes, stage="explore")
                try:
                    self.review_candidate(brain=reviewer_for(active_job), launcher=launcher, trust_host=trust_host,
                                          designer=lambda: designer_for(active_job), **limits)
                except LimitReached as exc:
                    return self.hold_review(exc.pause, notes)
                state = self.state()
            elif state["active"].get("paused"):
                pass  # the kept call resumes below, after the limit check
            else:
                active = state["active"]
                require(active["provider"] != "manual" or "adapter" in active,
                        "Submit or abandon the active manual attempt first")
                self.finish(state, "interrupted", "Recovered after an interrupted runner", "interrupted")
        while self.ready(state, contract):
            if self.status()["status"] in ("blocked", "awaiting_decision"):
                break
            # Choose and check every brain the job needs before it starts.
            ready = self.ready(state, contract)
            current = ready
            pause, found = plan_usage.limit_check(
                contract, state["bundle"], ready, plan_usage.entries(), reserve=reserve, explore=explore,
                brains=lambda role, current=current: (reviewer_for(current) if role == "reviewer"
                                                      else designer_for(current) if role == "design-review"
                                                      else selection.worker(role)),
                now=clock() if clock else datetime.now(UTC), attempt=len(self.attempts_for(state, ready)) + 1,
                ignore_limits=ignore_limits)
            notes += [note for note in found if note not in notes]
            if pause:
                return self.paused(pause, notes)
            brain = selection.worker(ready["role"])
            brain_command(brain, "worker", launcher, trust_host, role=ready["role"])
            reviewer = reviewer_for(ready) if "team" in state["bundle"] else None
            if reviewer:
                brain_command(reviewer, "reviewer", launcher, trust_host, max_turns=review_max_turns)
            designer = designer_for(ready) if reviewer else None
            if designer:
                brain_command(designer, "reviewer", launcher, trust_host, max_turns=review_max_turns)
            explorer = None
            if explore and reviewer:
                from .exploratory import why_not
                if why_not(state["bundle"], ready) is None:
                    explorer = selection.worker("qa")
                    brain_command(explorer, "worker", launcher, trust_host)
            # Shell only inside a real sandbox backend (P1-T10); the prompt says so only then.
            shell = "shell" in brain_tools(brain, "worker", ready["role"], isinstance(launcher, Sandbox))
            typed = typed_handoff(brain, launcher)  # P4-T9: the hand-off tool, inside a sandbox only
            held = state["active"] if state["active"] and state["active"].get("paused") else None
            if held and held["paused"].get("adapter") not in (None, brain.adapter.name):
                # Its brief and hand-off were made for the brain that stopped; a new brain starts afresh.
                self.finish(state, "interrupted", f"The worker brain changed from {held['paused']['adapter']} to "
                            f"{brain.adapter.name} while a plan limit held this attempt; it was not resumed",
                            "interrupted")
                held = None
            if held:
                # P5-T9: the kept call of the attempt a plan limit stopped; still the same attempt.
                require(held["job"] == ready["id"], "The attempt a plan limit stopped is not the next job's")
                job, attempt, workspace = ready, held, self.attempt_dir(held) / "workspace"
                prompt, session = self.resumed_call(state, contract, attempt, brain, launcher, workspace)
            else:
                job, attempt, workspace, prompt = self.begin(state, contract, brain.name, brain.adapter.name, shell,
                                                             sandboxed=isinstance(launcher, Sandbox),
                                                             model=brain.model, handoff=typed)
                session = (plan_pause.new_session(brain, self.attempt_dir(attempt))
                           if isinstance(launcher, Sandbox) else None)
            pack_copy = self.attempt_dir(attempt) / "knowledge"
            log = self.attempt_dir(attempt) / ("worker.log" if not held else f"worker-{uuid4().hex[:8]}.log")
            print(f"{job['id']} | {brain.name} | attempt {attempt['id'][:8]}" + (" (resumed)" if held else ""),
                  file=sys.stderr, flush=True)

            def record_child(pid, attempt=attempt, state=state):
                attempt["child_pid"] = pid
                self.save(state)

            notes_for_worker = ""
            if held:
                cache = held["paused"].get("dependencies")
                prepared = {"cache": Path(cache) if cache else None}
            else:
                # P4-G finding 94: in a sandbox Vesper (no AI) installs the job's dependencies in its copy first,
                # reaching the package registries only; the worker then works offline with them.
                from .worker_dependencies import prepare as prepare_dependencies
                prepared = prepare_dependencies(
                    state["bundle"], contract, job, workspace, launcher=launcher, directory=self.attempt_dir(attempt),
                    cache=self.control / "cache", baseline=(self.snapshot(state), self.check_snapshot(state)),
                    git_mode=bool(state["bundle"].get("intake", {}).get("repository")))
                attempt["dependencies"] = [{**step, "log": str(Path(step["log"]).relative_to(self.root))}
                                           for step in prepared["steps"]]
                if prepared["skipped"]:
                    attempt.setdefault("warnings", []).append(f"Dependencies not prepared: {prepared['skipped']}")
                if not prepared["ok"]:
                    # Never terminal: the worker starts without them and is told why; the gates' setup decides.
                    attempt.setdefault("warnings", []).append(prepared["reason"][:2000])
                    notes_for_worker += ("\n\nVesper could not prepare this job's dependencies before you started, so some "
                               "packages may be missing from your copy; you have no network to install them. What "
                               "failed:\n" + prepared["reason"][-1500:] + "\n")
                elif prepared["cache"] is not None:
                    from .worker_dependencies import OFFLINE_NOTE
                    notes_for_worker += OFFLINE_NOTE
                    if prepared["skipped"]:
                        notes_for_worker += f"Its packages were not installed: {prepared['skipped']}.\n"
                elif prepared["skipped"]:
                    from .worker_dependencies import SKIPPED_NOTE
                    notes_for_worker += SKIPPED_NOTE.format(reason=prepared["skipped"])
                prompt += notes_for_worker
            # P4-G finding 96: the worker reads the approved plan (screens, renders) and copies what it
            # names (fonts, images) from its own checked copy, read-only at /plan in a sandbox.
            plan_copy = self.attempt_dir(attempt) / "plan"
            try:  # the copy goes on every path, the worker done or never started; the approval keeps the plan
                copy_tree(self.approval(state) / "plan", plan_copy)
                require(inventory(plan_copy) == state["bundle"]["plan"],
                        "The approved plan changed before the worker started")
                if isinstance(launcher, Sandbox) and not (session and session.resume):
                    prompt += PLAN_NOTE
                self.save(state)
                # The role's MCP servers from the personal config start only inside a sandbox (P4-T2).
                servers = servers_for(job["role"], selection.values()) if isinstance(launcher, Sandbox) else ()
                code = launch(brain, "worker", launcher, trust_host, work=workspace, input_text=prompt, log=log,
                              timeout=job.get("timeout", 180), on_start=record_child, role=job["role"],
                              ledger={"run": self.root, "job": job["id"], "role": job["role"]},
                              knowledge=pack_copy if pack_copy.is_dir() else None, mcp=servers,
                              handoff=self.attempt_dir(attempt) / HANDOFF_FOLDER if typed else None,
                              dependencies=prepared["cache"] if isinstance(launcher, Sandbox) else None,
                              plan=plan_copy, session=session)
            finally:
                discard_tree(plan_copy)
            attempt["worker_log"] = str(log.relative_to(self.root))
            stop = plan_pause.hit(brain, code, log, f"{job['id']}'s worker", now(), job=job["id"],
                                  attempt=len(self.attempts_for(state, job)) + 1)
            if stop:
                # P5-T9: not counted, not failed, not reviewed; the workspace, log and session are kept.
                said = brain.adapter.summary(read_tail(log, limit=200_000))
                attempt.setdefault("calls", []).append({"outcome": "limit", "limit": stop["limit"], "at": stop["at"],
                                                        "log": str(log.relative_to(self.root))})
                attempt["paused"] = {
                    "pause": stop, "stage": "worker", "digest": state["digest"], "adapter": brain.adapter.name,
                    "session": {"id": plan_pause.reported_session(brain, session, log),
                                "folder": str(session.folder.relative_to(self.root))} if session else None,
                    "summary": said[-plan_pause.SUMMARY_LIMIT:],
                    "notes": held["paused"].get("notes", "") if held else notes_for_worker,
                    "dependencies": str(prepared["cache"]) if prepared["cache"] else None}
                self.save(state)
                return self.paused(stop, notes)
            if attempt.pop("paused", None) is not None:
                self.save(state)
            if code != 0:
                said = brain.adapter.summary(read_tail(log, limit=200_000))
                self.finish(state, "worker_failed",
                            f"Worker brain {brain.name} exited {code}\n{said[-3500:]}", "provider")
            else:
                self.keep_claims(state, job, brain, log)
                result = self.verify(state, contract, job, workspace, launcher)
                try:
                    if result["outcome"] == "awaiting_review" and explorer:
                        self.explore_candidate(state, explorer, launcher, trust_host)
                except LimitReached as exc:
                    return self.hold_review(exc.pause, notes, stage="explore")
                try:
                    if result["outcome"] == "awaiting_review":
                        self.review_candidate(brain=reviewer, launcher=launcher, trust_host=trust_host,
                                              designer=designer, **limits)
                except LimitReached as exc:
                    return self.hold_review(exc.pause, notes)
                state = self.state() if result["outcome"] == "awaiting_review" else state
        return {**self.status(), **({"limit_notes": notes} if notes else {})}

    def explore_candidate(self, state, brain, launcher, trust_host):
        """`run --explore`: one exploratory session on the tested candidate (P3-T5). It never holds
        the candidate: a session that fails leaves a warning on the attempt."""
        from .exploratory import explore
        attempt = state["active"]
        print(f"{attempt['job']} | {brain.name} | exploratory session", file=sys.stderr, flush=True)
        try:
            explore(self, brain, launcher, trust_host, state=state)
        except LimitReached as exc:
            # P5-T9: the run pauses before the review; the next run (with --explore) runs the session again.
            attempt.setdefault("warnings", []).append(f"The exploratory session stopped on a plan limit: {exc}"[:2000])
            self.save(state)
            raise
        except (BuilderError, OSError, UnicodeError) as exc:
            warning = f"The exploratory session did not finish: {str(exc)[:1500]}"
            attempt.setdefault("warnings", []).append(warning)
            print(f"{attempt['job']} | warning: {warning}", file=sys.stderr, flush=True)
            self.save(state)

    def export(self, destination):
        state = self.state()
        self.frozen_contract(state)
        known = self.check_snapshot(state)
        require(destination != self.root and self.root not in destination.parents,
                "Export outside the project directory")
        require(not destination.exists(), "Export destination already exists")
        destination.parent.mkdir(parents=True, exist_ok=True)
        delivered = self.delivery(state)  # the snapshot and the plan's decision records (P4-T7)
        try:
            return self.export_delivery(state, known, delivered, destination)
        finally:
            if delivered != self.snapshot(state):
                discard_tree(delivered)  # rebuilt by every delivery; nothing reads it after (note on #98)

    def export_delivery(self, state, known, delivered, destination):
        from .planning import delivered_records
        records = delivered_records(self.approval(state) / "plan", state["bundle"]["plan"])
        with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".builder-export-") as staging:
            copy = Path(staging) / "app"
            copy_tree(delivered, copy)
            # End to end: without the records, the copy is the approved snapshot; each record is its
            # approved plan file.
            contents = inventory(copy)
            folders = {parent.as_posix() for name in records for parent in Path(name).parents} - {"."}
            snapshot = {name: entry for name, entry in contents.items()
                        if name not in records and (name not in folders or name in known)}
            require(fingerprint(snapshot) == state["snapshot_digest"], "Snapshot changed during export")
            plan = state["bundle"]["plan"]
            for name, source in records.items():
                relative = source.relative_to(self.approval(state) / "plan").as_posix()
                require(contents.get(name, [None])[0] == plan[relative][0],
                        f"Decision record changed during export: {name}")
            require(not destination.exists(), "Export destination already exists")
            copy.rename(destination)
        return {"snapshot": state["snapshot_id"], "destination": str(destination),
                "completed": state["completed"]}
