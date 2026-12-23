"""QA owns the checks and proves each one can fail (P3-T3).

A check that passes is evidence only if it would fail on broken code. QA keeps, for each check,
a small broken variant of the product under ``checks/_broken/<CHECK_ID>/``:

    note.md        optional: which promise the variant breaks (shown with the result)
    change.patch   a unified diff in Git's format (a/ and b/ paths), applied strictly, and/or
    files/         replacement files copied over the base first

`prove-checks` runs every check that has a variant twice, on a throwaway copy of the base (the
seed, or the known-good tree given with --against) and on the same copy with the variant applied:

    proven         passes on the base, fails on the broken copy
    passes_broken  passes on the broken copy: the check cannot catch what it guards (blocks)
    unusable       the variant could not be applied, or holds stray files (blocks)
    fails_on_base  fails on both: it proves little; give --against a known-good tree (reported)
    missing        no variant (reported per check)

A run with the design gates also runs their dom rules on the approved screens themselves
(`node .vesper-design/gate.ts mocks`): a screen that fails them blocks approval, because no
candidate built to it could pass (P4-G finding 97).

The proof is bound to the plan packet's digest and to each log's digest. At focused and full
depth `approve` needs a proof for the exact packet with nothing blocking, and stores it in the
approval. `draft-checks` runs QA as a writer over a copy of plan/ and checks/ before approval;
what it changes reaches the run like any plan change, so the owner reviews it and the plan
critique and proof are redone.
"""
import json
import os
import re
import shutil
import tempfile
from hashlib import sha256
from pathlib import Path, PurePosixPath
from uuid import uuid4

from .contracts import (
    BuilderError,
    fingerprint,
    inventory,
    read_json,
    require,
    reviewed_contract,
    safe_path,
)

BROKEN = "_broken"
RECORD = "check-proof.json"
BLOCKING = ("passes_broken", "unusable")
PATCH_LIMIT = 256_000
HUNK = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
DRAFT_LIMIT = 200_000
# The design gates' dom rules on the approved screens (P4-G finding 97), with the gates' overlay.
MOCKS_COMMAND = ["node", ".vesper-design/gate.ts", "mocks"]
MOCKS_OVERLAY = {"from": "design-gates", "to": ".vesper-design"}


# --- broken variants -------------------------------------------------------------------------

def patch_path(label):
    """The tree path of a ``---``/``+++`` label: Git's a/ or b/ prefix, or None for /dev/null."""
    name = label.split("\t", 1)[0].strip()
    if name == "/dev/null":
        return None
    require(name[:2] in ("a/", "b/"), f"Patch paths need Git's a/ and b/ prefixes: {name!r}")
    return safe_path(name[2:])


def parse_patch(text):
    """[(old path or None, new path or None, [(old start, [lines])])] from a unified diff."""
    lines = text.splitlines(keepends=True)
    files, index, seen = [], 0, set()
    while index < len(lines):
        if not (lines[index].startswith("--- ") and index + 1 < len(lines) and lines[index + 1].startswith("+++ ")):
            index += 1
            continue
        old, new = patch_path(lines[index][4:]), patch_path(lines[index + 1][4:])
        require(old or new, "A patch file entry cannot be /dev/null on both sides")
        require((new or old) not in seen, f"The patch lists {new or old} twice; Git writes each file once")
        seen.add(new or old)
        require(old is None or new is None or old == new, f"Patch renames are unsupported: {old} -> {new}")
        index += 2
        hunks = []
        while index < len(lines) and lines[index].startswith("@@"):
            found = HUNK.match(lines[index])
            require(found, f"Invalid hunk header: {lines[index].strip()}")
            start = int(found.group(1))
            old_count = int(found.group(2) if found.group(2) is not None else 1)
            new_count = int(found.group(4) if found.group(4) is not None else 1)
            index += 1
            body, seen_old, seen_new = [], 0, 0
            while index < len(lines) and (seen_old < old_count or seen_new < new_count
                                          or lines[index].startswith("\\")):
                line = lines[index]
                if line.startswith("\\"):
                    require(body, "A no-newline marker needs a line before it")
                    kind, content = body[-1]
                    body[-1] = (kind, content.removesuffix("\n"))
                else:
                    kind = line[:1]
                    require(kind in (" ", "-", "+"), f"Invalid patch line: {line.rstrip()!r}")
                    content = line[1:] if line.endswith("\n") else line[1:] + "\n"
                    body.append((kind, content))
                    seen_old += kind in " -"
                    seen_new += kind in " +"
                index += 1
            require(seen_old == old_count and seen_new == new_count, "A patch hunk is shorter than its header says")
            hunks.append((start, body))
        require(hunks, f"Patch entry for {new or old} has no hunks")
        files.append((old, new, hunks))
    require(files, "The patch holds no file changes")
    return files


def apply_patch(tree, text):
    """Apply a unified diff to ``tree`` exactly: every context and removed line must match where
    the hunk says (no fuzz). Nothing is written unless every file applies."""
    tree = Path(tree)
    results = {}
    for old, new, hunks in parse_patch(text):
        name = new or old
        path = tree / name
        if old is None:
            require(not path.exists(), f"The patch creates {name}, which already exists")
            source = []
        else:
            require(path.is_file() and not path.is_symlink(), f"The patch changes {name}, which is not a file")
            source = path.read_text(encoding="utf-8").splitlines(keepends=True)
        output, position = [], 0
        for start, body in hunks:
            at = max(start - 1, 0) if any(kind in " -" for kind, _ in body) else start
            expected = [content for kind, content in body if kind in " -"]
            require(at >= position and source[at:at + len(expected)] == expected,
                    f"The patch does not apply to {name} at line {start}")
            output += source[position:at]
            output += [content for kind, content in body if kind in " +"]
            position = at + len(expected)
        output += source[position:]
        require(new is not None or not output, f"The patch deletes {name} but leaves lines in it")
        results[name] = None if new is None else "".join(output)
    for name, content in results.items():
        path = tree / name
        if content is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")


def variants(contract, checks_manifest):
    """{check ID: {"patch": path or None, "files": [paths], "note": path or None, "stray": [paths]}}
    for each variant in checks/_broken/; a folder that names no check is refused."""
    ids = {item["id"] for item in contract["checks"]}
    found = {}
    for path, (digest, _) in checks_manifest.items():
        parts = PurePosixPath(path).parts
        if parts[0] != BROKEN or len(parts) < 2:
            continue
        check = parts[1]
        require(check in ids, f"checks/{BROKEN}/{check} matches no check in the contract")
        entry = found.setdefault(check, {"patch": None, "files": [], "note": None, "stray": []})
        if digest is None or len(parts) == 2:
            if digest is not None:
                entry["stray"].append(path)
            continue
        rest = parts[2:]
        if rest == ("change.patch",):
            entry["patch"] = path
        elif rest == ("note.md",):
            entry["note"] = path
        elif rest[0] == "files" and len(rest) > 1:
            entry["files"].append(path)
        else:
            entry["stray"].append(path)
    return found


def apply_variant(variant, checks_dir, tree):
    """Break ``tree`` with one variant: replacement files first, then the patch. Returns a problem
    or None."""
    if variant["stray"]:
        return ("Only note.md, change.patch and files/ belong in a broken variant: "
                + ", ".join(variant["stray"]))
    if not variant["patch"] and not variant["files"]:
        return "The broken variant has neither change.patch nor files/"
    try:
        for path in variant["files"]:
            relative = PurePosixPath(path).relative_to(PurePosixPath(*PurePosixPath(path).parts[:3]))
            target = tree / relative.as_posix()
            if target.is_dir() and not target.is_symlink():
                return f"Replacement file {relative} clashes with a directory"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.unlink(missing_ok=True)
            shutil.copyfile(checks_dir / path, target)
        if variant["patch"]:
            patch = checks_dir / variant["patch"]
            require(patch.stat().st_size <= PATCH_LIMIT, "The patch exceeds the size limit")
            apply_patch(tree, patch.read_text(encoding="utf-8"))
    except (BuilderError, OSError, UnicodeError) as exc:
        return str(exc)
    return None


# --- proving -----------------------------------------------------------------------------------

def check_timeout(check):
    from .runner import REGRESSION_TIMEOUT
    return check.get("timeout", REGRESSION_TIMEOUT if check["id"] == "VESPER_REGRESSION" else 45)


def run_one(check, contract, checks_dir, checks_manifest, tree, logs, label, launcher, dependencies):
    """Run one check on ``tree`` (build setup first, for a script or command gate, when the
    contract has some; P4-G finding 107). Returns (exit code, log path); a setup failure
    returns (None, log path)."""
    from .runner import execute_check, execute_command_check, launch_command, read_tail
    log = logs / f"{check['id']}-{label}.log"
    build = contract.get("build", {})
    gate_env = contract.get("gate_env", ())
    manifest = inventory(tree, build.get("ignore", ()))
    with tempfile.TemporaryDirectory(dir=logs, prefix="setup-") as temp:
        prepared = None
        if build.get("setup"):
            prepared = Path(temp) / "work"
            from .runner import copy_tree
            copy_tree(tree, prepared, build.get("ignore", ()))
            for name in ("go-mod", "pnpm-store"):
                (dependencies / name).mkdir(mode=0o700, parents=True, exist_ok=True)
            for number, command in enumerate(build["setup"], 1):
                setup_log = logs / f"{check['id']}-{label}-setup-{number}.log"
                with tempfile.TemporaryDirectory(dir=logs, prefix="setup-home-") as home:
                    status = launch_command("setup", command, prepared, home, setup_log, launcher,
                                            build.get("timeout", 600), gate_env, dependencies,
                                            {"GOFLAGS": "-modcacherw"})
                if status != 0:
                    log.write_text(f"Build setup {command[0]} exited {status}\n{read_tail(setup_log)}\n",
                                   encoding="utf-8")
                    return None, log
        if "script" in check:
            # Script gates get build setup too (P4-G finding 107).
            code, intact = execute_check(check["script"], checks_dir, checks_manifest, tree, manifest, log, launcher,
                                         timeout=check_timeout(check), gate_env=gate_env, prepared=prepared,
                                         ignore=build.get("ignore", ()),
                                         dependencies=dependencies if prepared is not None else None)
        else:
            code, intact = execute_command_check(check["command"], check.get("overlay"), checks_dir,
                                                 checks_manifest, tree, manifest, log, launcher,
                                                 timeout=check_timeout(check), gate_env=gate_env, prepared=prepared,
                                                 ignore=build.get("ignore", ()), dependencies=dependencies)
    require(intact, f"Check {check['id']} modified its input while being proven")
    return code, log


def prove_tree(contract, checks_dir, checks_manifest, base, work, launcher=None, only=None, dependencies=None):
    """One result per check (in contract order, or only those named): each check's broken
    variant applied to a copy of ``base``, its control run on the unbroken copy first."""
    from .runner import copy_tree
    found = variants(contract, checks_manifest)
    ignore = contract.get("build", {}).get("ignore", ())
    logs = Path(work) / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    dependencies = dependencies or Path(work) / "cache"
    results = []
    for check in contract["checks"]:
        if only is not None and check["id"] not in only:
            continue
        variant = found.get(check["id"])
        item = {"id": check["id"], "blocking": check.get("blocking", True)}
        if not variant:
            results.append({**item, "outcome": "missing", "reason": f"No checks/{BROKEN}/{check['id']}/ entry"})
            continue
        if variant["note"]:
            item["note"] = (checks_dir / variant["note"]).read_text(encoding="utf-8").strip()[:2000]
        trees = Path(tempfile.mkdtemp(dir=work, prefix=check["id"] + "-"))
        try:
            broken = trees / "broken"
            copy_tree(base, broken, ignore)
            problem = apply_variant(variant, checks_dir, broken)
            if problem:
                results.append({**item, "outcome": "unusable", "reason": problem})
                continue
            unbroken = trees / "base"
            copy_tree(base, unbroken, ignore)
            base_code, base_log = run_one(check, contract, checks_dir, checks_manifest, unbroken, logs, "base",
                                          launcher, dependencies)
            code, log = run_one(check, contract, checks_dir, checks_manifest, broken, logs, "broken",
                                launcher, dependencies)
        finally:
            shutil.rmtree(trees, ignore_errors=True)
        item.update(base_exit_code=base_code, broken_exit_code=code, logs={"base": base_log, "broken": log})
        if code is None:
            item.update(outcome="unusable", reason="Build setup failed on the broken copy: break the rule, not the build")
        elif code == 0:
            item.update(outcome="passes_broken",
                        reason=f"{check['id']} passed against its broken variant, so it cannot catch what it guards")
        elif base_code == 0:
            item["outcome"] = "proven"
        else:
            item.update(outcome="fails_on_base",
                        reason=f"{check['id']} fails on the unbroken base too, so this proves little; "
                               "prove it --against a known-good tree")
        results.append(item)
    return results


def prove_mocks(contract, checks_dir, checks_manifest, base, work, launcher=None, dependencies=None):
    """Run the design gates' dom rules on the approved screens, in a copy of ``base`` with the gate
    package laid over it and no build: {"exit_code", "log"}; None for a run without the design gates."""
    from .runner import copy_tree
    if not any(item["id"] == "DESIGN_ANTIPATTERNS" for item in contract["checks"]):
        return None
    check = {"id": "DESIGN_MOCKS", "command": list(MOCKS_COMMAND), "overlay": dict(MOCKS_OVERLAY), "timeout": 600}
    unbuilt = {**contract, "build": {**contract.get("build", {}), "setup": []}}
    logs = Path(work) / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    tree = Path(tempfile.mkdtemp(dir=work, prefix="DESIGN_MOCKS-"))
    try:
        copy_tree(base, tree / "base", contract.get("build", {}).get("ignore", ()))
        code, log = run_one(check, unbuilt, checks_dir, checks_manifest, tree / "base", logs, "screens", launcher,
                            dependencies or Path(work) / "cache")
    finally:
        shutil.rmtree(tree, ignore_errors=True)
    return {"exit_code": code, "log": log}


def packet_digest(bundle):
    """The plan packet's digest, as `review` reports it: the bundle without the plan critique."""
    return fingerprint({key: value for key, value in bundle.items() if key != "plan_critique"})


def boundary(launcher):
    from .sandbox import Sandbox
    if isinstance(launcher, Sandbox):
        return "sandbox " + (launcher.name or "backend")
    return "launcher" if launcher else "this machine"


def prove(runner, against=None, launcher=None):
    """`prove-checks`: prove every check of the current draft and keep the record for `approve`."""
    from .contracts import review_bundle
    from .runner import atomic_json, stamp
    require(not runner.state_file.exists(), "prove-checks runs before approval; this run is already approved")
    # Without the critique's receipt, which the packet leaves out: one that cannot be used stops no proof.
    contract, bundle = review_bundle(runner.root, include_critique=False)
    digest = packet_digest(bundle)
    ignore = contract.get("build", {}).get("ignore", ())
    base = Path(against).resolve() if against else runner.root / "seed"
    require(base.is_dir() and not base.is_symlink(), f"Not a directory: {base}")
    run = runner.root.resolve()
    # Outside means neither in the run nor holding it (review of PR #130: a copy would hold .builder/).
    require(against is None or (base != run and run not in base.parents and base not in run.parents
                                and runner.control.resolve() not in base.parents),
            "--against must be a tree outside the run folder (a known-good solution)")
    before = inventory(base, ignore)
    runner.control.mkdir(mode=0o700, exist_ok=True)
    (runner.control / RECORD).unlink(missing_ok=True)
    work = runner.control / "proofs" / uuid4().hex
    work.mkdir(parents=True)
    results = prove_tree(contract, runner.root / "checks", bundle["checks"], base, work, launcher,
                         dependencies=runner.control / "cache")
    mocks = prove_mocks(contract, runner.root / "checks", bundle["checks"], base, work, launcher,
                        dependencies=runner.control / "cache")
    require(inventory(base, ignore) == before, "The base tree changed while the checks were proven")
    require(packet_digest(review_bundle(runner.root, include_critique=False)[1]) == digest, "The plan changed while the checks were proven")
    for item in results:
        if "logs" in item:
            item["logs"] = {key: str(path.relative_to(runner.root)) for key, path in item["logs"].items()}
            item["log_digests"] = {key: sha256((runner.root / path).read_bytes()).hexdigest()
                                   for key, path in item["logs"].items()}
    if mocks:
        mocks["log"] = str(mocks["log"].relative_to(runner.root))
        mocks["log_digest"] = sha256((runner.root / mocks["log"]).read_bytes()).hexdigest()
    record = {"packet_digest": digest, "at": stamp(), "boundary": boundary(launcher),
              "against": {"path": str(base) if against else None, "digest": fingerprint(before)},
              "checks": results, "mocks": mocks,
              "passed": not any(item["outcome"] in BLOCKING for item in results) and (not mocks or mocks["exit_code"] == 0),
              "missing": [item["id"] for item in results if item["outcome"] == "missing"],
              "inconclusive": [item["id"] for item in results if item["outcome"] == "fails_on_base"]}
    atomic_json(runner.control / RECORD, record)
    return record


def current_proof(runner, bundle):
    """The proof record for this exact packet, its logs checked, or None."""
    path = runner.control / RECORD
    if not path.is_file():
        return None
    require(not path.is_symlink(), "Linked check proof is unsupported")
    record = read_json(path)
    if not isinstance(record, dict) or record.get("packet_digest") != packet_digest(bundle):
        return None
    logs = [(name, item.get("log_digests", {}).get(key)) for item in record.get("checks", [])
            for key, name in item.get("logs", {}).items()]
    if isinstance(record.get("mocks"), dict):
        logs.append((record["mocks"].get("log"), record["mocks"].get("log_digest")))
    for name, digest in logs:
        log = runner.root / str(name)
        require(runner.control in log.parents and log.is_file() and not log.is_symlink()
                and sha256(log.read_bytes()).hexdigest() == digest, f"Check proof evidence changed: {name}")
    return record


def approval_proof(runner, bundle):
    """The proof `approve` stores. Focused and full depth need one for this packet in which no
    check passes against its broken variant and every variant applies."""
    record = current_proof(runner, bundle)
    problem = screens_problem(runner, record)
    require(not problem, problem)
    if bundle.get("planning", {}).get("depth") not in ("full", "focused"):
        return record
    require(record, "Run prove-checks on this exact plan before approval (focused and full depth): each check "
                    "must fail against its broken variant in checks/_broken/")
    refused = [item for item in record["checks"] if item["outcome"] in BLOCKING]
    require(not refused, "prove-checks did not pass: " + "; ".join(
        f"{item['id']} passes against its broken variant" if item["outcome"] == "passes_broken"
        else f"{item['id']}'s broken variant is unusable ({item['reason']})" for item in refused))
    return record


def screens_problem(runner, record):
    """Why approval is refused over the approved screens, at any depth, or None. A run with the
    design gates needs a current proof that checked its screens against their dom rules (P4-G
    finding 97): none yet, one that predates the check, failing screens, or a check that could not run."""
    contract = read_json(runner.root / "plan" / "contract.json")
    if not any(isinstance(item, dict) and item.get("id") == "DESIGN_ANTIPATTERNS" for item in contract.get("checks", [])):
        return None
    if record is None:
        return ("This run has the design gates: run prove-checks so the approved screens are checked against "
                "their rules before approval")
    mocks = record.get("mocks")
    if not isinstance(mocks, dict):
        return ("This check proof predates the check of the approved screens against the design gates' rules: "
                "run prove-checks again")
    if mocks.get("exit_code") == 0:
        return None
    if mocks.get("exit_code") == 1:
        return ("The approved screens fail the design gates' own rules, so no candidate built to them could pass "
                f"(see {mocks.get('log')}): the designer changes the screens (draft-design), or the rule in "
                "team/knowledge/designer/anti-patterns.md is wrong")
    return (f"The design gates could not check the approved screens (exit {mocks.get('exit_code')}; see "
            f"{mocks.get('log')}): fix checks/design-gates/config.json and run prove-checks again")


def sheet_lines(runner, bundle):
    """The plan sheet's lines about the proof (P3-T3)."""
    try:
        record = current_proof(runner, bundle)
    except BuilderError as exc:
        return [f"Checks proven to fail: the proof cannot be used ({exc})"]
    depth = bundle.get("planning", {}).get("depth")
    if not record:
        needed = " (required before approval)" if depth in ("full", "focused") else ""
        return [f"Checks proven to fail: not run yet{needed}"]
    results = record["checks"]
    proven = sum(item["outcome"] == "proven" for item in results)
    against = record["against"]["path"] or "the seed"
    lines = [f"Checks proven to fail: {proven} of {len(results)} (against {against}, on {record['boundary']})"]
    words = {"passes_broken": "passes against its broken variant", "unusable": "broken variant unusable",
             "fails_on_base": "fails on the unbroken base too, so proves little", "missing": "no broken variant"}
    lines += [f"  {item['id']}: {words[item['outcome']]}" for item in results if item["outcome"] != "proven"]
    if record.get("mocks"):
        code = record["mocks"]["exit_code"]
        lines.append("Approved screens against the design gates' rules: " + (
            "pass" if code == 0 else f"{'fail' if code == 1 else 'could not run'} (blocks approval; see "
            f"{record['mocks']['log']})"))
    return lines


# --- draft-checks -------------------------------------------------------------------------------

DRAFT_TASK = """You are QA, drafting this plan's acceptance checks before the owner approves it.

Your working folder holds plan/, checks/ and seed/. Edit only plan/ and checks/; seed/ is read-only
data (the baseline). Vesper copies what you change in plan/ and checks/ into the run as a plan
change: the owner reviews it, and the plan critique and prove-checks run again.

1. Write every acceptance check: a Python gate script in checks/ or a command gate, listed in
   plan/contract.json, named by the requirements it proves and assigned to the jobs that must pass it.
2. Write checks/test-strategy.md: a table of each risk, the test level that covers it (unit is the
   builders'; contract, integration and end-to-end are yours), and the check ID.
3. For each check write checks/_broken/<CHECK_ID>/: change.patch (a unified diff in Git's format
   with a/ and b/ paths, against seed/ or the known-good solution the owner names) or files/
   (replacement files), plus note.md naming the promise it breaks. It must break the rule, not the
   build, and the check must fail against it.
4. Hand off with a short summary whose claims carry [verified], [inferred] or [assumed] labels.

A row of plan/planning.json's failure_paths gives items and gates as lists of ids (["R2", "A2"], never
"R2/A2"), or accept (the reason the owner may accept the risk) in place of gates.
"""
# P5-T10 (finding 87): the plan's depth, as review derives it, so QA writes what its role asks at it.
DEPTH_TASK = """
This plan's depth is {depth} (Vesper derives it from plan/planning.json and the run's mode: every new
build is full). Write the checks your role lists for {depth} depth.
"""
NO_DEPTH_TASK = """
This plan's depth cannot be derived yet (plan/planning.json is missing or incomplete). Write the checks
your role lists for full depth, and say in your hand-off that you assumed it.
"""
# P5-T22a: the known-good solution the owner names, given to QA so its patches fit the tree
# prove-checks applies them to (the live qa-draft smoke's patches were against seed/).
KNOWN_GOOD_TASK = """
known-good/ is the known-good solution the owner names, read-only. prove-checks --against runs every
check on it and on it with the variant applied, so each check must pass on known-good/ as it is, and
each change.patch must be against known-good/ (a/ and b/ paths relative to it, as for seed/).
"""


# P4-T5: the Go quality gates QA is offered for a plan with a backend job, as command gates. Each is
# its own gate, so each fails (and is proven) on its own. `gofmt -l` exits 0 whatever it lists, so
# its gate fails when the list is not empty.
GOFMT_SCRIPT = ('unformatted=$(gofmt -l .) || exit 1; [ -z "$unformatted" ] && exit 0; '
                'printf "gofmt would change:\\n%s\\n" "$unformatted"; exit 1')
# P4-T8: gates have no network, so govulncheck reads the Go vulnerability database that build setup
# (the one gate-side step with network) fetched into .vulndb/, an ignored directory. -db needs an
# absolute file URL. GO_BUILD is the build step a contract with GO_VULN needs.
VULNDB = ".vulndb"
GOVULN_SCRIPT = f'govulncheck -db "file://$PWD/{VULNDB}" ./...'
VULNDB_SCRIPT = (f"rm -rf {VULNDB} && mkdir {VULNDB} && curl -fsSL --retry 3 https://vuln.go.dev/vulndb.zip "
                 f"-o {VULNDB}/vulndb.zip && python3 -m zipfile -e {VULNDB}/vulndb.zip {VULNDB} "
                 f"&& rm {VULNDB}/vulndb.zip")
GO_BUILD = {"ignore": [VULNDB], "setup": [["go", "mod", "download"], ["sh", "-c", VULNDB_SCRIPT]], "timeout": 900}
GO_GATES = (
    {"id": "GO_FMT", "command": ["sh", "-c", GOFMT_SCRIPT], "timeout": 120,
     "description": "gofmt -l . prints nothing"},
    {"id": "GO_VET", "command": ["go", "vet", "./..."], "timeout": 600, "description": "go vet is clean"},
    {"id": "GO_STATICCHECK", "command": ["staticcheck", "./..."], "timeout": 600,
     "description": "staticcheck is clean"},
    {"id": "GO_LINT", "command": ["golangci-lint", "run"], "timeout": 600, "description": "golangci-lint is clean"},
    {"id": "GO_VULN", "command": ["sh", "-c", GOVULN_SCRIPT], "timeout": 600,
     "description": "No known vulnerability reaches the code (the database build setup fetched)"},
    {"id": "GO_TEST", "command": ["go", "test", "-race", "./..."], "timeout": 900,
     "description": "Every Go test passes with the race detector"},
)
GO_GATES_TASK = f"""
This plan has a backend job, built in Go by default. Vesper offers you its six Go quality gates as
command gates: add each one a Go job must pass to plan/contract.json, assign it to those jobs, and
give it a broken variant like any check (an unformatted file, a vet or lint finding, a module with a
known vulnerability, a test that fails under -race). The builders run the same commands
(team/skills/go-delivery/SKILL.md). Leave them out for a job that is not Go, and say why in
checks/test-strategy.md.
GO_VULN has no network in a gate: it reads the vulnerability database that build setup fetches. Put
this build step in the contract (merge it with any build step already there):
{json.dumps(GO_BUILD)}
""" + "".join(f"- {gate['id']} ({gate['description']}): "
              + json.dumps({"id": gate["id"], "command": gate["command"], "timeout": gate["timeout"]}) + "\n"
              for gate in GO_GATES)


def has_backend_job(plan):
    """True when the draft's contract has a backend job: QA is then offered the Go gates."""
    try:
        jobs = json.loads((plan / "contract.json").read_text(encoding="utf-8")).get("jobs")
    except (OSError, ValueError, AttributeError):
        return False
    return isinstance(jobs, list) and any(isinstance(job, dict) and job.get("role") == "backend" for job in jobs)


def draft_checks(runner, brain, launcher, trust_host, timeout=600, known_good=None, task=None, ignore_limits=False,
                 guard=True):
    """`draft-checks`: QA writes the checks over a copy of plan/ and checks/ (seed/ read-only), and
    what it changed replaces the run's plan/ and checks/ once the contract still validates.
    ``known_good`` (a tree outside the run) is copied in read-only as known-good/, the base QA writes
    its variants against, and is never copied back.

    P5-T10: the reserve guard checks the round before it starts (``guard``; ``ignore_limits`` is the
    owner's override); QA is told the plan's depth and the owner's note (``task``); a change to seed/,
    known-good/ or a new top-level entry is refused, named and kept for the owner, and the rest is copied."""
    from .brains import launch
    from .planning import draft_depth
    from .runner import copy_tree, drop_python_caches, read_tail
    from .team import profile, render
    require(not runner.state_file.exists(), "draft-checks runs before approval; this run is already approved")
    require(type(timeout) is int and 1 <= timeout <= 1800, "--timeout must be 1 to 1800 seconds")
    require(task is None or (isinstance(task, str) and len(task) <= 8000), "--task is at most 8000 characters")
    areas = ("plan", "checks", "seed")
    for name in areas:
        require((runner.root / name).is_dir(), f"Initialize a project first: {name}/ is missing")
    if known_good is not None:
        known_good = Path(known_good).resolve()
        require(known_good.is_dir() and not known_good.is_symlink(),
                f"The known-good tree is not a folder: {known_good}")
        run = runner.root.resolve()
        require(known_good != run and run not in known_good.parents and known_good not in run.parents,
                "The known-good tree must be outside the run folder (a known-good solution)")
    from . import pause as limits
    notes = limits.guard(brain, "worker", "draft-checks", f"QA's round (brain {brain.name})",
                         ignore_limits=ignore_limits) if guard else []
    runner.control.mkdir(mode=0o700, exist_ok=True)
    originals = {name: inventory(runner.root / name) for name in areas}
    # P5-T9: a round a plan limit or its time limit stopped is kept and resumed while plan/, checks/ and
    # seed/ are as it started from (and the known-good tree is the same); otherwise it starts afresh.
    # The owner's note is an input too: a new --task starts a new round.
    inputs = limits.inputs_of(runner, areas) + (":" + fingerprint(inventory(known_good)) if known_good else "")
    if task and task.strip():
        inputs += ":" + sha256(task.strip().encode()).hexdigest()
    kept = limits.kept_round(runner, "qa", inputs)
    directory = kept[0] if kept else Path(tempfile.mkdtemp(prefix="draft-checks-", dir=runner.control))
    keep = False
    try:
        workspace = directory / "workspace"
        depth = draft_depth(runner.root / "plan")
        prompt = (render(profile("qa")) + "\n\n" + DRAFT_TASK
                  + (DEPTH_TASK.format(depth=depth) if depth else NO_DEPTH_TASK))
        solution = None
        if kept is None:
            workspace.mkdir()
            for name in areas:
                copy_tree(runner.root / name, workspace / name)
        if known_good is not None:
            # What known-good/ must hold: the tree as copied in, without Python caches.
            view = directory / ("known-good-" + uuid4().hex[:8])
            copy_tree(known_good, view)
            drop_python_caches(view)
            solution = inventory(view)
            if kept is None:
                os.replace(view, workspace / "known-good")
            else:
                # A kept round's known-good/ stays as QA left it: an edit there is refused, named and kept
                # at the end of the round, like any out-of-scope change (P5-T10), never the round lost.
                shutil.rmtree(view, ignore_errors=True)
            prompt += KNOWN_GOOD_TASK
        # P4-T3: a build or design run with a frontend job gets Vesper's design gates, which QA
        # finishes like its own checks.
        from .design import GATES_TASK, gates_apply, install_gates
        if gates_apply(workspace / "plan"):
            if kept is None:
                install_gates(workspace)
            prompt += GATES_TASK
        if has_backend_job(workspace / "plan"):
            prompt += GO_GATES_TASK
        if task and task.strip():
            prompt += "\nThe owner's note for this round:\n" + task.strip() + "\n"
        prompt, session = limits.round_call(runner, brain, launcher, "qa", directory, prompt, kept, ("plan", "checks"))
        log = directory / ("qa.log" if kept is None else f"qa-{uuid4().hex[:8]}.log")
        # QA writes here, so it runs as a worker with the default writer tools (shell only in a
        # sandbox); its catalogue entry stays read-only for consultations.
        code = launch(brain, "worker", launcher, trust_host, work=workspace, input_text=prompt, log=log,
                      timeout=timeout, ledger={"run": runner.root, "job": None, "role": "qa"}, session=session)
        keep = True  # a stopped round raises below with its folder kept
        limits.stop_round(runner, brain, "qa", directory, code, log, session, inputs, timeout,
                          f"QA's round (brain {brain.name})")
        keep = False
        said = brain.adapter.summary(read_tail(log, limit=DRAFT_LIMIT))
        if code != 0 and kept is not None and kept[1].get("reason") == "checks":
            # The call fixing a kept round's problems failed: keep the round, never lose it (P5-T10).
            keep = True
            limits.keep_refused_round(runner, brain, "qa", directory, log, session, inputs,
                                      kept[1].get("problems") or "", f"QA's round (brain {brain.name})",
                                      failed=f"exit {code}: {said[-1500:]}")
        require(code == 0, f"QA brain {brain.name} exited {code}\n{said[-3500:]}")
        drop_python_caches(workspace)
        # P5-T10 (finding 85): a change outside plan/ and checks/ is refused and kept for the owner; the
        # rest of the round is still copied.
        allowed = (*areas, "known-good") if solution is not None else areas
        refused = sorted(limits.area_changes(originals["seed"], workspace / "seed", "seed/")
                         + (limits.area_changes(solution, workspace / "known-good", "known-good/")
                            if solution is not None else [])
                         + limits.extra_entries(workspace, allowed))
        try:
            drafted = {name: limits.tree(workspace / name) for name in ("plan", "checks")}
            require(drafted["plan"], "QA removed plan/")
            reviewed_contract(workspace / "plan", drafted["plan"], drafted["checks"])
        except (BuilderError, OSError) as exc:  # kept, never lost: the next round resumes it with the problem
            keep = True
            limits.keep_refused_round(runner, brain, "qa", directory, log, session, inputs, f"- {exc}",
                                      f"QA's round (brain {brain.name})")
        changed = sorted(f"{area}/{path}" for area in drafted
                         for path in originals[area].keys() | drafted[area].keys()
                         if originals[area].get(path) != drafted[area].get(path)
                         and (drafted[area].get(path) or originals[area].get(path))[0] is not None)
        for area in drafted:
            require(inventory(runner.root / area) == originals[area],
                    f"{area}/ changed in the run while QA drafted; nothing was copied")
        refused_kept = limits.keep_refused(runner, "qa", workspace, refused)
        if changed:
            for area, draft in drafted.items():
                if originals[area] == draft:
                    continue
                staged = directory / ("staged-" + area)
                if (workspace / area).is_dir():
                    copy_tree(workspace / area, staged)
                else:
                    staged.mkdir()
                require(inventory(staged) == draft, "The draft changed while it was copied")
                old = directory / ("old-" + area)
                os.replace(runner.root / area, old)
                os.replace(staged, runner.root / area)
    finally:
        if not keep:
            shutil.rmtree(directory, ignore_errors=True)
    result = {"role": "qa", "brain": brain.name, "changed": changed, "report": said[-DRAFT_LIMIT:], "depth": depth,
              "next": "Run review to see what changed on the plan sheet, then review-plan and prove-checks"
              if changed else "QA changed nothing"}
    if refused:
        result.update(refused=refused, refused_kept=refused_kept)
        result["next"] += (f". Refused and not copied (outside plan/ and checks/): {', '.join(refused)}; what QA "
                           f"wrote there is kept in {refused_kept}")
    if notes:
        result["limit_notes"] = notes
    return result


__all__ = ["apply_patch", "approval_proof", "draft_checks", "prove", "prove_tree", "sheet_lines", "variants"]
