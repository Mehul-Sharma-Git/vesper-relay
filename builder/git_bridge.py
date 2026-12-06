"""Materialize a Git baseline and deliver a guarded patch to its checkout."""
import os
import shutil
import stat
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

from .contracts import BuilderError, inventory, require, safe_path


def git(cwd, *args, data=None, valid=(0,), index_file=None):
    overrides = {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                 "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT"}
    env = {key: value for key, value in os.environ.items() if key not in overrides}
    if index_file is not None:
        env["GIT_INDEX_FILE"] = str(index_file)
    try:
        result = subprocess.run(["git", "--literal-pathspecs", "-C", str(cwd), *args],
                                input=data, capture_output=True, timeout=120, env=env, check=False)
    except FileNotFoundError as exc:
        raise BuilderError("Git is required for repository mode") from exc
    except subprocess.TimeoutExpired as exc:
        raise BuilderError("A local Git operation timed out") from exc
    if result.returncode not in valid:
        raise BuilderError(result.stderr.decode(errors="replace").strip() or "Local Git operation failed")
    return result.stdout


def repository(path):
    root = Path(git(path, "rev-parse", "--show-toplevel").decode().strip()).resolve()
    commit = git(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    return {"path": str(root), "commit": commit}


def tree_entries(repo, revision):
    output = git(repo, "ls-tree", "-r", "-z", revision)
    entries = []
    for entry in output.split(b"\0"):
        if not entry:
            continue
        header, name = entry.split(b"\t", 1)
        mode, kind, object_id = header.decode().split()
        path = safe_path(name.decode("utf-8"))
        require(kind == "blob" and mode in {"100644", "100755"},
                f"Repository baseline has a symlink, submodule, or unsupported file: {path}")
        entries.append((path, object_id, mode))
    return entries


def git_file_entries(repo, revision):
    return {path: (sha256(git(repo, "cat-file", "blob", object_id)).hexdigest(), mode == "100755")
            for path, object_id, mode in tree_entries(repo, revision)}


def seed_repository(meta, destination):
    repo = Path(meta["path"])
    for path, object_id, mode in tree_entries(repo, meta["commit"]):
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        require(not target.exists(), f"Git path collides on the local filesystem: {path}")
        target.write_bytes(git(repo, "cat-file", "blob", object_id))
        target.chmod(0o755 if mode == "100755" else 0o644)


def file_entries(contents):
    return {path: (entry[0], bool(entry[1] & stat.S_IXUSR))
            for path, entry in contents.items() if entry[0] is not None}


def change(runner, state, meta):
    require(runner.status()["status"] == "complete", "Finish verification before reviewing a Git patch")
    before = runner.control / "snapshots" / state["approval_id"]
    # The accepted snapshot plus the approved plan's decision records under docs/adr/ (P4-T7), so the
    # reviewed patch and its digest cover the records too.
    after = runner.delivery(state)
    require(inventory(before) == state["bundle"]["seed"], "Original Git baseline has changed")
    before_entries, after_entries = state["bundle"]["seed"], inventory(after)
    old, new = file_entries(before_entries), file_entries(after_entries)
    paths = sorted(name for name in old.keys() | new.keys() if old.get(name) != new.get(name))
    require(paths, "Verified snapshot has no Git file changes")
    with tempfile.TemporaryDirectory(prefix="vesper-patch-") as temporary:
        stage = Path(temporary)
        shutil.copytree(before, stage / "before", symlinks=True)
        shutil.copytree(after, stage / "after", symlinks=True)
        require(inventory(stage / "before") == before_entries and inventory(stage / "after") == after_entries,
                "Snapshot changed while preparing the patch")
        patch = git(stage, "diff", "--no-index", "--no-ext-diff", "--no-textconv",
                    "--no-renames", "--no-color", "--src-prefix=a/", "--dst-prefix=b/",
                    "--binary", "--", "before", "after", valid=(0, 1))
    require(patch, "Git could not produce a patch")
    return patch, {"repository": meta["path"], "base": meta["commit"], "files": paths,
                   "digest": sha256(patch).hexdigest()}


def apply_change(runner, state, meta, approved_digest):
    patch, summary = change(runner, state, meta)
    require(approved_digest == summary["digest"], "Patch digest changed. Review the patch again.")
    repo = Path(meta["path"])
    require(repository(repo) == meta, "Repository HEAD changed. Start a new run from the current baseline.")
    # Human-only (P2-T2): the owner confirms on the patch sheet first, and every check below runs
    # after that, so an edit made while the confirmation was open is refused, never merged.
    from .approvals import confirm, keep, repository_store
    from .sheets import patch_sheet
    head = git(repo, "symbolic-ref", "--quiet", "--short", "HEAD", valid=(0, 1)).decode().strip()
    sheet = patch_sheet(repository_store(), str(repo), head or f"detached at {meta['commit'][:12]}", summary,
                        runner.control / "snapshots" / state["approval_id"], runner.delivery(state), state)
    confirmation = confirm("apply-patch", str(repo), summary["digest"], sheet)
    require(repository(repo) == meta, "Repository HEAD changed while the patch was being confirmed")
    old = file_entries(state["bundle"]["seed"])
    require(not any(Path(name).name == ".gitattributes" for name in summary["files"]),
            "Apply a Git attributes change manually after reviewing the patch")
    paths = b"".join(name.encode() + b"\0" for name in summary["files"])
    attributes = git(repo, "check-attr", "--all", "-z", "--stdin", data=paths).split(b"\0")
    conversions = {b"filter", b"text", b"eol", b"working-tree-encoding", b"ident"}
    for index in range(0, len(attributes) - 1, 3):
        path, attribute, value = attributes[index:index + 3]
        plain = (attribute not in conversions
                 or (attribute == b"text" and value in {b"set", b"auto", b"unset"})
                 or (attribute == b"eol" and value == b"lf"))
        require(plain,
                f"Git conversion attribute {attribute.decode()} is active for {path.decode()}. "
                "Apply the reviewed patch manually.")
    staged = git(repo, "diff", "--cached", "--no-renames", "--name-only", "-z",
                 meta["commit"], "--").split(b"\0")
    for name in summary["files"]:
        target = repo / name
        encoded = name.encode()
        require(not any(encoded == path or encoded.startswith(path + b"/")
                        or path.startswith(encoded + b"/") for path in staged if path),
                f"Staged change overlaps the patch: {name}")
        require(not any((repo / parent).is_symlink() for parent in Path(name).parents),
                f"Linked parent overlaps the patch: {name}")
        if name not in old:
            require(not target.exists() and not target.is_symlink(), f"Local file overlaps the patch: {name}")
            continue
        require(target.is_file() and not target.is_symlink(), f"Local file overlaps the patch: {name}")
        entry = (sha256(target.read_bytes()).hexdigest(), bool(target.stat().st_mode & stat.S_IXUSR))
        require(entry == old[name], f"Local edit overlaps the patch: {name}")
    config = ("-c", "core.autocrlf=false", "-c", "core.eol=lf",
              "-c", "core.safecrlf=false", "-c", "apply.ignoreWhitespace=no")
    git(repo, *config, "apply", "-p2", "--whitespace=nowarn", "--check", "-", data=patch)
    require(repository(repo) == meta, "Repository HEAD changed while preparing the patch")
    git(repo, *config, "apply", "-p2", "--whitespace=nowarn", "-", data=patch)
    keep(repository_store(), confirmation)
    return {**summary, "applied": True}
