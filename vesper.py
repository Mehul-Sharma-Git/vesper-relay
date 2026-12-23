#!/usr/bin/env python3
"""Vesper Relay — turn a software request into a verified, reviewable change."""
import argparse
import json
import os
import shlex
import shutil
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

from build_local import (
    boundary_options,
    brain_options,
    chosen,
    initialize,
    resolve_boundary,
    review_limit_options,
)
from builder.brains import Selection, launch, reply_path
from builder.brains.mcp import servers_for
from builder.contracts import BuilderError, fingerprint, inventory, read_json, require
from builder.git_bridge import apply_change, change, repository, seed_repository
from builder.learning import (
    RULES,
    guidance,
    memory,
    promote,
    record,
    record_repair,
    state_home,
    summary,
)
from builder.maintenance import MAINTENANCE_GATE
from builder.pause import LimitReached
from builder.planning import PLAN_REVIEW_TIMEOUT
from builder.repair import (
    commit_repair,
    incident_report,
    repair_paths,
    reproduce,
    validate_failure_id,
)
from builder.repair import draft as draft_repair
from builder.runner import Runner, atomic_json, copy_tree
from builder.sandbox import BACKENDS
from builder.seeds import draft_decisions
from builder.seeds import manifest as seed_manifest
from builder.seeds import names as seed_names
from builder.seeds import place as place_seed
from builder.steps import round_started
from builder.team import catalog, profile, render

ROOT = Path(__file__).resolve().parent
CORE = {"init", "brief", "review", "approve", "prepare", "submit", "abandon", "retry",
        "status", "export", "run", "review-candidate", "estimate", "add-check", "decide", "prove-checks"}
MODES = ("build", "feature", "bug", "design", "frontend", "backend", "maintenance")
MARK = "Vesper Relay managed installation"


def install(target):
    home = Path.home()
    codex = home / ".agents" / "skills"
    claude = Path(os.environ.get("CLAUDE_CONFIG_DIR", home / ".claude")) / "skills"
    destinations = [path / "vesper-relay" / "SKILL.md" for name, path in (("codex", codex), ("claude", claude))
                    if target in {name, "both"}]
    entry = home / ".local" / "bin" / "vesper"
    source = (ROOT / "integrations" / "vesper-relay" / "SKILL.md").read_text()
    # The launcher finds a Python 3.11+ on its own; the one running now is tried first.
    shim = (f'#!/bin/sh\n# {MARK}\nif [ -z "${{VESPER_PYTHON:-}}" ]; then VESPER_PYTHON={shlex.quote(sys.executable)}; '
            f'export VESPER_PYTHON; fi\nexec /bin/sh {shlex.quote(str(ROOT / "bin" / "vesper"))} "$@"\n')
    payloads = {entry: shim, **dict.fromkeys(destinations, source)}
    for path in payloads:
        require(not path.is_symlink() and
                (not path.exists() or (path.is_file() and MARK in path.read_text())),
                f"Existing unmanaged path: {path}")
    for path, content in payloads.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if path == entry:
            path.write_text(content)
            path.chmod(0o755)
        else:
            path.write_text(content)
    return {"command": str(entry), "skills": [str(path) for path in destinations],
            "checkout": str(ROOT)}


def widths(value):
    """--widths 375,1280: whole pixel widths, checked while parsing."""
    try:
        return tuple(int(item) for item in value.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("takes comma-separated widths in px, for example 375,1280") from None


def themes(value):
    """--themes light,dark."""
    return tuple(item.strip() for item in value.split(","))


def start(args):
    home = state_home()
    mode = "maintenance" if args.command in {"maintain", "repair"} else args.mode
    seed = getattr(args, "seed", None)
    require(not seed or mode == "build", "--seed starts a build run only: vesper start --mode build --seed NAME")
    if seed:
        seed_manifest(seed)  # a broken seed is refused before any folder is made
    idea = (args.idea or "Investigate the repeated failure patterns and propose the smallest verified Vesper Relay improvement.").strip()
    require(idea, "Provide a specific request")
    meta = repository(ROOT if mode == "maintenance" else args.repo.resolve()) if mode != "build" else None
    require(not meta or Path(meta["path"]) != ROOT or mode == "maintenance",
            "Use vesper maintain for changes to the installed Vesper checkout")
    root = (args.project or home / "runs" / uuid4().hex).resolve()
    if meta:
        repo = Path(meta["path"])
        require(root != repo and repo not in root.parents, "Put run state outside the target checkout")
    if not args.project:
        home.mkdir(parents=True, mode=0o700, exist_ok=True)
        root.mkdir(parents=True, mode=0o700)
    initialize(root, idea)
    contract = {"team": 1, "title": "", "delivery": "", "requirements": [], "checks": [], "jobs": []}
    if seed:
        # P4-T8: the seed's files, and its build step and command gates for the planner to assign.
        manifest = place_seed(seed, root / "seed")
        contract.update(checks=manifest["checks"], build=manifest["build"])
        # P4-T14: the seed's choices are proposals, drafted as open decisions for the owner.
        draft = {"version": 2, "decisions": draft_decisions(manifest)}
        (root / "plan" / "planning.json").write_text(json.dumps(draft, indent=2) + "\n")
    (root / "plan" / "contract.json").write_text(json.dumps(contract, indent=2) + "\n")
    if meta:
        seed_repository(meta, root / "seed")
        (root / "plan" / "repository.json").write_text(json.dumps(meta, indent=2) + "\n")
    try:
        suggestions = guidance(mode)
    except BuilderError as exc:
        print(f"vesper: skipping unavailable learning history: {exc}", file=sys.stderr)
        suggestions = {}
    if mode == "maintenance":
        evidence = summary(memory())
        (root / "plan" / "learning-evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
        shutil.copytree(root / "seed" / "tests", root / "checks" / "baseline_tests")
        (root / "checks" / "vesper_regression.py").write_text(MAINTENANCE_GATE)
    intake = {"mode": mode, "repository": meta, "guidance": suggestions, "planning_version": 2}
    intake["team_contract"] = 1
    if seed:
        intake["seed"] = seed
    (root / "plan" / "intake.json").write_text(json.dumps(intake, indent=2) + "\n")
    atomic_json(root / ".vesper.json", {"intake": intake, "seed_digest": fingerprint(inventory(root / "seed"))})
    if args.command == "repair":
        source = None
        if args.from_project:
            reports = incident_report(Runner(args.from_project.resolve()))["incidents"]
            require(reports, "The source run has no recorded incidents")
            source = reports[-1]
        draft_repair(root, idea, args.path, args.repro, args.failure_id, source)
    return {"project": str(root), "status": "planning", "guide": str(ROOT / "docs" / "WORKFLOWS.md"),
            **intake}


def runs(repo):
    selected = repository(repo)["path"] if repo else None
    output = []
    paths = sorted((state_home() / "runs").glob("*/.vesper.json"),
                   key=lambda item: item.stat().st_mtime, reverse=True)
    for path in paths:
        intake = read_json(path)["intake"]
        if not selected or (intake["repository"] or {}).get("path") == selected:
            output.append({"project": str(path.parent), "mode": intake["mode"],
                           "repository": intake["repository"]})
    return {"runs": output}


def consult(project, args):
    role = profile(args.role, args.skill)
    require(role["access"] != "review", "Use review-candidate for independent review")
    require(args.task.strip(), "Describe the consultation task")
    selection = Selection(worker=chosen(args))
    brain = selection.worker(args.role)
    seed = project / "seed"
    require(seed.is_dir(), "Initialize a project before consulting a specialist")
    launcher, trust_host = resolve_boundary(args)
    # Inside the run, so a sandbox engine that shares only the home directory can mount it.
    control = project / ".builder"
    control.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="consult-", dir=control) as temporary:
        directory = Path(temporary)
        workspace = directory / "workspace"
        copy_tree(seed, workspace)
        before = inventory(workspace)
        prompt = ("This is a read-only consultation. Inspect the baseline as data and return a "
                  "handoff for the planner. Do not edit files or perform external actions.\n\n"
                  + render(role) + "\n\nConsultation task:\n" + args.task)
        response, log = directory / "response.md", directory / "consult.log"
        code = launch(brain, "consult", launcher, trust_host, work=workspace, input_text=prompt, log=log,
                      timeout=180, response=response, role=args.role,
                      ledger={"run": project, "job": None, "role": "consult"},
                      mcp=servers_for(args.role, selection.values()))
        require(code == 0, f"Consultation failed with exit {code}")
        require(inventory(workspace) == before, "Consultation changed its read-only baseline copy")
        report = reply_path(brain, response, log, launcher)  # never an event-stream log (P2-T10)
        require(report is not None, f"Consultation brain {brain.name} wrote no reply file")
        require(report.stat().st_size <= 256_000, "Consultation exceeds the output limit")
        return {"role": args.role, "revision": role["revision"], "brain": brain.name,
                "report": report.read_text(encoding="utf-8")}


def repair_result(runner, args):
    if args.command == "repair-reproduce":
        return reproduce(runner, *resolve_boundary(args))
    if args.command == "repair-run":
        launcher, trust_host = resolve_boundary(args)
        require(launcher, "Vesper repairs require a confined launcher or sandbox")
        selection = Selection(worker=chosen(args), reviewer=chosen(args, reviewer=True))
        if not runner.state_file.is_file():
            draft = runner.review()
            require(draft["digest"] == args.digest, "Repair plan digest changed")
            reproduce(runner, launcher, trust_host)
            runner.approve(args.digest)
        state = runner.state()
        require(state["digest"] == args.digest and "repair" in state["bundle"]
                and Path(state["bundle"]["intake"]["repository"]["path"]) == ROOT,
                "The approved repair digest or source repository changed")
        status = runner.run(selection, launcher, trust_host=trust_host)
        if status["status"] != "complete" or not args.commit:
            return status
        _, review = change(runner, runner.state(), state["bundle"]["intake"]["repository"])
        patch_digest = review["digest"]
    else:
        patch_digest = args.digest
    result = commit_repair(runner, ROOT, patch_digest)
    try:
        record_repair(runner.state()["approval_id"], result)
    except (BuilderError, OSError, ValueError) as exc:
        print(f"vesper: repair committed, but learning could not be recorded: {exc}", file=sys.stderr)
    return result


def smoke_command(args):
    """`vesper smoke STAGE | --all` (P5-T22): the stage's brain from the flag or [roles], readings
    asked of the owner around each smoke, the reserve from the config."""
    from builder import smoke
    from builder.brains import load_settings
    require((args.stage is None) == args.all, "Name one STAGE or pass --all")
    require(not (args.all and args.fixture), "--fixture names one stage's fixture; not with --all")
    settings = load_settings()
    flag = chosen(args)
    selection = Selection(worker=flag, reviewer=flag, settings=settings)

    def brain_for(stage):
        role = smoke.STAGES[stage]
        if role is None:
            return None  # export-ci runs no brain
        return selection.reviewer() if role == "reviewer" else selection.worker(role)

    launcher, trust_host = resolve_boundary(args)
    reserve = settings.get("limits.reserve_percent", 25)
    readings = None if args.no_readings else smoke.ask_reading
    if args.all:
        from builder.usage import entries
        found = smoke.fixtures()
        print(smoke.render_estimate(smoke.estimate(found, brain_for, entries())), file=sys.stderr)
        stages = list(dict.fromkeys(item["stage"] for item in found))
    else:
        stages = [args.stage]
    results = []
    for stage in stages:
        require(stage in smoke.STAGES, f"The {stage} smoke comes in {smoke.LATER.get(stage)}")
        smoke.select(stage, args.fixture)
        servers = servers_for("designer", settings) if stage == "design-round" else ()
        # A stage on an approved run (P5-T22b) gets the brains by role, as `run` does.
        on_run = stage in smoke.JOB_STAGES
        results.append(smoke.run(stage, args.fixture, brain=brain_for(stage), launcher=launcher,
                                 trust_host=trust_host, readings=readings, reserve=reserve,
                                 ignore_limits=args.ignore_limits, servers=servers,
                                 selection=selection if on_run else None))
    if not args.all:
        return results[0]
    return {"passed": all(item["passed"] for item in results), "smokes": results}


def wait_option(parser):
    parser.add_argument("--wait", action="store_true",
                        help="When a plan limit stops it, sleep until the reset (keeping the Mac awake) and resume "
                             "the kept work; with no reset time, wait for a fresh plan reading")


def ignore_limits_option(parser):
    parser.add_argument("--ignore-limits", action="store_true",
                        help="Start even where the reserve guard would pause it (each limit crossed is noted)")


def waited(call, args):
    """Run a planning command (P5-T9). With --wait, a call a plan limit stopped is resumed after the
    reset, as often as it takes, and the owner is told (a macOS notification) when it is done and the
    next step is theirs; without it, the pause reaches the caller."""
    from builder.pause import LimitReached, notify, wait_for
    from builder.process import kept_awake
    if not getattr(args, "wait", False):
        return call()
    with kept_awake():
        while True:
            try:
                result = call()
                break
            except LimitReached as exc:
                wait_for(exc.pause)
    notify(f"vesper {args.command} finished; the next step is yours" + (f": {result['next']}" if result.get("next") else ""))
    return result


def continue_command(args):
    """`vesper continue` (P5-T11): one step of Vesper's own, or whose step is next. With --wait a step a
    plan limit stopped is resumed after the reset, and the owner is told when the next step is theirs."""
    from contextlib import nullcontext
    from functools import cache

    from builder import pause, steps
    from builder.process import kept_awake
    require(args.project, "Pass --project PATH before the command")
    runner = Runner(args.project.resolve())
    boundary = cache(lambda: resolve_boundary(args))  # asked only by a step that needs a sandbox
    selection = Selection(worker=chosen(args), reviewer=chosen(args, reviewer=True))
    did, notes = [], []
    with runner.lock(), kept_awake() if args.wait else nullcontext():
        while True:
            try:
                result = steps.advance(runner, selection, boundary, to=args.to, ignore_limits=args.ignore_limits,
                                       review_timeout=args.review_timeout, review_max_turns=args.review_max_turns)
            except Exception:
                if did:  # with --wait: what earlier steps did is said even when a later one fails
                    print(steps.said(did, notes), file=sys.stderr)
                raise
            did += [result["did"]] if result["did"] else []
            notes += result.get("limit_notes", [])
            if not (args.wait and result.get("paused")):
                break
            pause.wait_for(result["paused"])
    if args.wait and result["next"]["whose"] == "owner":
        pause.notify("The next step is yours: " + result["next"]["say"])
    print(json.dumps({**result, "did": did, "limit_notes": notes}, indent=2, ensure_ascii=False) if args.json else
          steps.render(did, result["next"], notes))
    return 3 if result.get("paused") else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, help="Path to a Vesper run")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("install").add_argument("--for", dest="target", choices=("codex", "claude", "both"),
                                               default="both")
    intake = commands.add_parser("start")
    intake.add_argument("--mode", required=True, choices=MODES[:-1])
    intake.add_argument("--repo", type=Path, default=Path.cwd())
    intake.add_argument("--idea", required=True)
    intake.add_argument("--seed", choices=seed_names(),
                        help="Start a build from a starter project in seeds/ (with its build step and gates)")
    commands.add_parser("maintain").add_argument("--idea")
    repair = commands.add_parser("repair")
    repair.add_argument("--idea", required=True)
    repair.add_argument("--repro", required=True, type=Path)
    repair.add_argument("--failure-id", required=True)
    repair.add_argument("--path", required=True, action="append")
    repair.add_argument("--from-project", type=Path)
    plan_review = commands.add_parser("review-plan")
    choice = plan_review.add_mutually_exclusive_group()
    choice.add_argument("--report", type=Path)
    brain_options(plan_review, group=choice)
    plan_review.add_argument("--attest-independent", action="store_true")
    boundary_options(plan_review)
    review_limit_options(plan_review)
    plan_review.set_defaults(review_timeout=PLAN_REVIEW_TIMEOUT)
    wait_option(plan_review)
    ignore_limits_option(plan_review)
    drafting = commands.add_parser("draft-checks", help="QA writes the checks over a copy of plan/ and checks/")
    brain_options(drafting)
    boundary_options(drafting)
    drafting.add_argument("--timeout", type=int, default=600, metavar="SECONDS",
                          help="QA's wall-time limit, 1 to 1800 seconds (default %(default)s)")
    drafting.add_argument("--known-good", type=Path, metavar="PATH",
                          help="A known-good solution outside the run: QA sees it read-only and writes its "
                          "broken variants against it, for prove-checks --against PATH")
    drafting.add_argument("--task", help="The owner's note for this round (for example the planner's notes to QA)")
    wait_option(drafting)
    ignore_limits_option(drafting)
    designing = commands.add_parser("draft-design", help="The designer writes plan/design/ and plan/design.json "
                                    "over a copy of plan/, before approval")
    brain_options(designing)
    boundary_options(designing)
    designing.add_argument("--task", help="The owner's note for this round (for example the direction they picked)")
    designing.add_argument("--timeout", type=int, default=900, metavar="SECONDS",
                           help="The designer's wall-time limit, 1 to 1800 seconds (default %(default)s)")
    wait_option(designing)
    ignore_limits_option(designing)
    going = commands.add_parser("continue", help="Do the run's next safe step, or say whose step is next and what "
                                "to do (P5-T11); safe to run any number of times")
    going.add_argument("--to", type=Path, metavar="DIR", help="Where to export the finished app (only you choose it)")
    going.add_argument("--json", action="store_true", help="Print what was done and the next step as JSON for tools")
    brain_options(going, reviewer=True)
    boundary_options(going)
    review_limit_options(going)
    going.set_defaults(review_timeout=None, review_max_turns=None)  # each step's own default
    wait_option(going)
    ignore_limits_option(going)
    from builder.smoke import LATER, STAGES
    smoking = commands.add_parser("smoke", help="Run one stage of the process on a frozen fixture with the "
                                  "configured brain, and report pass or fail against its budget (P5-T22)")
    smoking.add_argument("stage", nargs="?", choices=(*STAGES, *LATER), metavar="STAGE",
                         help="One of: " + ", ".join(STAGES))
    smoking.add_argument("--fixture", metavar="NAME", help="The fixture's project, for example pocket-todo "
                         "(default: the stage's first fixture)")
    smoking.add_argument("--all", action="store_true", help="Run every stage once, after printing the estimate")
    brain_options(smoking)
    boundary_options(smoking)
    smoking.add_argument("--ignore-limits", action="store_true",
                         help="Start even where the reserve guard would refuse (each limit crossed is noted)")
    smoking.add_argument("--no-readings", action="store_true",
                         help="Do not ask for plan readings around the smoke (no calibration sample)")
    rendering = commands.add_parser("render", help="Screenshot a page or URL at each width and theme (PNGs)")
    rendering.add_argument("target", metavar="PATH_OR_URL", help="An .html file, a folder with index.html, "
                           "or an http(s) URL")
    rendering.add_argument("--widths", type=widths, default=(375, 1280), help="Viewport widths in px (default 375,1280)")
    rendering.add_argument("--themes", type=themes, default=("light", "dark"),
                           help="Colour schemes: light, dark or both (default light,dark)")
    rendering.add_argument("--out", type=Path, required=True, help="Folder for the PNGs")
    render_boundary = rendering.add_mutually_exclusive_group()
    render_boundary.add_argument("--sandbox", choices=BACKENDS,
                                 help="Sandbox backend (default: sandbox.backend in the config)")
    render_boundary.add_argument("--trust-host", action="store_true",
                                 help="Render with this machine's python3 and Playwright (the same as --sandbox none)")
    exploring = commands.add_parser("explore", help="QA explores a frontend job's tested candidate "
                                    "(focused and full depth) and reports bugs with repro steps")
    brain_options(exploring)
    boundary_options(exploring)
    exploring.add_argument("--timeout", type=int, default=600, metavar="SECONDS",
                           help="QA's wall-time limit, 1 to 1800 seconds (default %(default)s)")
    wait_option(exploring)
    ignore_limits_option(exploring)
    spiking = commands.add_parser("spike", help="A time-boxed throwaway prototype that answers one question for "
                                  "the plan; runs only after you confirm its plan-limit estimate (P4-T7)")
    spiking.add_argument("--question", required=True, help="The one question the spike answers")
    brain_options(spiking)
    boundary_options(spiking)
    spiking.add_argument("--timeout", type=int, default=900, metavar="SECONDS",
                         help="The time box, 1 to 1800 seconds (default %(default)s)")
    ignore_limits_option(spiking)
    commands.add_parser("incidents")
    boundary_options(commands.add_parser("repair-reproduce"))
    commands.add_parser("repair-commit").add_argument("--digest", required=True)
    repair_run = commands.add_parser("repair-run")
    repair_run.add_argument("--digest", required=True)
    brain_options(repair_run, reviewer=True)
    repair_run.add_argument("--commit", action="store_true", help="Commit the reviewed result to a local repair branch")
    boundary_options(repair_run)
    roles = commands.add_parser("roles")
    roles.add_argument("--role", choices=tuple(catalog()))
    roles.add_argument("--skill", action="append", default=[])
    advice = commands.add_parser("consult")
    advice.add_argument("--role", choices=tuple(role for role, config in catalog().items()
                                              if config["access"] != "review"), required=True)
    advice.add_argument("--skill", action="append", default=[])
    advice.add_argument("--task", required=True)
    brain_options(advice)
    boundary_options(advice)
    kb = commands.add_parser("kb", help="Search the roles' knowledge packs").add_subparsers(dest="action",
                                                                                         required=True)
    found = kb.add_parser("search", help="Print the best passages of a role's pack, with file and heading")
    found.add_argument("--role", choices=tuple(catalog()), required=True)
    found.add_argument("--limit", type=int, default=5)
    found.add_argument("query")
    commands.add_parser("learn").add_argument("--promote", choices=tuple(RULES))
    commands.add_parser("review-change")
    commands.add_parser("patch")
    commands.add_parser("apply").add_argument("--digest", required=True)
    settings = commands.add_parser("config").add_subparsers(dest="action", required=True)
    shown = settings.add_parser("show", help="Print every effective config value and its source")
    shown.add_argument("--config", type=Path, help="Personal config file (default: VESPER_CONFIG, "
                       "then ~/.config/vesper/config.toml)")
    shown.add_argument("--repo", type=Path, help="Repository whose vesper.toml applies (default: .)")
    shown.add_argument("--set", dest="flags", action="append", default=[], metavar="KEY=VALUE",
                       help="Override one key, as a command flag would")
    sandbox = commands.add_parser("sandbox", help="Build or test the sandbox image").add_subparsers(
        dest="action", required=True)
    built = sandbox.add_parser("build", help="Build the sandbox image for this machine")
    built.add_argument("--backend", choices=("docker", "podman"),
                       help="Container engine (default: sandbox.backend in the config)")
    built.add_argument("--platform", help="Target platform, for example linux/amd64")
    tested = sandbox.add_parser("selftest", help="Try to escape from every operation; all attempts must fail")
    tested.add_argument("--backend", choices=("docker", "podman"),
                        help="Container engine (default: sandbox.backend in the config)")
    wizard = commands.add_parser("setup", help="Interactive first-run setup: brains, sandbox, logins, reserve")
    wizard.add_argument("--config", type=Path, help="Personal config file to write (default: VESPER_CONFIG, "
                        "then ~/.config/vesper/config.toml)")
    wizard.add_argument("--no-call", action="store_true", help="Skip the closing doctor's dry call to each brain")
    checkup = commands.add_parser("doctor", help="Check Python, config, sandbox, image, brain CLIs, flags and logins")
    checkup.add_argument("--config", type=Path, help="Personal config file (default: VESPER_CONFIG, "
                         "then ~/.config/vesper/config.toml)")
    checkup.add_argument("--no-call", action="store_true", help="Skip the tiny dry call to each brain")
    checkup.add_argument("--json", action="store_true", help="Print the report as JSON")
    usage_command = commands.add_parser("usage", help="Plan usage readings for estimates").add_subparsers(
        dest="action", required=True)
    reading = usage_command.add_parser("record", help="Log observed plan usage %% (calibrates estimates)")
    reading.add_argument("--account", required=True, help="claude, chatgpt or gemini")
    reading.add_argument("--session", required=True, type=float, help="Current session usage %%")
    reading.add_argument("--week", required=True, type=float, help="Current weekly usage %%")
    marked = reading.add_mutually_exclusive_group()
    marked.add_argument("--before", type=Path, metavar="RUN",
                        help="Taken right before a review-plan or run on RUN, the assistant otherwise idle")
    marked.add_argument("--after", type=Path, metavar="RUN",
                        help="Taken right after that review-plan or run on RUN")
    usage_command.add_parser("check", help="Compare a run's usage after approval with its approved estimate "
                                           "(needs --project)")
    commands.add_parser("root")
    commands.add_parser("runs").add_argument("--repo", type=Path)
    for name in sorted(CORE):
        commands.add_parser(name, add_help=False)
    args, extra = parser.parse_known_args()
    try:
        if args.command in CORE:
            require(args.project, "Pass --project PATH before the command")
            # Preserve the core parser, help, and process signal ownership.
            argv = [sys.executable, "-B", str(ROOT / "build_local.py"),
                    "--project", str(args.project), args.command, *extra]
            os.execv(sys.executable, argv)
        require(not extra, "Unexpected arguments: " + " ".join(extra))
        if args.command == "install":
            result = install(args.target)
        elif args.command in {"start", "maintain", "repair"}:
            if args.command == "repair":
                repair_paths(args.path)
                validate_failure_id(args.failure_id)
                require(args.repro.is_file() and args.repro.stat().st_size <= 128_000,
                        "Supply a small, trusted Python reproducer")
            result = start(args)
        elif args.command == "roles":
            require(args.role or not args.skill, "Select a role before selecting a skill")
            result = profile(args.role, args.skill) if args.role else {"roles": catalog()}
        elif args.command == "kb":
            from builder.knowledge import pack, search
            require(1 <= args.limit <= 50, "--limit must be 1 to 50")
            result = {"role": args.role, "query": args.query,
                      "passages": search(pack(args.role), args.query, args.limit)}
        elif args.command == "consult":
            require(args.project, "Pass --project PATH before the command")
            result = consult(args.project.resolve(), args)
        elif args.command == "review-plan":
            from builder.planning import review_plan
            require(args.project, "Pass --project PATH before the command")
            runner = Runner(args.project.resolve())
            with runner.lock():
                if args.report:
                    require(not args.report.is_symlink() and args.report.stat().st_size <= 256_000,
                            "Invalid plan review report")
                brain = None if args.report else Selection(reviewer=chosen(args)).reviewer()
                launcher, trust_host = (None, False) if args.report else resolve_boundary(args)
                result = waited(lambda: review_plan(
                    runner, report=read_json(args.report) if args.report else None,
                    external_attested=args.attest_independent, brain=brain, launcher=launcher, trust_host=trust_host,
                    review_timeout=args.review_timeout, review_max_turns=args.review_max_turns,
                    ignore_limits=args.ignore_limits), args)
        elif args.command == "draft-checks":
            from builder.qa import draft_checks
            require(args.project, "Pass --project PATH before the command")
            runner = Runner(args.project.resolve())
            with runner.lock():
                brain = Selection(worker=chosen(args)).worker("qa")
                launcher, trust_host = resolve_boundary(args)
                with round_started(runner, "qa", task=args.task, timeout=args.timeout, known_good=args.known_good):
                    result = waited(lambda: draft_checks(runner, brain, launcher, trust_host, timeout=args.timeout,
                                                         known_good=args.known_good, task=args.task,
                                                         ignore_limits=args.ignore_limits), args)
        elif args.command == "draft-design":
            from builder.design import draft_design
            require(args.project, "Pass --project PATH before the command")
            runner = Runner(args.project.resolve())
            with runner.lock():
                selection = Selection(worker=chosen(args))
                brain = selection.worker("designer")
                launcher, trust_host = resolve_boundary(args)
                with round_started(runner, "designer", task=args.task, timeout=args.timeout):
                    result = waited(lambda: draft_design(runner, brain, launcher, trust_host, timeout=args.timeout,
                                                         task=args.task,
                                                         servers=servers_for("designer", selection.values()),
                                                         ignore_limits=args.ignore_limits), args)
        elif args.command == "continue":
            return continue_command(args)
        elif args.command == "smoke":
            result = smoke_command(args)
            print(json.dumps(result, indent=2))
            return 0 if result["passed"] else 1
        elif args.command == "render":
            from builder.design import render as render_page
            from builder.sandbox import Sandbox
            args.launcher = None
            launcher, _ = resolve_boundary(args)
            require(launcher is None or isinstance(launcher, Sandbox), "Render runs in a sandbox backend or on this machine")
            result = render_page(args.target, args.widths, args.themes, args.out, sandbox=launcher)
        elif args.command == "explore":
            from builder.exploratory import explore
            require(args.project, "Pass --project PATH before the command")
            runner = Runner(args.project.resolve())
            with runner.lock():
                brain = Selection(worker=chosen(args)).worker("qa")
                launcher, trust_host = resolve_boundary(args)
                result = waited(lambda: explore(runner, brain, launcher, trust_host, timeout=args.timeout,
                                                ignore_limits=args.ignore_limits), args)
        elif args.command == "spike":
            from builder.spike import spike
            require(args.project, "Pass --project PATH before the command")
            runner = Runner(args.project.resolve())
            with runner.lock():
                brain = Selection(worker=chosen(args)).worker("technical-lead")
                launcher, trust_host = resolve_boundary(args)
                result = spike(runner, brain, launcher, trust_host, question=args.question, timeout=args.timeout,
                               ignore_limits=args.ignore_limits)
        elif args.command == "incidents":
            require(args.project, "Pass --project PATH before the command")
            result = incident_report(Runner(args.project.resolve()))
        elif args.command in {"repair-reproduce", "repair-run", "repair-commit"}:
            require(args.project, "Pass --project PATH before the command")
            runner = Runner(args.project.resolve())
            with runner.lock():
                result = repair_result(runner, args)
        elif args.command == "config":
            from builder.config import show
            result = show(args.config, args.repo, args.flags)
        elif args.command == "doctor":
            from builder.doctor import doctor, render
            report = doctor(config=args.config, call=not args.no_call)
            print(json.dumps(report, indent=2) if args.json else render(report))
            return int(report["status"] != "ok")
        elif args.command == "setup":
            import getpass

            from builder.wizard import setup

            def hidden(prompt):
                return getpass.getpass(prompt) if sys.stdin.isatty() else input(prompt)
            try:
                return setup(ask=input, say=print, hidden=hidden, config=args.config, call=not args.no_call)
            except EOFError:
                print("\nvesper: setup stopped: it needs answers on standard input (run it in a terminal)",
                      file=sys.stderr)
                return 2
            except KeyboardInterrupt:
                print("\nvesper: setup cancelled; nothing after the last step was changed", file=sys.stderr)
                return 130
        elif args.command == "sandbox":
            from builder.brains import load_settings
            from builder.sandbox import backend, selftest
            name = args.backend or load_settings()["sandbox.backend"]
            require(name != "none", "sandbox.backend is none: pass --backend docker or --backend podman")
            if args.action == "selftest":
                return selftest.run(name)
            engine = backend(name)
            code = engine.build(args.platform)
            result = {"backend": name, "image": engine.tag(), "exit_code": code}
            if code:
                print(json.dumps(result, indent=2))
                return 1
        elif args.command == "usage" and args.action == "check":
            from builder.usage import check_run, entries
            require(args.project, "Pass --project PATH before the command")
            runner = Runner(args.project.resolve())
            require((runner.root / "plan").is_dir(), f"{runner.root} is not a Vesper run folder")
            state = runner.state() if runner.state_file.exists() else None
            result = check_run(runner.root, state, entries())
        elif args.command == "usage":
            from builder.usage import record_reading
            number = lambda value: int(value) if float(value).is_integer() else value
            result = record_reading(args.account, number(args.session), number(args.week),
                                    before=args.before, after=args.after)
        elif args.command == "root":
            result = {"checkout": str(ROOT)}
        elif args.command == "runs":
            result = runs(args.repo)
        elif args.command == "learn":
            if args.promote:
                require(not args.project, "Promote from the global learning summary")
                result = promote(args.promote)
            elif args.project:
                runner = Runner(args.project.resolve())
                with runner.lock():
                    result = record(runner)
            else:
                result = summary(memory())
        else:
            require(args.project, "Pass --project PATH before the command")
            runner = Runner(args.project.resolve())
            with runner.lock():
                state = runner.state()
                runner.frozen_contract(state)
                intake = state["bundle"].get("intake", {})
                meta = intake.get("repository")
                require(meta, "This run has no managed Git repository baseline")
                if Path(meta["path"]) == ROOT:
                    require(intake["mode"] == "maintenance", "Use the maintenance workflow for Vesper")
                if args.command == "apply":
                    require("repair" not in state["bundle"], "Use repair-commit for reviewed Vesper repairs")
                    result = apply_change(runner, state, meta, args.digest)
                else:
                    patch, result = change(runner, state, meta)
                    if args.command == "patch":
                        sys.stdout.buffer.write(patch)
                        return 0
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return int(result.get("status") == "blocked")
    except LimitReached as exc:
        # P5-T9: a planning call stopped on a plan limit: a pause, with its work kept, never a failure.
        print(json.dumps({"status": "paused_for_limits", "pause": exc.pause}, indent=2, ensure_ascii=False))
        print(f"vesper: {exc}", file=sys.stderr)
        return 3
    except (BuilderError, OSError, UnicodeError, ValueError) as exc:
        print(f"vesper: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
