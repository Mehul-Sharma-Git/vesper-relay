"""`spike` (P4-T7): a time-boxed, throwaway prototype that answers one question for the plan.

The technical lead proposes a spike when a document cannot settle a question (will this library do
it, how fast is this query on SQLite). It starts only after the owner confirms its plan-limit
estimate on a plain-language sheet (a protected action, P2-T2); the AI cannot confirm it.

The tech lead's folder holds plan/ and seed/ (copies of the run's draft plan and starting code),
spike/ (the prototype: thrown away, never promoted) and report/ (where it writes spike.md). Only
the report and the brain's log are kept, under `.builder/spikes/<id>/`; nothing in the run's plan/
or seed/ changes, and nothing from the prototype ever reaches a snapshot or an export.
"""
import stat
import tempfile
from pathlib import Path
from uuid import uuid4

from .contracts import BuilderError, inventory, nonempty, require

TIMEOUT = 900
QUESTION_LIMIT = 2000
REPORT, LOG = "spike.md", "spike.log"
REPORT_LIMIT = 200_000
ANSWER_LIMIT = 4000

TASK = """You are running a spike: a time-boxed, throwaway prototype that answers one question
for the plan, so the options memo can cite evidence instead of a guess.

Question: {question}

Time box: {minutes}. Stop when you have an answer, or when the time is nearly up with what you
have so far.

Your folder holds plan/ and seed/ (copies of the draft plan and the starting code, for reading:
leave them as they are), spike/ (build and run your prototype here; it is thrown away and never
promoted into the product) and report/ (where you write). Change nothing outside spike/ and
report/.

Write report/{report}: the answer first (yes, no, or how much), then what you built and ran,
the numbers you measured and the commands that produced them, the limits of the test, and what
the answer means for the options memo. Label each claim [verified], [inferred] or [assumed].
"""


def minutes(seconds):
    return f"{max(1, round(seconds / 60))} min"


def spike_estimate(brain):
    """The plan-limit estimate of the spike's one call, as `vesper estimate` would print it."""
    from .brains import load_settings
    from .usage import entries, estimate, render
    reserve = load_settings().get("limits.reserve_percent", 25)
    result = estimate({"jobs": [{"role": "technical-lead", "max_attempts": 1}]}, {}, entries(),
                      brains=lambda role: brain, reserve=reserve)
    return render(result).replace("Estimate: 1 job,", "Estimate: 1 spike,", 1)


def spike_sheet(runner, brain, question, timeout, where, estimate, digest):
    from .approvals import Sheet, short_digest
    title = "Vesper Relay: run this spike"
    lines = [title, "", f"Question: {question}", f"Run: {runner.root}",
             f"Brain: {brain.name} ({brain.model or 'its default model'})", f"Time box: {minutes(timeout)}",
             f"Runs on: {where}", "", estimate, "",
             ("It builds a throwaway prototype in a copy of the plan and the seed. Only its report is kept "
              "(.builder/spikes/); the prototype is never promoted into the product."),
             "", f"Spike digest: {short_digest(digest)}"]
    short = "\n".join([title, f"Question: {question[:200]}", estimate.splitlines()[0], "",
                       f"Digest: {short_digest(digest)}", "Choose \"Show full sheet\" to read every field."]) + "\n"
    return Sheet("\n".join(lines) + "\n", short, [])


def kept_report(path):
    """The report's text, from a regular file within the size limit."""
    require(path.is_file() and not path.is_symlink() and stat.S_ISREG(path.lstat().st_mode),
            f"The spike wrote no report/{REPORT}; nothing from it was kept")
    require(path.stat().st_size <= REPORT_LIMIT, f"report/{REPORT} is over {REPORT_LIMIT // 1000} KB")
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeError as exc:
        raise BuilderError(f"report/{REPORT} is not UTF-8 text") from exc


def spike(runner, brain, launcher, trust_host, *, question, timeout=TIMEOUT, ignore_limits=False):
    """Run one spike after the owner confirms its estimate. Run under the runner's lock. The reserve
    guard checks it before the owner is asked (P5-T10; ``ignore_limits`` is the owner's override)."""
    from .approvals import confirm, keep, run_store, text_digest
    from .brains import launch
    from .knowledge import pack, where, write_tree
    from .qa import boundary
    from .runner import copy_file, copy_tree, read_tail
    from .sandbox import Sandbox
    from .team import profile, render
    require(isinstance(question, str) and nonempty(question) and len(question) <= QUESTION_LIMIT,
            f"--question is 1 to {QUESTION_LIMIT} characters")
    question = " ".join(question.split())
    require(type(timeout) is int and 1 <= timeout <= 1800, "--timeout must be 1 to 1800 seconds")
    for name in ("plan", "seed"):
        require((runner.root / name).is_dir(), f"Initialize a project first: {name}/ is missing")
    from .pause import guard
    notes = guard(brain, "worker", "spike", f"The spike (brain {brain.name})", ignore_limits=ignore_limits,
                  can_wait=False)  # each spike is confirmed by the owner, so it never waits on its own
    estimate = spike_estimate(brain)
    digest = text_digest({"run": str(runner.root), "question": question, "brain": brain.name,
                          "model": brain.model, "timeout": timeout, "estimate": estimate})
    sheet = spike_sheet(runner, brain, question, timeout, boundary(launcher), estimate, digest)
    # Human-only: nothing starts until the owner confirms the estimate.
    confirmation = confirm("run-spike", str(runner.root), digest, sheet)
    keep(run_store(runner.root), confirmation)
    originals = {name: inventory(runner.root / name) for name in ("plan", "seed")}
    session = uuid4().hex[:12]
    runner.control.mkdir(mode=0o700, exist_ok=True)
    folder = runner.control / "spikes" / session
    folder.mkdir(parents=True)
    log = folder / LOG
    with tempfile.TemporaryDirectory(prefix="spike-", dir=runner.control) as temporary:
        directory = Path(temporary)
        work = directory / "workspace"
        work.mkdir()
        for name in ("plan", "seed"):
            copy_tree(runner.root / name, work / name)
        (work / "spike").mkdir()
        (work / "report").mkdir()
        prompt = render(profile("technical-lead")) + "\n\n" + TASK.format(
            question=question, minutes=minutes(timeout), report=REPORT)
        knowledge = None
        files = pack("technical-lead")
        if files:
            knowledge = write_tree({"technical-lead": files}, directory / "knowledge")
            prompt += "\n" + where("/knowledge" if isinstance(launcher, Sandbox) else str(knowledge)) + "\n"
        # The tech lead builds here, so it runs as a worker (shell only in a sandbox), on copies.
        code = launch(brain, "worker", launcher, trust_host, work=work, input_text=prompt, log=log, timeout=timeout,
                      ledger={"run": runner.root, "job": None, "role": "technical-lead"}, knowledge=knowledge)
        said = brain.adapter.summary(read_tail(log, limit=REPORT_LIMIT)) if log.is_file() else ""
        report = work / "report" / REPORT
        problem = None
        try:  # a spike that ran out of time keeps what it wrote so far
            text = kept_report(report)
            copy_file(report, folder / REPORT)
        except (BuilderError, OSError) as error:  # never hides the exit code (review note on #98)
            text, problem = None, error
            try:  # no partial copy (round-1 note on #100); a failed delete never hides the exit code
                (folder / REPORT).unlink(missing_ok=True)
            except OSError:
                pass
        kept = f" (its report so far is kept in {folder.relative_to(runner.root) / REPORT})" if text is not None else ""
        # P5-T9: a spike stopped on a plan limit is a pause, not a failed spike.
        from .pause import LimitReached, hit
        stop = hit(brain, code, log, "The spike")
        if stop:
            raise LimitReached({**stop, "message": stop["message"] + kept})
        require(code == 0, f"Technical lead brain {brain.name} exited {code}{kept}\n{said[-3500:]}")
        if problem is not None:
            raise BuilderError(str(problem) if isinstance(problem, BuilderError)
                               else f"report/{REPORT} could not be kept: {problem}") from problem
    require({name: inventory(runner.root / name) for name in ("plan", "seed")} == originals,
            "plan/ or seed/ changed in the run while the spike ran")
    relative = (folder / REPORT).relative_to(runner.root).as_posix()
    return {**({"limit_notes": notes} if notes else {}),
            "spike": session, "question": question, "brain": brain.name, "report": relative,
            "answer": text[:ANSWER_LIMIT], "estimate": estimate,
            "next": f"Cite {relative} in the options memo (plan/architecture.md). The prototype was thrown away: "
                    "nothing from it is promoted."}


__all__ = ["spike"]
