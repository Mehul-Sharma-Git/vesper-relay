"""`vesper continue` (P5-T11): read a run's state and do its next safe step, or say whose step is next.

``next_step`` starts nothing and changes no plan, check or approval. It names the step and whose it is: Vesper's own (``vesper``), the owner's
(``owner``: a decision, a pick, an approval, where to export), the planner's (``planner``, which the host
assistant does: write or revise the plan, write a round's note), the host assistant's own (``assistant``: a
manual attempt it is working on) or nobody's. ``advance`` does one step when it is Vesper's and stops at
any other. No owner step is ever taken here and no confirmation answered: the owner gets the command.

It is safe to run any number of times. A step is done again only when what it reads has changed; what the
run's own records cannot say (which plan a QA round already saw, the note a kept round started from, where
the owner had it exported) is kept in ``.builder/continue.json``. Losing that file costs a repeated round
at most, never an owner step.
"""
import json
import shlex
import sys
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path

from .contracts import (
    BuilderError,
    fingerprint,
    inventory,
    review_bundle,
)

FILE = "continue.json"
PLAN_FILES = ("product.md", "design.md", "architecture.md", "decisions.md")
CRITIQUES = 3  # launched critiques per packet (planning.review_plan)
ROUNDS = {"designer": ("draft-design", 900), "qa": ("draft-checks", 600)}
WHOSE = {"vesper": "Vesper's: run continue again", "owner": "the owner's", "planner": "the planner's, the host assistant",
         "assistant": "the host assistant's", "nobody": "nothing left"}
UNREADABLE = (BuilderError, OSError, ValueError, KeyError, TypeError, AttributeError)


# What the run's records cannot say ---------------------------------------------------------------

def memory(runner):
    try:
        data = json.loads((runner.control / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def remember(runner, **values):
    from .runner import atomic_json
    runner.control.mkdir(mode=0o700, exist_ok=True)
    atomic_json(runner.control / FILE, {**memory(runner), **values})


def remember_round(runner, role, *, task=None, timeout=None, known_good=None):
    """The options a designer's or QA round starts with, so a round a limit stopped can be resumed with
    the same note (its inputs include it)."""
    rounds = memory(runner).get("rounds")
    options = {"task": task, "timeout": timeout, "known_good": str(Path(known_good).resolve()) if known_good else None}
    remember(runner, rounds={**(rounds if isinstance(rounds, dict) else {}), role: options})


@contextmanager
def round_started(runner, role, **options):
    """Remember a round's options while it runs, and after it when it finished or was kept. A round that never
    started (options Vesper refuses, the reserve guard) leaves those of an earlier one as they were."""
    before, record, finished = memory(runner).get("rounds"), kept_record(runner, role), False
    remember_round(runner, role, **options)
    try:
        yield
        finished = True
    finally:
        if not finished and kept_record(runner, role) == record:
            remember(runner, rounds=before)


def kept_record(runner, role):
    """What the role's kept round remembers, or {} with none kept."""
    from .pause import round_folder
    return data_file(round_folder(runner, role) / "round.json")


def round_options(runner, role):
    rounds = memory(runner).get("rounds")
    options = rounds.get(role) if isinstance(rounds, dict) else None
    return options if isinstance(options, dict) else {}


def remember_export(runner, result):
    exports = memory(runner).get("exports")
    remember(runner, exports=[*(exports if isinstance(exports, list) else []),
                              {"snapshot": result["snapshot"], "destination": result["destination"]}])


def drafts(runner):
    from .pause import inputs_of
    return inputs_of(runner, ("plan", "checks", "seed"))


def round_inputs(runner, role, options):
    """The inputs a round of ``role`` with these options starts from, as ``draft_design`` and
    ``draft_checks`` compute them (a test holds the two together)."""
    from .pause import inputs_of
    task = (options.get("task") or "").strip()
    note = ":" + sha256(task.encode()).hexdigest()
    if role == "designer":
        return inputs_of(runner, ("plan", "seed")) + note
    known_good = options.get("known_good")
    return (inputs_of(runner, ("plan", "checks", "seed"))
            + (":" + fingerprint(inventory(Path(known_good))) if known_good else "") + (note if task else ""))


# Steps --------------------------------------------------------------------------------------------

def step(whose, name, say, *commands):
    return {"whose": whose, "step": name, "say": say, "commands": list(commands)}


def command(runner, *words):
    return " ".join(["vesper --project", shlex.quote(str(runner.root)), *words])


def data_file(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def items(value):
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def next_step(runner, to=None):
    """The run's next step and whose it is; ``to`` is the export destination the owner gave."""
    if runner.state_file.exists():
        return approved_step(runner, to)
    return (kept_step(runner) or unwritten_step(runner) or decision_step(runner) or design_step(runner)
            or checks_step(runner) or review_step(runner))


def kept_step(runner):
    """A designer's or QA round a limit, its time limit or Vesper's checks stopped, over this plan."""
    from .pause import inputs_of
    for role, (name, _) in ROUNDS.items():
        kept = kept_record(runner, role)
        inputs = kept.get("inputs")
        if not isinstance(inputs, str):
            continue
        try:
            if inputs == round_inputs(runner, role, round_options(runner, role)):
                if kept.get("reason") == "checks" and memory(runner).get("refused") == [role, inputs]:
                    return step("planner", "round-refused", f"Resuming the {role}'s kept round did not fix what Vesper's "
                                "checks refused. Revise the plan or give another note (either starts a new round), or run "
                                f"{name} with the same note to resume it once more. Refused:\n{kept.get('problems') or ''}",
                                command(runner, name, '--task "..."'))
                return step("vesper", name, f"Resume the {role}'s kept round ({name}).")
        except (BuilderError, OSError):
            pass  # the known-good tree it used is gone: only its own command can say what replaces it
        if inputs.split(":")[0] == inputs_of(runner, ("plan", "seed") if role == "designer"
                                             else ("plan", "checks", "seed")):
            return step("planner", "resume-round", f"The {role}'s round is kept, but not the options it started with. "
                        "Run the same command again with the same --task (and --known-good) to resume it; another "
                        "note starts a new round.", command(runner, name, '--task "..."'))
    return None


def unwritten_step(runner):
    plan = runner.root / "plan"
    missing = []
    for name in PLAN_FILES:
        try:
            written = (plan / name).read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError):
            written = ""
        if not written:
            missing.append(f"plan/{name}")
    if (runner.root / ".vesper.json").is_file() and not isinstance(data_file(plan / "planning.json").get("impact"), dict):
        missing.append("plan/planning.json (its impact and the sections its depth needs)")
    contract = data_file(plan / "contract.json")
    empty = [name for name in ("title", "delivery", "requirements", "jobs") if not contract.get(name)]
    if empty:
        missing.append(f"plan/contract.json ({', '.join(empty)})")
    if not missing:
        return None
    return step("planner", "write-plan", "Write the plan from plan/idea.md, as docs/PLANNER.md says. Still to write: "
                + ", ".join(missing) + ".", command(runner, "brief"))


def decision_step(runner):
    """The recommended set (P4-T14): decisions a job depends on that the owner has not answered."""
    from .planning import decision_lines, decisions_section, waiting_decisions
    manifest = data_file(runner.root / "plan" / "planning.json")
    try:
        waiting = waiting_decisions(manifest)
    except UNREADABLE:
        waiting = None
    if waiting == {}:
        return None
    try:
        # `review`'s own rules, so the owner is never asked from a list it would refuse. The records of the
        # answered ones and the seed's proposals are left to `review`.
        decisions_section([{key: value for key, value in item.items() if key != "seed"} for item in manifest["decisions"]],
                          {"contract": data_file(runner.root / "plan" / "contract.json"),
                           "record": lambda number: ("accepted", "")})
        lines = decision_lines(manifest, {})
    except BuilderError as exc:
        return step("planner", "revise-plan", f"Revise the plan: {exc}")
    except UNREADABLE:
        return None  # `review` names what is wrong
    if waiting is None:
        return None
    return step("owner", "decisions", "Answer " + ", ".join(waiting) + ": accept the recommended set in one answer, or "
                "change any line. The planner then records the answers (plan/adr/ and plan/planning.json).\n"
                + "\n".join(lines))


def design_step(runner):
    from .design import (
        chosen_in,
        direction_folders,
        gates_apply,
        round_problems,
        sketch_round,
    )
    plan = runner.root / "plan"
    visual = gates_apply(plan)
    if not visual and data_file(plan / "contract.json").get("design_required") is not True:
        return None
    note = command(runner, "draft-design", '--task "..."')
    if sketch_round(plan) if visual else not (plan / "design.json").is_file():
        if memory(runner).get("designed") == drafts(runner):
            return step("planner", "design-note", "The designer's round left no design. Write what it needs as the note "
                        "for another round.", note)
        return step("vesper", "draft-design", "The designer draws the first sketches (draft-design).")
    if not chosen_in(plan):
        files = inventory(plan)
        renders = sorted(f"plan/{name}" for name in files if name.startswith("design/directions/") and name.endswith(".png"))
        names = direction_folders(files) or [item["name"] for item in items(data_file(plan / "design.json").get("directions"))
                                             if isinstance(item.get("name"), str) and item["name"].strip()]
        if not names:
            return step("planner", "design-note", "plan/design.json names no direction to pick. Correct it, or write the "
                        "note for the designer's next round.", note)
        return step("owner", "pick-design", "Pick a design direction: " + ", ".join(names)
                    + ". The planner then gives the designer the pick as the note for the next round."
                    + ("\nRenders: " + ", ".join(renders) if renders else ""),
                    command(runner, "draft-design", '--task "The owner picked NAME: ..."'))
    problems = round_problems(plan, False)
    if problems:
        return step("planner", "design-note", "The chosen design is not finished. Write the note for the designer's next "
                    "round. Missing or wrong:\n" + "\n".join(f"- {item}" for item in problems), note)
    return None


def check_gaps(runner):
    """What the draft's checks still lack: a requirement or job with none, a check nobody defined, a
    missing script, or a design gate a frontend job takes."""
    from .design import COMPONENTS_JOB, gates_apply, job_gates
    contract = data_file(runner.root / "plan" / "contract.json")
    known = {item.get("id"): item for item in items(contract.get("checks"))}
    gaps = [] if known else ["the contract lists no checks"]
    jobs = items(contract.get("jobs"))
    for item in items(contract.get("requirements")) + jobs:
        used = item.get("checks") if isinstance(item.get("checks"), list) else []
        if not used:
            gaps.append(f"{item.get('id')} has no check")
        gaps += [f"{item.get('id')} names {name}, which is not defined" for name in used if name not in known]
    gaps += [f"{name}'s script checks/{item['script']} is missing" for name, item in known.items()
             if isinstance(item.get("script"), str) and not (runner.root / "checks" / item["script"]).is_file()]
    if gates_apply(runner.root / "plan"):
        frontend = [job for job in jobs if job.get("role") == "frontend"]
        pages = any(job.get("id") != COMPONENTS_JOB for job in frontend)
        gaps += [f"{job.get('id')} lacks the design gate {gate}" for job in frontend for gate in job_gates(job, pages)
                 if gate not in (job.get("checks") or [])]
    return gaps


def checks_step(runner):
    try:
        gaps = check_gaps(runner)
    except TypeError:
        return None  # an ID or a check list of the wrong shape: `review` names what is wrong with it
    if not gaps:
        return None
    if memory(runner).get("checked") == drafts(runner):
        return step("planner", "checks", "QA's round ran on this plan and the checks are still not complete: revise the "
                    "plan, or give QA a note for another round.\n" + "\n".join(f"- {gap}" for gap in gaps),
                    command(runner, "draft-checks", '--task "..."'))
    return step("vesper", "draft-checks", "QA writes the plan's checks (draft-checks): " + "; ".join(gaps) + ".")


def review_step(runner):
    """The plan is written: review, proof, critique, the critique's blockers, the owner's approval."""
    from .decisions import plan_findings, undecided_plan_blockers
    from .qa import approval_proof, current_proof, packet_digest, variants
    try:
        contract, bundle = review_bundle(runner.root, include_critique=False)
    except UNREADABLE as exc:
        reason = str(exc) or type(exc).__name__
        return step("planner", "revise-plan", f"Revise the plan: {reason}",
                    *([command(runner, "estimate")] if "estimate" in reason else []))
    packet = packet_digest(bundle)
    if memory(runner).get("reviewed") != packet:
        return step("vesper", "review", "Check the whole plan (review).")
    depth = bundle.get("planning", {}).get("depth")
    critiqued = depth in ("full", "focused")
    if critiqued or any(item["id"] == "DESIGN_ANTIPATTERNS" for item in contract["checks"]):
        try:
            proof = current_proof(runner, bundle)
        except UNREADABLE:
            proof = None  # its evidence changed: prove again
        if proof is None:
            try:
                variants(contract, bundle["checks"])
            except BuilderError as exc:  # prove-checks would refuse it every time
                return step("planner", "revise-checks", f"Revise the checks: {exc}",
                            command(runner, "draft-checks", '--task "..."'))
            return step("vesper", "prove-checks", "Prove each check fails against its broken variant (prove-checks).")
        try:
            approval_proof(runner, bundle)
        except BuilderError as exc:
            return step("planner", "revise-checks", f"Revise the checks or the screens: {exc}",
                        command(runner, "draft-checks", '--task "..."'))
    if critiqued:
        try:
            _, bundle = review_bundle(runner.root)
        except UNREADABLE:
            pass  # a receipt that cannot be used: the plan needs a critique again
        critique = bundle.get("plan_critique")
        if critique is None:
            spent = data_file(runner.control / "plan-critique-attempts.json").get(packet, 0)
            if isinstance(spent, int) and spent >= CRITIQUES:
                return step("planner", "critique-spent", f"This plan has used its {CRITIQUES} critiques without a usable "
                            "report. Tell the owner why they failed. Revise the plan: a changed plan gets its own "
                            f"{CRITIQUES} critiques.")
            return step("vesper", "review-plan", "An independent reviewer critiques the plan (review-plan).")
        if undecided_plan_blockers(runner.root, critique):
            return blockers_step(runner, plan_findings(runner.root, critique))
    digest = fingerprint(bundle)
    if "repair" in bundle:
        return step("owner", "approve", "Read the repair's plan, then approve and run it; you confirm the approval and "
                    "the commit.", command(runner, "review"), command(runner, f"repair-run --digest {digest} --commit"))
    return step("owner", "approve", "Read the plan sheet, then approve this exact plan; you confirm it yourself.",
                command(runner, "review"), command(runner, f"approve --digest {digest}"))


def blockers_step(runner, findings):
    from .decisions import confirmed
    lines, commands = [], []
    sent_back = any(item["status"] == "fix" for _, item in findings)
    for finding, item in findings:
        if item["status"] == "fix" or (finding["severity"] == "blocking"
                                       and not confirmed(runner.root, item, item.get("decision"))):
            lines.append(f"- {item['id']} ({finding['path']}): {finding['recommendation']}")
            if not sent_back:
                commands += [command(runner, f"decide {item['id']} --fix"),
                             command(runner, f"decide {item['id']} --accept-risk --reason \"...\"")]
    say = ("Revise the plan for the findings the owner sent back; review-plan then runs on the new plan."
           if sent_back else
           "The critique blocks this plan. Two ways on: the planner revises the plan (the next continue then has it "
           "critiqued again), or the owner decides a blocker with one of the commands below.")
    return step("planner", "revise-for-critique", say + "\n" + "\n".join(lines), *commands)


def approved_step(runner, to):
    status = runner.status()
    phase = status["status"]
    if phase == "awaiting_decision":
        waiting = status["awaiting_decision"]
        backlog = {item["id"]: item for item in status["backlog"]}
        lines = [f"- {name} ({backlog[name].get('path')}): {backlog[name].get('recommendation')}" for name in waiting
                 if name in backlog]
        return step("owner", "decide", "Decide " + ", ".join(waiting) + ".\n" + "\n".join(lines),
                    *(command(runner, f"decide {name} {choice}") for name in waiting
                      for choice in ("--fix", '--accept-risk --reason "..."')))
    if phase == "blocked":
        return step("owner", "retry", f"Job {status['next_job']} has used its attempts: grant another, or start a new "
                    "run with a changed plan.", command(runner, 'retry --reason "..."'))
    if phase == "complete":
        return delivery_step(runner, to)
    attempt = status["active"] or {}
    manual = attempt.get("provider") == "manual" and "adapter" not in attempt
    if phase == "active" and manual:
        return step("assistant", "submit", f"Finish job {attempt['job']} in {runner.attempt_dir(attempt) / 'workspace'}, "
                    "then submit it.", command(runner, f"submit {attempt['id']}"),
                    command(runner, f"abandon {attempt['id']}"))
    if phase == "awaiting_review":
        if explorable(runner, attempt):
            return step("vesper", "explore", f"QA explores job {attempt['job']}'s candidate before its review (explore).")
        if manual:
            return step("vesper", "review-candidate", f"An independent reviewer reviews job {attempt['job']}'s candidate "
                        "(review-candidate).")
    if phase == "paused_for_limits":
        until = status["pause"].get("resets_at_local")
        return step("vesper", "run", f"Resume job {attempt['job']}'s kept call (run); the plan limit resets "
                    + (f"{until} (local time)." if until else "at an unknown time: record a plan reading once it has."))
    return step("vesper", "run", "Run the approved jobs (run).")


def explorable(runner, attempt):
    from .exploratory import why_not
    failed = any(str(item).startswith("The exploratory session did not finish") for item in attempt.get("warnings", []))
    if failed or attempt.get("exploratory") or "verdict" in attempt["review"] or attempt["id"] == memory(runner).get("explored"):
        return False
    state = runner.state()
    job = next(item for item in runner.frozen_contract(state)["jobs"] if item["id"] == attempt["job"])
    return why_not(state["bundle"], job) is None


def delivery_step(runner, to):
    state = runner.state()
    meta = (state["bundle"].get("intake") or {}).get("repository")
    if meta:
        found = patch_step(runner, state, meta)
        if to is not None:
            found["say"] += " --to is for a new app; a repository gets the patch instead."
        return found
    made = [item["destination"] for item in items(memory(runner).get("exports"))
            if item.get("snapshot") == state["snapshot_id"] and Path(item.get("destination", "")).is_dir()]
    if to is None and made:
        return step("nobody", "done", f"The run is complete and exported to {made[-1]}.")
    if to is None:
        return step("owner", "export", "The run is complete. Say where to export it.", command(runner, "continue --to DIR"))
    if str(Path(to).resolve()) in made:
        return step("nobody", "done", f"The run is complete and already exported to {to}.")
    return step("vesper", "export", f"Export the finished app to {to} (export).")


def patch_step(runner, state, meta):
    from .approvals import records, repository_store
    from .git_bridge import change
    try:
        _, review = change(runner, state, meta)
    except BuilderError as exc:
        if "no Git file changes" not in str(exc):
            raise
        return step("nobody", "done", f"The run is complete and changed no file of {meta['path']}.")
    repair = "repair" in state["bundle"]
    action, name = ("commit-repair", "repair-commit") if repair else ("apply-patch", "apply")
    if any(item.get("action") == action and item.get("subject") == str(Path(meta["path"]))
           and item.get("digest") == review["digest"] for item in records(repository_store())):
        return step("nobody", "done", f"The run is complete and its patch is {'committed' if repair else 'applied'}.")
    return step("owner", name, f"The run is complete. Read its patch, then {'commit' if repair else 'apply'} it to "
                f"{meta['path']}; you confirm it yourself."
                + ("" if repair else " If you applied it by hand, nothing is left."), command(runner, "patch"),
                command(runner, f"{name} --digest {review['digest']}"))


# Doing Vesper's own steps --------------------------------------------------------------------------

def advance(runner, selection, boundary, *, to=None, ignore_limits=False, review_timeout=None, review_max_turns=None):
    """Do the next step when it is Vesper's, under the runner's lock. ``boundary`` gives (launcher,
    trust_host) and is asked only when a step needs one. Returns ``did`` (one line, None when nothing was
    done), ``next``, the reserve guard's ``limit_notes`` when it gave any (each limit the step may cross) and,
    when a plan limit stopped the step, ``paused``."""
    from .pause import LimitReached
    found = next_step(runner, to)
    if found["whose"] != "vesper":
        return {"did": None, "next": found}
    options = {"ignore_limits": ignore_limits, "limits": {key: value for key, value in (
        ("review_timeout", review_timeout), ("review_max_turns", review_max_turns)) if value is not None}}
    try:
        done = DO[found["step"]](runner, selection, boundary, to=to, **options)
    except LimitReached as exc:
        return {"did": f"{found['step']} paused: {exc}", "next": next_step(runner, to), "paused": exc.pause}
    return {**(done if isinstance(done, dict) else {"did": done}), "next": next_step(runner, to)}


def noted(did, notes, **more):
    """A step's line with the reserve guard's notes on it."""
    return {"did": did, **({"limit_notes": list(notes)} if notes else {}), **more}


def writer(runner, role, brain, boundary, call, ignore_limits, **extra):
    """A designer's or QA round: a kept one with the options it started with, else a new one, which keeps
    the known-good tree but never an earlier round's note."""
    from .pause import LimitReached
    name, timeout = ROUNDS[role]
    options = round_options(runner, role)
    record = kept_record(runner, role)
    fixing, kept = record.get("reason") == "checks", record.get("inputs")
    try:
        resumed = isinstance(kept, str) and kept == round_inputs(runner, role, options)
    except (BuilderError, OSError):
        resumed = False
    good = options.get("known_good")
    options = {"task": options.get("task") if resumed else None, "timeout": options.get("timeout") or timeout,
               "known_good": good if good and Path(good).is_dir() else None}
    launcher, trust_host = boundary()
    given = options if role == "qa" else {key: options[key] for key in ("task", "timeout")}
    try:
        with round_started(runner, role, **options):
            result = call(runner, brain, launcher, trust_host, ignore_limits=ignore_limits, **given, **extra)
    except LimitReached:
        raise
    except BuilderError:
        # Resumed for its problems once, and kept anew (so the call did run): the next one is the planner's.
        if resumed and fixing and kept_record(runner, role) != record:
            remember(runner, refused=[role, kept])
        raise
    remember(runner, **{"designed" if role == "designer" else "checked": drafts(runner)})
    changed = result["changed"]
    did = f"changed {len(changed)} file{'' if len(changed) == 1 else 's'} ({', '.join(changed[:4])}" if changed else "changed nothing"
    did += (", ..." if len(changed) > 4 else "") + (")" if changed else "")
    if result.get("refused"):
        did += f"; refused {', '.join(result['refused'])}, kept in {result['refused_kept']}"
    return noted(f"{name}{' (resumed)' if resumed else ''}: {did}", result.get("limit_notes"))


def do_design(runner, selection, boundary, *, ignore_limits, **_):
    from . import design
    from .brains.mcp import servers_for
    return writer(runner, "designer", selection.worker("designer"), boundary, design.draft_design, ignore_limits,
                  servers=servers_for("designer", selection.values()))


def do_checks(runner, selection, boundary, *, ignore_limits, **_):
    from . import qa
    return writer(runner, "qa", selection.worker("qa"), boundary, qa.draft_checks, ignore_limits)


def do_review(runner, selection, boundary, **_):
    from .planning import hosting_warnings
    from .qa import packet_digest
    # Without the critique's receipt, which may be one that cannot be used and is critiqued again below.
    contract, bundle = review_bundle(runner.root, include_critique=False)
    warnings = hosting_warnings(bundle["planning"]["manifest"]) if "planning" in bundle else []
    warnings += runner.ci_review(contract, bundle)
    remember(runner, reviewed=packet_digest(bundle))
    return (f"Reviewed the plan: {len(contract['requirements'])} requirements, {len(contract['jobs'])} jobs, "
            f"{bundle.get('planning', {}).get('depth', 'no')} depth" + "".join(f"; {item}" for item in warnings))


def do_prove(runner, selection, boundary, **_):
    good = round_options(runner, "qa").get("known_good")
    against = good if good and Path(good).is_dir() else None
    record = runner.prove_checks(against=against, launcher=boundary()[0])
    proven = sum(item["outcome"] == "proven" for item in record["checks"])
    return (f"prove-checks: {'passed' if record['passed'] else 'did not pass'}, {proven} of {len(record['checks'])} checks "
            f"proven to fail against {against or 'the seed'}")


def do_critique(runner, selection, boundary, *, ignore_limits, limits, **_):
    from . import planning
    # The reviewer's brain, else the engineers', as `run` and the estimate choose it.
    brain = selection.reviewer(lambda: selection.worker("frontend"))
    launcher, trust_host = boundary()
    result = planning.review_plan(runner, brain=brain, launcher=launcher, trust_host=trust_host,
                                  ignore_limits=ignore_limits, **limits)
    findings = result["report"]["findings"]
    blocking = sum(item["severity"] == "blocking" for item in findings)
    return noted(f"review-plan: {result['report']['verdict']}, {blocking} blocking of {len(findings)} findings",
                 result.get("limit_notes"))


def do_run(runner, selection, boundary, *, ignore_limits, limits, **_):
    launcher, trust_host = boundary()
    result = runner.run(selection, launcher, trust_host=trust_host, explore=True, ignore_limits=ignore_limits, **limits)
    done = ", ".join(result.get("completed") or []) or "none yet"
    if result["status"] == "paused_for_limits":
        pause = result["pause"]
        why = pause.get("message") or (f"the {pause['account']} {pause['limit']} usage would reach {pause['projected']}% "
                                       f"(limit {pause['threshold']}% with your reserve); {pause['resume']}")
        return noted(f"run paused (jobs done: {done}): {why}", result.get("limit_notes"), paused=pause)
    learn(runner, result)
    return noted(f"run: {result['status']} (jobs done: {done})", result.get("limit_notes"))


def do_explore(runner, selection, boundary, *, ignore_limits, **_):
    from .pause import guard
    brain = selection.worker("qa")
    launcher, trust_host = boundary()
    notes = guard(brain, "worker", "explore", f"The exploratory session (brain {brain.name})",
                  ignore_limits=ignore_limits)
    state = runner.state()
    attempt = state["active"]
    before = len(attempt.get("exploratory") or [])
    runner.explore_candidate(state, brain, launcher, trust_host)  # a failed session is a warning on the attempt
    remember(runner, explored=attempt["id"])
    sessions = runner.state()["active"].get("exploratory") or []
    if len(sessions) == before:
        return noted(f"explore: job {attempt['job']}'s session did not finish; its review goes on", notes)
    return noted(f"explore: job {attempt['job']}'s candidate, {len(sessions[-1]['findings'])} findings", notes)


def do_review_candidate(runner, selection, boundary, *, limits, **_):
    state = runner.state()
    job = next(item for item in runner.frozen_contract(state)["jobs"] if item["id"] == state["active"]["job"])
    brain = selection.reviewer(lambda: selection.worker(job["role"]))
    launcher, trust_host = boundary()
    result = runner.review_candidate(brain=brain, launcher=launcher, trust_host=trust_host,
                                     designer=lambda: selection.designer(lambda: brain), **limits)
    learn(runner, runner.status())
    return f"review-candidate: job {result['job']} {result['outcome']}"


def do_export(runner, selection, boundary, *, to, **_):
    result = runner.export(Path(to).resolve())
    remember_export(runner, result)
    return f"export: {result['destination']}"


def learn(runner, status):
    """A finished run's learning record, as `run` and `review-candidate` keep it (once per approval)."""
    from .learning import record
    if status["status"] != "complete" or "intake" not in runner.state()["bundle"]:
        return
    try:
        record(runner)
    except (BuilderError, OSError, ValueError) as exc:
        print(f"vesper: change verified, but learning could not be recorded: {exc}", file=sys.stderr)


DO = {"draft-design": do_design, "draft-checks": do_checks, "review": do_review, "prove-checks": do_prove,
      "review-plan": do_critique, "run": do_run, "explore": do_explore, "review-candidate": do_review_candidate,
      "export": do_export}


def said(did, notes=()):
    """What `continue` did, one line per step, and the limits it may cross."""
    return "\n".join([f"Did: {line}" for line in did] + [f"Limit: {note}" for note in notes])


def render(did, found, notes=()):
    """What `continue` did and the next step with whose it is."""
    lines = [said(did, notes)] if did or notes else []
    lines.append(f"Next ({WHOSE[found['whose']]}): {found['say']}")
    return "\n".join([*lines, *("  " + line for line in found["commands"])])


__all__ = ["advance", "next_step", "remember_export", "remember_round", "render", "round_started", "said"]
