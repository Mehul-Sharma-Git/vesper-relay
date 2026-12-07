"""Starter seeds for `vesper start --mode build --seed NAME` (P4-T8).

A seed is a small working project in seeds/<name>/ and its manifest seeds/<name>.json:

    {"description": "...", "build": {"ignore": [...], "setup": [[...]]}, "checks": [command gates],
     "decisions": [{"id": "framework", "choice": "Vite + React", "packages": ["vite", ...]}, ...]}

`start` copies the project into the run's seed/ and drafts plan/contract.json with the manifest's
build step and command gates, which the planner then assigns to jobs. The decisions are the choices
the seed presumes (P4-T14): `start` drafts each as an open owner decision marked "seed": true in
plan/planning.json, and every direct dependency the seed has belongs to one of them. Each gate passes on the
seed as shipped, inside the sandbox, and the seed's .github/workflows/ci.yml runs the same
commands (team/knowledge/technical-lead/ci.md).
"""
import json
from pathlib import Path

from .contracts import (
    BuilderError,
    inventory,
    nonempty,
    require,
    validate_build,
    validate_check,
)

SEEDS = Path(__file__).resolve().parents[1] / "seeds"
FIELDS = {"description", "build", "checks", "decisions"}


def names():
    """Every seed with both its folder and its manifest, sorted."""
    return tuple(sorted(path.stem for path in SEEDS.glob("*.json") if (SEEDS / path.stem).is_dir()))


def manifest(name):
    """The checked manifest of one seed."""
    require(name in names(), f"Unknown seed {name!r}; choose one of: {', '.join(names())}")
    try:
        data = json.loads((SEEDS / f"{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BuilderError(f"Seed {name}: unreadable manifest: {exc}") from exc
    require(isinstance(data, dict) and set(data) == FIELDS,
            f"Seed {name}: the manifest needs exactly {', '.join(sorted(FIELDS))}")
    require(nonempty(data["description"]), f"Seed {name}: the manifest needs a description")
    validate_build(data["build"], {})
    checks = data["checks"]
    require(isinstance(checks, list) and checks and all(isinstance(item, dict) and nonempty(item.get("id"))
                                                         for item in checks),
            f"Seed {name}: the manifest needs a list of command gates, each with an id")
    require(len({item["id"] for item in checks}) == len(checks), f"Seed {name}: gate IDs repeat")
    for item in checks:
        require("command" in item, f"Seed {name}: gate {item['id']} must be a command gate")
        validate_check(item, {})
    check_decisions(name, data["decisions"])
    return data


def check_decisions(name, decisions):
    """The choices a seed presumes: each {"id", "choice", "packages"}, ids and packages unique."""
    from .dependencies import valid_package
    from .planning import DECISION_ID
    require(isinstance(decisions, list) and decisions,
            f"Seed {name}: the manifest lists the decisions it presumes, each {{id, choice, packages}}")
    for item in decisions:
        require(isinstance(item, dict) and set(item) == {"id", "choice", "packages"}
                and isinstance(item["id"], str) and DECISION_ID.fullmatch(item["id"]) and nonempty(item["choice"])
                and isinstance(item["packages"], list) and all(valid_package(package) for package in item["packages"]),
                f"Seed {name}: each decision is {{id, choice, packages}} with a decision id, a choice and package names")
    ids = [item["id"] for item in decisions]
    packages = [package for item in decisions for package in item["packages"]]
    require(len(ids) == len(set(ids)) and len(packages) == len(set(packages)),
            f"Seed {name}: a decision id or a package repeats; each package belongs to one decision")


def draft_decisions(data):
    """The seed's decisions as plan/planning.json drafts them: open, marked seed, the seed's choice
    recommended. The planner adds the jobs and the alternatives; the owner answers each."""
    return [{"id": item["id"], "record": "open", "jobs": [], "seed": True, "recommended": item["choice"],
             "packages": list(item["packages"])} for item in data["decisions"]]


def place(name, target):
    """Copy the seed's files into an empty target (the run's seed/); returns the manifest."""
    from .runner import copy_tree
    data = manifest(name)
    source = SEEDS / name
    files = inventory(source)
    require(target.is_dir() and not any(target.iterdir()), f"Seed {name}: the run's seed/ must be empty")
    target.rmdir()
    copy_tree(source, target)
    require(inventory(target) == files, f"Seed {name}: the copy differs from seeds/{name}/")
    return data
