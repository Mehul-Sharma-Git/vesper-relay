"""A worker's dependencies, prepared by Vesper before the worker starts (owner, 12 Dec 2026; P4-G finding 94).

Workers have no network (the sandbox lets a brain reach only its own API), and build setup may not
change a lockfile, so before this no job could add a package the owner approved, remove one the owner
declined, or even have the seed's packages installed to run its own tests. Now, before each worker
attempt, Vesper (no AI) runs setup commands in the worker's copy, with network to the package
registries only (a setup job, like build setup):

    Node  a job that owns package.json removes the direct packages no accepted decision approves,
          adds the approved packages of the decisions the job depends on, and installs (the
          lockfile changes in the candidate, which then goes through scope, dependency checks,
          frozen build setup, gates and review as before); any other job installs from the lockfile
    Go    the approved modules of the decisions the job depends on are fetched, with what they
          need, into the run's module cache; the worker reads that cache offline as its module
          proxy (GOPROXY=file://...), so `go get` of an approved module works with no network

The worker gets the cache read-only. The AI never reaches a registry.
"""
import json
import re
import tempfile
from pathlib import Path

from .runner import launch_command, read_tail

DEV_DECISIONS = ("tooling", "tests")  # their packages go to devDependencies
NODE_FIELDS = ("dependencies", "devDependencies", "optionalDependencies")
GO_MODULE = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)+/[^\s@]+")
TIMEOUT = 900
WORKER_CACHE_ENV = (("GOMODCACHE", "/cache/go-mod"), ("GOPROXY", "file:///cache/go-mod/cache/download"),
                    ("GOSUMDB", "off"), ("GOFLAGS", "-mod=mod"), ("GOTOOLCHAIN", "local"),
                    ("GOCACHE", "/tmp/cache/go-build"), ("PNPM_STORE_DIR", "/cache/pnpm-store"),
                    ("npm_config_store_dir", "/cache/pnpm-store"))


def accepted(bundle):
    """The decisions the owner answered (P4-T14): every decision whose record is not open."""
    manifest = (bundle.get("planning") or {}).get("manifest") or {}
    decisions = manifest.get("decisions") if manifest.get("version", 1) >= 2 else None
    return [item for item in decisions or () if isinstance(item, dict) and item.get("record") != "open"]


def is_go(name):
    return bool(GO_MODULE.fullmatch(name)) and not name.startswith("@")


def owns(job, path):
    return any(path == item or path.startswith(item.rstrip("/") + "/") for item in job["paths"])


def plan(bundle, job, workspace):
    """{"node": [argv, ...], "go": [module, ...]}: what to run in the worker's copy before it starts."""
    decisions = accepted(bundle)
    approved = {name for item in decisions for name in item.get("packages") or () if not is_go(name)}
    mine = [item for item in decisions if job["id"] in (item.get("jobs") or ())]
    node = []
    manifest = Path(workspace) / "package.json"
    if manifest.is_file():
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except ValueError:
            data = {}
        direct = {name for field in NODE_FIELDS for name in (data.get(field) or {})}
        if decisions and owns(job, "package.json"):
            remove = sorted(direct - approved)
            dev = sorted({name for item in mine if item.get("id") in DEV_DECISIONS
                          for name in item.get("packages") or () if not is_go(name)} - direct)
            prod = sorted({name for item in mine if item.get("id") not in DEV_DECISIONS
                           for name in item.get("packages") or () if not is_go(name)} - direct - set(dev))
            node += [["pnpm", "remove", *remove]] if remove else []
            node += [["pnpm", "add", "--save-dev", *dev]] if dev else []
            node += [["pnpm", "add", *prod]] if prod else []
            node.append(["pnpm", "install"])
        else:
            node.append(["pnpm", "install", "--frozen-lockfile"])
    go = sorted({name for item in mine for name in item.get("packages") or () if is_go(name)})
    return {"node": node, "go": go}


def prepare(bundle, contract, job, workspace, *, launcher, directory, cache):
    """Run the plan as setup jobs (network open, the cache writable). Returns {ok, steps, cache, reason}."""
    steps = []
    todo = plan(bundle, job, workspace)
    if not todo["node"] and not todo["go"]:
        return {"ok": True, "steps": steps, "cache": None, "reason": ""}
    for name in ("go-mod", "pnpm-store"):
        (Path(cache) / name).mkdir(mode=0o700, parents=True, exist_ok=True)
    logs = Path(directory) / "dependencies"
    logs.mkdir(exist_ok=True)
    gate_env = contract.get("gate_env", ())

    def run(command, where):
        log = logs / f"step-{len(steps) + 1}.log"
        with tempfile.TemporaryDirectory(dir=directory, prefix="deps-home-") as home:
            code = launch_command("setup", command, where, home, log, launcher, TIMEOUT, gate_env,
                                  dependencies=cache, extra_env={"GOFLAGS": "-modcacherw"})
        steps.append({"command": command, "exit_code": code, "log": str(log)})
        if code != 0:
            return f"Preparing {job['id']}'s dependencies: {' '.join(command)} exited {code}\n{read_tail(log)}"
        return ""

    for command in todo["node"]:
        problem = run(command, Path(workspace))
        if problem:
            return {"ok": False, "steps": steps, "cache": cache, "reason": problem}
    if todo["go"]:
        scratch = Path(directory) / "go-prefetch"
        scratch.mkdir(exist_ok=True)
        (scratch / "go.mod").write_text("module vesper.prefetch\n\ngo 1.21\n", encoding="utf-8")
        problem = run(["go", "get", *(f"{name}@latest" for name in todo["go"])], scratch)
        if problem:
            return {"ok": False, "steps": steps, "cache": cache, "reason": problem}
    return {"ok": True, "steps": steps, "cache": cache, "reason": ""}
