"""A worker's dependencies, prepared by Vesper before the worker starts (owner, 12 Dec 2026; P4-G finding 94).

Workers have no network (the sandbox lets a brain reach only its own API), and build setup may not
change a lockfile, so before this no job could add a package the owner approved, remove one the owner
declined, or even have the seed's packages installed to run its own tests. Now, before each worker
attempt in a sandbox, Vesper (no AI) runs `dependencies` jobs in the worker's copy. They reach only the
package registries, through the sandbox's egress proxy: the public npm registry and any registry a
decision names, proxy.golang.org with sum.golang.org and the storage host its downloads redirect to.

    Node  only when the contract's build setup uses pnpm, the copy has pnpm-lock.yaml and the build
          ignores node_modules. A job that owns package.json and the lockfile has removed what the
          dependency check (P4-T14) refuses as a plain direct dependency, gets the approved packages
          of the decisions it depends on added, and installs; any other job installs from the
          lockfile. The candidate then goes through scope, the dependency check, frozen build setup,
          the gates and review as before.
    Go    the approved modules of the decisions the job depends on are fetched, with what they
          need, into the run's module cache from a scratch module; the modules a copy's go.mod
          already requires are downloaded too. The worker reads the cache offline as its module
          proxy (GOPROXY=file://...), so `go get` of an approved module works with no network.

Nothing reads the copy's package-manager files with network while the dependency check refuses
anything in them other than a removable direct dependency (an override, an alias, a registry, a
pnpmfile, an unapproved Go module): such a copy, carried from a refused attempt, gets only the
scratch-module fetch, and the check sends the candidate back as before. The worker gets the cache
read-only; the AI never reaches a registry.
"""
import json
import re
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from .contracts import inventory
from .dependencies import NPM_FIELDS, PNPMFILES, Reader, approved, basename, unapproved

DEV_DECISIONS = ("tooling", "tests")  # their packages go to devDependencies
GO_MODULE = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)+/[^\s@]+")
# proxy.golang.org redirects larger module downloads to signed storage.googleapis.com URLs (checked live).
REGISTRY_HOSTS = ("registry.npmjs.org", "proxy.golang.org", "sum.golang.org", "storage.googleapis.com")
TIMEOUT = 900
WORKER_CACHE_ENV = (("GOMODCACHE", "/cache/go-mod"), ("GOPROXY", "file:///cache/go-mod/cache/download"),
                    ("GOSUMDB", "off"), ("GOFLAGS", "-mod=mod"), ("GOTOOLCHAIN", "local"),
                    ("GOCACHE", "/tmp/cache/go-build"), ("PNPM_STORE_DIR", "/cache/pnpm-store"),
                    ("pnpm_config_store_dir", "/cache/pnpm-store"), ("npm_config_store_dir", "/cache/pnpm-store"))
# P4-G finding 95, for every worker (with a cache or not): no lockfile check online before `pnpm run` after
# a worker edits package.json (it retried for minutes), and an install fails at once, not after retries.
# pnpm 10+ reads only pnpm_config_; npm_config_offline would also stop npx from fetching a worker's MCP
# server (P4-T2) through the registry its proxy allows.
WORKER_PNPM_ENV = (("pnpm_config_verify_deps_before_run", "false"), ("pnpm_config_offline", "true"))
OFFLINE_NOTE = ("\n\nVesper prepared what it could of this job's dependencies before you started. You have no "
                "network: a package or Go module that is not already installed or in the read-only cache cannot "
                "be fetched, so `pnpm install`, `pnpm add` and `go get` of anything new fail at once, while "
                "`pnpm run`, `pnpm exec` and Go builds use what is there. Editing package.json scripts is fine; "
                "a package the plan's decisions do not approve is refused by the dependency check anyway.\n")
SKIPPED_NOTE = ("\n\nVesper did not install this job's packages before you started: {reason}. You have no network: "
                "`pnpm install`, `pnpm add` and `go get` of anything new fail at once, while `pnpm run` and "
                "`pnpm exec` use what is already in your copy. A package the plan's decisions do not approve is "
                "refused by the dependency check anyway.\n")
DIRECT = frozenset(f"package.json {field}" for field in NPM_FIELDS)


def accepted(bundle):
    """The decisions the owner answered (P4-T14): every decision whose record is not open."""
    manifest = (bundle.get("planning") or {}).get("manifest") or {}
    decisions = manifest.get("decisions") if manifest.get("version", 1) >= 2 else None
    return [item for item in decisions or () if isinstance(item, dict) and item.get("record") != "open"]


def is_go(name):
    return bool(GO_MODULE.fullmatch(name)) and not name.startswith("@")


def owns(job, path):
    return any(path == item or path.startswith(item.rstrip("/") + "/") for item in job["paths"])


def refused(bundle, workspace, files, baseline, git_mode):
    """(removable direct packages, any other refusal) of the dependency check (P4-T14) on the copy,
    judged item by item: a plain direct dependency is removable; anything else the check refuses
    (an override, an alias, a source, a registry, a pnpmfile, an unreadable file, a Go module), even
    of the same package, is another refusal."""
    allowed = approved((bundle.get("planning") or {}).get("manifest"))
    if allowed is None:
        return [], False
    packages, registries = allowed
    base_root, base_files = baseline
    before = set()
    if git_mode:
        before = {key for key, _ in unapproved(Reader(Path(base_root), base_files).read(), packages, registries,
                                               base_files)}
    removable, other = set(), False
    for item in Reader(Path(workspace), files).read():
        for key, _ in unapproved([item], packages, registries, files):
            if key in before:
                continue
            kind, subject, where = item
            if kind == "npm" and where in DIRECT:
                removable.add(subject)
            else:
                other = True
    other = other or any(digest is not None and basename(name) in PNPMFILES
                         and base_files.get(name, [None])[0] != digest for name, (digest, _) in files.items())
    return sorted(removable), other


def uses_pnpm(contract):
    return any(command and command[0] == "pnpm" for command in contract.get("build", {}).get("setup", ()))


def plan(bundle, contract, job, workspace, *, baseline, git_mode=False):
    """{"node": [argv, ...], "go": [module, ...], "go_dirs": [folder, ...], "skipped": reason}."""
    decisions = accepted(bundle)
    mine = [item for item in decisions if job["id"] in (item.get("jobs") or ())]
    go = sorted({name for item in mine for name in item.get("packages") or () if is_go(name)})
    result = {"node": [], "go": go, "go_dirs": [], "skipped": ""}
    workspace = Path(workspace)
    ignore = tuple(contract.get("build", {}).get("ignore", ()))
    files = inventory(workspace, ignore)
    removable, other = refused(bundle, workspace, files, baseline, git_mode)
    if other:
        result["skipped"] = ("the dependency check refuses more than a direct package in this copy, so its "
                             "package-manager files were not read with network")
        return result
    result["go_dirs"] = sorted(str(Path(name).parent) for name, (digest, _) in files.items()
                               if digest is not None and basename(name) == "go.mod" and owns(job, name))
    if not ((workspace / "package.json").is_file() and (workspace / "pnpm-lock.yaml").is_file()
            and uses_pnpm(contract) and "node_modules" in ignore):
        return result
    try:
        data = json.loads((workspace / "package.json").read_text(encoding="utf-8"))
    except ValueError:
        data = {}
    tables = [data.get(field) or {} for field in NPM_FIELDS] if isinstance(data, dict) else []
    direct = {name for table in tables if isinstance(table, dict) for name in table}
    specs = {spec for table in tables if isinstance(table, dict) for spec in table.values() if isinstance(spec, str)}

    def present(name):
        """Already a dependency: by its key, as a spec (an approved source), or as an alias's target."""
        return name in direct or name in specs or any(spec == f"npm:{name}" or spec.startswith(f"npm:{name}@")
                                                      for spec in specs)
    if decisions and owns(job, "package.json") and owns(job, "pnpm-lock.yaml"):
        def wanted(dev):
            return {name for item in mine if (item.get("id") in DEV_DECISIONS) == dev
                    for name in item.get("packages") or () if not is_go(name) and not present(name)}
        dev = sorted(wanted(True))
        prod = sorted(wanted(False) - set(dev))
        result["node"] += [["pnpm", "remove", *removable]] if removable else []
        result["node"] += [["pnpm", "add", "--save-dev", *dev]] if dev else []
        result["node"] += [["pnpm", "add", *prod]] if prod else []
        result["node"].append(["pnpm", "install"])
    else:
        result["node"].append(["pnpm", "install", "--frozen-lockfile"])
    return result


def hosts(bundle):
    """The registries a dependencies job may reach: the public ones and any a decision names."""
    named = []
    for item in accepted(bundle):
        for url in item.get("registries") or ():
            host = urlsplit(url).hostname if isinstance(url, str) else None
            if host and host not in named:
                named.append(host)
    return (*REGISTRY_HOSTS, *named)


def prepare(bundle, contract, job, workspace, *, launcher, directory, cache, baseline, git_mode=False):
    """Run the plan in the sandbox (egress to the registries only, the cache writable).
    Returns {ok, steps, cache, reason, skipped}. Does nothing outside a sandbox or for a repair."""
    from .runner import read_tail
    from .sandbox import Sandbox, command_job
    steps = []
    done = {"ok": True, "steps": steps, "cache": None, "reason": "", "skipped": ""}
    if not isinstance(launcher, Sandbox) or "repair" in bundle:
        return done
    todo = plan(bundle, contract, job, workspace, baseline=baseline, git_mode=git_mode)
    done["skipped"] = todo["skipped"]
    if not (todo["node"] or todo["go"] or todo["go_dirs"]):
        return done
    for name in ("go-mod", "pnpm-store"):
        (Path(cache) / name).mkdir(mode=0o700, parents=True, exist_ok=True)
    logs = Path(directory) / "dependencies"
    logs.mkdir(exist_ok=True)
    allowed = hosts(bundle)

    def run(command, where):
        log = logs / f"step-{len(steps) + 1}.log"
        job_spec = command_job("dependencies", command, where, dependencies=cache,
                               gate_env=contract.get("gate_env", ()), extra={"GOFLAGS": "-modcacherw"},
                               hosts=allowed)
        code = launcher.run(job_spec, input_text="", log=log, timeout=TIMEOUT)
        steps.append({"command": command, "exit_code": code, "log": str(log)})
        if code != 0:
            return f"Preparing {job['id']}'s dependencies: {' '.join(command)} exited {code}\n{read_tail(log)}"
        return ""

    for command in todo["node"]:
        problem = run(command, Path(workspace))
        if problem:
            return {**done, "ok": False, "cache": cache, "reason": problem}
    for folder in todo["go_dirs"]:
        problem = run(["go", "mod", "download"], Path(workspace) / folder)
        if problem:
            return {**done, "ok": False, "cache": cache, "reason": problem}
    if todo["go"]:
        with tempfile.TemporaryDirectory(dir=directory, prefix="go-prefetch-") as scratch:
            (Path(scratch) / "go.mod").write_text("module vesper.prefetch\n\ngo 1.21\n", encoding="utf-8")
            problem = run(["go", "get", *(f"{name}@latest" for name in todo["go"])], Path(scratch))
        if problem:
            return {**done, "ok": False, "cache": cache, "reason": problem}
    return {**done, "cache": cache}
