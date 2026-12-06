"""A project's CI runs its gates, not a second list (P4-T11).

The seeds' .github/workflows/ci.yml (P4-T8) runs the contract's command gates word for word, and
team/knowledge/technical-lead/ci.md is the rule set for every workflow. Here:

    gate_problems  ci.yml runs exactly the contract's command gates: a step named by each gate's ID
                   runs its command (shlex.join of the argv) word for word and is never skipped (no
                   `if:`), and a step named like a gate ID the contract lacks is refused. Gates that
                   run on Vesper's own files (a script gate in checks/, an overlay gate such as the
                   design gates) stay in Vesper's sandbox: checks/ never ships with the project.
    rule_gaps      a repository's existing CI read against ci.md (Git mode): each gap becomes an
                   advisory in the backlog (P2-T7); Vesper never edits that CI unless the task is
                   about CI.
    runner_gates   which of the runner's own gates a job's candidate gets: vesper.ci (gate_problems,
                   build runs) and vesper.actionlint (actionlint, pinned in the sandbox image).

Workflows are read with a small reader for the YAML that GitHub Actions files use: block mappings
and sequences, plain and quoted scalars, literal and folded blocks, flow lists. Anything else
(anchors, aliases, tags, flow mappings, tab indentation) is refused as unreadable.
"""
import json
import re
import shlex

from .contracts import BuilderError, owned, require

WORKFLOWS = ".github/workflows"
CI_FILE = WORKFLOWS + "/ci.yml"
RULES = "team/knowledge/technical-lead/ci.md"
CI_GATE = "vesper.ci"
# The runner's actionlint gate. shellcheck and pyflakes are off, so the result is the same in the
# sandbox and on any runner, whatever else is installed there. The workflow files are named: with
# none, actionlint looks for a Git repository, and a gate's copy of the candidate has no .git.
ACTIONLINT_GATE = "vesper.actionlint"
ACTIONLINT = ["actionlint", "-shellcheck=", "-pyflakes="]
# A step named like this claims to be a gate (the seeds name each gate step by its ID): a contract
# ID in capitals, such as G2, LINT or EXTRA_TESTS. Setup steps are named in words ("Install").
GATE_NAME = re.compile(r"[A-Z][A-Z0-9_-]{0,63}")
SHELLS = (None, "bash", "sh")  # a gate's command runs as the shell would quote it, from the root
COMMIT = re.compile(r"[0-9a-f]{40}")
SIZE_LIMIT = 256_000
MAX_DEPTH = 32  # nested blocks; a workflow needs about 6
# Each of these runs in time linear in the line: the reader must stay fast on any input up to SIZE_LIMIT.
QUOTED_KEY = {'"': re.compile(r'"((?:[^"\\]|\\.)*)"[ \t]*:(?=\s|$)'), "'": re.compile(r"'((?:[^']|'')*)'[ \t]*:(?=\s|$)")}
COLON = re.compile(r":(?=\s|$)")
COMMENT = re.compile(r"\s#")
PLAIN_START = frozenset(" \t\"'#&*!|>%@`{}[],")


def is_workflow(path):
    """True for a workflow file: .github/workflows/<name>.yml or .yaml."""
    name = path[len(WORKFLOWS) + 1:] if path.startswith(WORKFLOWS + "/") else ""
    return bool(name) and "/" not in name and name.endswith((".yml", ".yaml"))


# --- reading a workflow ---------------------------------------------------------------------------

class Reader:
    def __init__(self, text):
        require(len(text) <= SIZE_LIMIT, f"the workflow is over {SIZE_LIMIT} characters")
        self.lines = text.splitlines()
        self.at = 0
        self.depth = 0
        if self.peek() is not None and self.lines[self.at].rstrip() == "---":
            self.at += 1

    def fail(self, why):
        raise BuilderError(f"line {self.at + 1}: {why}")

    def peek(self):
        """The next line with content (blank and comment lines skipped), or None at the end."""
        while self.at < len(self.lines):
            stripped = self.lines[self.at].strip()
            if stripped and not stripped.startswith("#"):
                return self.lines[self.at]
            self.at += 1
        return None

    def indent(self, line):
        body = line.lstrip(" ")
        if body.startswith("\t"):
            self.fail("tab indentation is outside the YAML Vesper reads")
        return len(line) - len(body)

    @staticmethod
    def is_item(body):
        return body == "-" or body.startswith("- ")

    def document(self):
        line = self.peek()
        value = self.node(self.indent(line)) if line is not None else {}
        if self.peek() is not None:
            self.fail("unexpected content (a second document, or a line indented wrongly)")
        return value

    def node(self, indent):
        """The block at this indent. Every mapping and sequence is read through here, so the depth
        limit covers all of them."""
        self.depth += 1
        if self.depth > MAX_DEPTH:
            self.fail(f"blocks nested more than {MAX_DEPTH} deep")
        try:
            return self.sequence(indent) if self.is_item(self.peek().strip()) else self.mapping(indent)
        finally:
            self.depth -= 1

    def mapping(self, indent):
        result = {}
        while (line := self.peek()) is not None:
            here = self.indent(line)
            if here < indent or (here == indent and self.is_item(line.strip())):
                break
            if here > indent:
                self.fail("unexpected indentation")
            key, rest = self.split_key(line.strip())
            if key in result:
                self.fail(f"the key {key} repeats")
            self.at += 1
            result[key] = self.value(rest, indent)
        return result

    def key_of(self, body):
        """(key, the text after `key:`) when the line starts with a key, else None."""
        if body[:1] in QUOTED_KEY:
            found = QUOTED_KEY[body[0]].match(body)
            if not found:
                return None
            key = self.unescape(found.group(1)) if body[0] == '"' else found.group(1).replace("''", "'")
            return key, body[found.end() + 1:]
        if not body or body[0] in PLAIN_START or (body[0] == "-" and body[1:2] in ("", " ", "\t", "#")):
            return None
        colon, comment = COLON.search(body), COMMENT.search(body)
        if not colon or (comment and comment.start() < colon.start()):
            return None
        return body[:colon.start()].rstrip(), body[colon.end() + 1:]

    def split_key(self, body):
        found = self.key_of(body)
        if not found:
            self.fail(f"expected `key: value`, found {body[:60]!r}")
        return found

    def sequence(self, indent):
        items = []
        while (line := self.peek()) is not None:
            here = self.indent(line)
            if here != indent or not self.is_item(line.strip()):
                if here > indent:
                    self.fail("unexpected indentation")
                break
            body = line.strip()[1:]
            inner = body.lstrip(" ")
            if not inner or inner.startswith("#"):
                # A bare `-`: its value is the more-indented block below it; a `-` at the same indent
                # is the next item, not a nested sequence.
                self.at += 1
                below = self.peek()
                items.append(self.node(self.indent(below)) if below is not None and self.indent(below) > indent
                             else None)
            elif self.is_item(inner) or self.key_of(inner):
                # A mapping or sequence that starts on the item's line: read it at the column it starts.
                column = here + 1 + len(body) - len(inner)
                self.lines[self.at] = " " * column + inner
                items.append(self.node(column))
            else:
                self.at += 1
                items.append(self.scalar(inner, indent))
        return items

    def value(self, rest, indent):
        rest = rest.strip()
        if rest.startswith("#"):
            rest = ""
        if rest:
            return self.block(rest, indent) if rest[0] in "|>" else self.scalar(rest, indent)
        line = self.peek()
        if line is None:
            return None
        here = self.indent(line)
        if here > indent:
            return self.node(here)
        if here == indent and self.is_item(line.strip()):
            return self.node(indent)  # `key:` with its list at the key's own indent
        return None

    def unescape(self, text):
        try:
            return json.loads('"' + text + '"')
        except ValueError:
            self.fail("an escape in a double-quoted string is outside the YAML Vesper reads")

    def scalar(self, text, indent):
        head = text[0]
        if head in "&*!":
            self.fail("anchors, aliases and tags are outside the YAML Vesper reads")
        if head == "'":
            found = re.fullmatch(r"'((?:[^']|'')*)'\s*(?:#.*)?", text)
            if not found:
                self.fail("a single-quoted string must end on its line")
            return found.group(1).replace("''", "'")
        if head == '"':
            found = re.fullmatch(r'"((?:[^"\\]|\\.)*)"\s*(?:#.*)?', text)
            if not found:
                self.fail("a double-quoted string must end on its line")
            return self.unescape(found.group(1))
        if head == "[":
            return self.flow_list(text, indent)
        if head == "{":
            if re.fullmatch(r"\{\s*\}\s*(?:#.*)?", text):
                return {}
            self.fail("flow mappings are outside the YAML Vesper reads")
        parts = [re.split(r"\s#", text, maxsplit=1)[0].strip()]
        # A plain scalar continues on more-indented lines, folded with spaces.
        while (line := self.peek()) is not None and self.indent(line) > indent:
            if self.key_of(line.strip()):
                self.fail("a mapping cannot follow a plain value")
            parts.append(re.split(r"\s#", line.strip(), maxsplit=1)[0].strip())
            self.at += 1
        return " ".join(part for part in parts if part)

    def flow_list(self, text, indent):
        found = re.fullmatch(r"\[([^\[\]{}]*)\]\s*(?:#.*)?", text)
        if not found:
            self.fail("a flow list must end on its line and hold only plain or quoted values")
        items = [item.strip() for item in found.group(1).split(",")]
        if items and not items[-1]:
            items.pop()
        if any(not item for item in items):
            self.fail("an empty item in a flow list")
        return [self.scalar(item, indent) for item in items]

    def block(self, rest, indent):
        found = re.fullmatch(r"([|>])([+-]?)\s*(?:#.*)?", rest)
        if not found:
            self.fail("a block scalar with an indentation indicator is outside the YAML Vesper reads")
        style, chomp = found.groups()
        lines = []
        while self.at < len(self.lines):
            line = self.lines[self.at]
            if line.strip() and len(line) - len(line.lstrip(" ")) <= indent:
                break
            lines.append(line)
            self.at += 1
        content = [line for line in lines if line.strip()]
        if not content:
            return ""
        width = len(content[0]) - len(content[0].lstrip(" "))
        if any(len(line) - len(line.lstrip(" ")) < width for line in content):
            self.fail("a block scalar line is less indented than its first line")
        body = [line[width:] if line.strip() else "" for line in lines]
        trailing = 0
        while body and body[-1] == "":
            body.pop()
            trailing += 1
        if style == "|":
            text = "\n".join(body)
        else:
            text = ""
            for index, line in enumerate(body):
                text += line if index == 0 or line == "" or body[index - 1] == "" else " " + line
                if line == "":
                    text += "\n"
        return text if chomp == "-" else text + "\n" * (1 + (trailing if chomp == "+" else 0))


def read_workflow(text):
    """The workflow as nested dicts, lists and strings (every scalar stays a string; `on` is a key)."""
    workflow = Reader(text).document()
    require(isinstance(workflow, dict), "a workflow is a mapping")
    return workflow


def jobs_steps(workflow):
    """(job name, job, its steps) for every job. A job that calls a reusable workflow has no steps."""
    jobs = workflow.get("jobs")
    require(isinstance(jobs, dict) and jobs, "the workflow has no jobs")
    found = []
    for name, job in jobs.items():
        require(isinstance(job, dict), f"job {name} is not a mapping")
        steps = job.get("steps") or []
        require(isinstance(steps, list) and all(isinstance(step, dict) for step in steps),
                f"job {name}: steps must be a list of mappings")
        found.append((name, job, steps))
    return found


# --- CI runs the contract's gates -----------------------------------------------------------------

def ci_gates(contract):
    """(the command gates a project's CI runs, by ID; the IDs that stay in Vesper's sandbox)."""
    runs, vesper_only = {}, set()
    for check in contract["checks"]:
        if "command" in check and "overlay" not in check:
            runs[check["id"]] = check
        else:
            vesper_only.add(check["id"])
    return runs, vesper_only


def gate_problems(contract, text, later=frozenset()):
    """What keeps ci.yml from running exactly the contract's command gates; empty when it does. A file
    Vesper cannot read, or whose parts have the wrong shape, is one problem: it never raises. `later`
    names gates added after approval (P2-T6): CI may run them, word for word, but need not, since
    the job that owns ci.yml may be done. Steps are matched by name, so a step named in words that
    runs tests is not seen: the reviewer's security lens reads workflow edits."""
    try:
        workflow = read_workflow(text)
        return compare(contract, workflow, jobs_steps(workflow), later)
    except (BuilderError, RecursionError) as exc:  # the depth limit stops recursion; this is a backstop
        return [f"{CI_FILE} is unreadable: {exc}"]


ALWAYS = ("always()", "${{ always() }}")  # the only `if:` that never skips a job


def flag(value):
    """A YAML boolean as "true" or "false" in any of its spellings (True, TRUE); anything else as written."""
    text = str(value).strip()
    return text.lower() if text.lower() in ("true", "false") else text


def strings(value):
    """A YAML value that may be one string or a list of them, as a list of its strings."""
    return [value] if isinstance(value, str) else [item for item in value if isinstance(item, str)] \
        if isinstance(value, list) else []


def skippable(jobs):
    """Jobs CI can skip: those with an `if:`, and those that need one (a skipped job skips its dependents)."""
    needs = {name: strings(job.get("needs")) for name, job, _ in jobs}
    found = {name for name, job, _ in jobs if "if" in job and str(job["if"]).strip() not in ALWAYS}
    grew = True
    while grew:
        grew = False
        for name, wanted in needs.items():
            if name not in found and any(item in found for item in wanted):
                found.add(name)
                grew = True
    return found


def event_problems(workflow):
    events = triggers(workflow)
    missing = [event for event in ("pull_request", "push") if event not in events]
    if missing:
        return [(f"CI never runs the gates on {' or '.join(missing)}: trigger on pull_request and on push to the "
                "main branch")]
    settings = mapping(events["pull_request"], "on: pull_request:")
    types = settings.get("types")
    if types is not None and not {"opened", "synchronize"} <= set(strings(types)):
        return [("on: pull_request: types leaves out opened or synchronize, so CI skips the gates on a pull "
                "request's commits; drop types, or list both")]
    return []


def compare(contract, workflow, jobs, later=frozenset()):
    gates, vesper_only = ci_gates(contract)
    problems, seen = event_problems(workflow), set()
    skipped = skippable(jobs)
    for job_name, job, steps in jobs:
        for step in steps:
            name = step.get("name")
            if not isinstance(name, str):
                continue
            where = f"job {job_name}, step {name}"
            if name in gates:
                seen.add(name)
                check = gates[name]
                expected = shlex.join(check["command"])
                run = step.get("run")
                run = run[:-1] if isinstance(run, str) and run.endswith("\n") else run
                skip = [f"the {place}" for place, item in (("job", job), ("step", step))
                        if "if" in item and str(item["if"]).strip() not in ALWAYS]
                if job_name in skipped and "the job" not in skip:
                    skip.append("a job it needs")
                runner = str(job.get("runs-on", ""))
                # runs-on: ${{ matrix.os }} takes its value from the matrix.
                windows = "windows" in (runner + (str(job.get("strategy", "")) if "${{" in runner else "")).lower()
                moved = run_settings(workflow, job, step)
                tolerated = [flag(item.get("continue-on-error")) for item in (job, step)
                             if item.get("continue-on-error") is not None
                             and flag(item.get("continue-on-error")) != "false"]
                if run != expected:
                    problems.append(f"{where} runs {run!r}; the gate's command, word for word, is: {expected}")
                elif windows:
                    problems.append(f"{where}: the job runs on Windows, where the default shell is pwsh; run the "
                                    "gates on ubuntu-latest, as the sandbox does")
                elif moved:
                    problems.append(f"{where}: {moved}, so CI does not run the gate's command as the gate does; "
                                    "run it with the default shell from the project's root")
                elif skip:
                    problems.append(f"{where}: an `if:` on {' and '.join(skip)} lets CI skip the gate; "
                                    "run it on every event")
                elif check.get("blocking", True) and tolerated:
                    problems.append(f"{where}: continue-on-error lets CI pass when the gate fails; "
                                    "the gate blocks, so remove it")
                elif not check.get("blocking", True) and "true" not in tolerated:
                    problems.append(f"{where}: the gate only records (blocking false), so its step needs "
                                    "continue-on-error: true")
            elif name in vesper_only:
                problems.append(f"{where}: {name} runs on Vesper's own files in checks/ (a script or overlay "
                                "gate), which the project does not ship; it stays in Vesper's sandbox, so "
                                "leave it out of CI")
            elif GATE_NAME.fullmatch(name):
                problems.append(f"{where}: the contract has no gate {name}. CI runs only the contract's gates: "
                                "add it to the contract through QA, or name the step for what it sets up")
    for ident, check in gates.items():
        if ident not in seen and ident not in later:
            problems.append(f"CI does not run gate {ident}: add a step named {ident} that runs: "
                            + shlex.join(check["command"]))
    return problems


def run_settings(workflow, job, step):
    """What changes how a gate step's command runs: a shell other than bash or sh, or a working
    directory (on the step, or in the job's or the workflow's `defaults: run:`)."""
    found = []
    for place, settings in (("the workflow's defaults", run_defaults(workflow, "the workflow")),
                            ("the job's defaults", run_defaults(job, "a job")), ("the step", step)):
        if settings.get("shell") not in SHELLS:
            found.append(f"shell {settings['shell']} on {place}")
        if "working-directory" in settings:
            found.append(f"working-directory {settings['working-directory']} on {place}")
    return "; ".join(found)


def mapping(value, what):
    require(value is None or isinstance(value, dict), f"{what} must be a mapping")
    return value or {}


def run_defaults(owner, what):
    """The `defaults: run:` settings of a workflow or job; a part of the wrong shape is unreadable."""
    return mapping(mapping(owner.get("defaults"), f"defaults in {what}").get("run"), f"defaults: run: in {what}")


def gate_report(contract, text, later=frozenset()):
    """The vesper.ci gate's log and whether it passed. text is None when ci.yml is gone; `later` as in
    gate_problems."""
    problems = ([f"{CI_FILE} was removed. A project Vesper builds keeps the CI it started with"]
                if text is None else gate_problems(contract, text, later))
    head = f"{CI_GATE}: {CI_FILE} must run exactly the contract's command gates ({RULES})\n"
    if not problems:
        gates = ", ".join(ident for ident in ci_gates(contract)[0] if ident not in later) or "none"
        extra = ("; added after approval, run in Vesper's sandbox only unless CI names them: "
                 + ", ".join(sorted(later))) if later else ""
        return head + f"OK: it runs every command gate word for word ({gates}){extra}\n", True
    return head + "".join(f"- {problem}\n" for problem in problems), False


def plan_warnings(contract, text):
    """The plan sheet's warning when the seed's ci.yml does not run the contract's gates yet."""
    problems = gate_problems(contract, text)
    if not problems:
        return []
    owners = [job["id"] for job in contract["jobs"] if owned(CI_FILE, job["paths"])]
    who = (f"jobs that may change it: {', '.join(owners)}" if owners else
           f"no job may change it: give one {CI_FILE} in its paths")
    shown = "; ".join(problems[:5]) + (f"; and {len(problems) - 5} more" if len(problems) > 5 else "")
    return [(f"CI: seed/{CI_FILE} does not run exactly the contract's command gates yet ({shown}). The final "
            f"job's {CI_GATE} gate fails until it does ({who}).")]


def runner_gates(*, git_mode, final, changed, candidate):
    """The runner's own gates for a job's candidate (P4-T11). In a build run, vesper.ci checks ci.yml on
    the final job and on a job that changes it, and actionlint checks every workflow file on the final
    job and on a job that changes one. In Git mode the repository's CI is the user's: only a job that
    changes a workflow (a CI task) gets actionlint, and ci.yml need not mirror the contract."""
    gates = []
    touched = any(is_workflow(path) for path in changed)
    if not git_mode and (CI_FILE in candidate or CI_FILE in changed) and (final or CI_FILE in changed):
        gates.append(CI_GATE)
    workflows = any(is_workflow(path) and entry[0] is not None for path, entry in candidate.items())
    if workflows and (touched or (final and not git_mode)):
        gates.append(ACTIONLINT_GATE)
    return gates


def actionlint_check(candidate):
    """The vesper.actionlint gate for a candidate's inventory: actionlint on each workflow file."""
    files = sorted(path for path, entry in candidate.items() if is_workflow(path) and entry[0] is not None)
    return {"id": ACTIONLINT_GATE, "command": [*ACTIONLINT, *files], "timeout": 120}


# --- a repository's existing CI against the rule set (Git mode) -----------------------------------

def gap(path, rule, evidence, recommendation, consequence):
    return {"severity": "advisory", "category": "ci", "path": path, "rule": rule,
            "evidence": f"{RULES} rule {rule}: {evidence}", "consequence": consequence,
            "recommendation": recommendation}


def triggers(workflow):
    """The workflow's events as {event: its settings or None}."""
    events = workflow.get("on")
    if isinstance(events, str):
        return {events: None}
    if isinstance(events, list):
        return {event: None for event in events if isinstance(event, str)}
    return events if isinstance(events, dict) else {}


def file_gaps(path, workflow, jobs):
    gaps = []
    if "permissions" not in workflow or workflow["permissions"] in ("write-all", "read-all"):
        gaps.append(gap(path, 11, "no `permissions:` at the top, so every job gets the token's default rights",
                        "Add `permissions: contents: read` at the top; a job that needs more asks in its own block",
                        "A compromised step can write to the repository"))
    concurrency = workflow.get("concurrency")
    if isinstance(concurrency, dict) and flag(concurrency.get("cancel-in-progress")) == "true":
        gaps.append(gap(path, 8, "`cancel-in-progress: true` on every event, so a push to the main branch can be "
                        "cancelled before it finishes",
                        "Cancel on pull requests only: `cancel-in-progress: ${{ github.event_name == 'pull_request' }}`",
                        "The main branch can be left without a finished run"))
    if "concurrency" not in workflow:
        gaps.append(gap(path, 8, "no `concurrency:` group, so a new push does not cancel the old run",
                        "Add a group per workflow and PR or ref, cancel-in-progress on pull requests only",
                        "Runner time is spent on superseded commits"))
    events = triggers(workflow)
    push = events.get("push")
    limited = isinstance(push, dict) and (
        {"branches-ignore", "tags"} & push.keys()
        or ("branches" in push and not {"*", "**"} & set(strings(push["branches"]))))
    if "pull_request" in events and "push" in events and not limited:
        gaps.append(gap(path, 9, "`push` on every branch and `pull_request` both run, so a PR commit runs twice",
                        "Limit `push` to the long-lived branches (`branches: [main]`)",
                        "Every check runs twice on each PR commit"))
    untimed = [name for name, job, _ in jobs if "uses" not in job and "timeout-minutes" not in job]
    if untimed:
        gaps.append(gap(path, 10, "no `timeout-minutes` on job " + ", ".join(untimed),
                        "Give every job a timeout of about twice its normal time",
                        "A hung job holds a runner for six hours"))
    unpinned, credentials = [], []
    for name, job, steps in jobs:
        for action in [job.get("uses")] + [step.get("uses") for step in steps]:
            if isinstance(action, str) and not action.startswith(("./", "docker://")) \
                    and not COMMIT.fullmatch(action.rpartition("@")[2]):
                unpinned.append(action)
        for step in steps:
            if str(step.get("uses", "")).startswith("actions/checkout@"):
                settings = step.get("with") if isinstance(step.get("with"), dict) else {}
                if flag(settings.get("persist-credentials")) != "false":
                    credentials.append(name)
    if unpinned:
        gaps.append(gap(path, 12, "actions not pinned to a commit SHA: " + ", ".join(sorted(set(unpinned))),
                        "Pin each to its commit SHA with the version in a comment, and let Dependabot propose updates",
                        "A moved tag runs code nobody reviewed, with the job's token"))
    if credentials:
        gaps.append(gap(path, 6, "actions/checkout keeps the token in .git/config in job "
                        + ", ".join(sorted(set(credentials))),
                        "Set `persist-credentials: false` on every checkout",
                        "Later steps can read and use the token"))
    return gaps


def scans(jobs):
    return any(str(step.get("uses", "")).startswith("aquasecurity/trivy-action@")
               or re.search(r"\btrivy\b", str(step.get("run", ""))) for _, _, steps in jobs for step in steps)


def rule_gaps(files):
    """Every gap of a repository's workflows ({path: text}) against the CI rule set, one per rule and file.
    An unreadable workflow is one gap of its own."""
    gaps, scanned = [], False
    for path, text in sorted(files.items()):
        try:
            workflow = read_workflow(text)
            jobs = jobs_steps(workflow)
            found, scanned = file_gaps(path, workflow, jobs), scanned or scans(jobs)
        except (BuilderError, RecursionError) as exc:
            gaps.append(gap(path, 15, f"Vesper could not read this workflow ({exc}), so it was not checked",
                            "Check it by hand against the rule set, and run actionlint on it",
                            "Its gaps are unknown"))
            continue
        gaps += found
    if files and not scanned:
        gaps.append(gap(WORKFLOWS, 14, "no workflow runs Trivy",
                        "Add a Trivy job that scans the lockfiles, and the image when the project has a Dockerfile",
                        "A dependency with a known vulnerability ships unnoticed"))
    return gaps
