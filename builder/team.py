"""The portable role catalog used by both provider adapters."""

from pathlib import Path

from .contracts import fingerprint, nonempty, require
from .knowledge import pack, tree

ROOT = Path(__file__).resolve().parents[1] / "team"
# The tools a role may use; each brain adapter translates them into its own flags. Shell is
# granted only inside a real sandbox backend (builder.brains.tools); reviewers and consultants
# never get edit or write, whatever this table says.
TOOLS = ("read", "edit", "write", "search", "shell")
WRITER_TOOLS = TOOLS
REVIEWER_TOOLS = ("read", "search", "shell")
CONSULT_TOOLS = ("read", "search")
# Core skills every role loads ahead of its own default (P3-T1, P3-T1b): claim labels and
# self-critique. They are part of each role's revision, so a frozen run keeps the version it had.
SHARED_SKILLS = ("critical-thinking",)
# Each role: (access, its core skills, optional skills, tools). The first core skill is the role's
# default; P4-T6 gives the planner and the tech lead a second, owner-decisions. A role whose core
# is one skill keeps the revision it had before core skills became a tuple.
PROFILES = {
    "planner": ("consult", ("discovery", "owner-decisions"), (), CONSULT_TOOLS),
    "designer": ("consult", ("interaction-design",), ("webgl-motion",), CONSULT_TOOLS),
    "frontend": ("write", ("frontend-delivery",), ("react", "webgl-motion", "vite-app", "astro-site",
                                                   "storybook-components", "web-performance"), WRITER_TOOLS),
    "backend": ("write", ("backend-delivery",), ("go-delivery", "sqlite", "postgres"), WRITER_TOOLS),
    "qa": ("consult", ("acceptance-evidence",), ("react", "sqlite", "postgres", "webgl-motion"), CONSULT_TOOLS),
    "reviewer": ("review", ("candidate-review",), ("security-diff",), REVIEWER_TOOLS),
    "technical-lead": ("consult", ("interface-coordination", "owner-decisions"),
                       ("sqlite", "postgres", "security-diff"), CONSULT_TOOLS),
}


def catalog():
    return {role: {"access": access, "default_skill": core[0], "core_skills": [*SHARED_SKILLS, *core],
                   "optional_skills": list(extra), "tools": list(granted)}
            for role, (access, core, extra, granted) in PROFILES.items()}


def tools(role):
    """The role's tool list. It stays out of the role's revision: the revision fingerprints what
    the brain reads, and the grant is the runner's policy."""
    require(isinstance(role, str) and role in PROFILES, f"Unknown team role: {role}")
    return PROFILES[role][3]


def profile(role, selected=()):
    require(isinstance(role, str) and role in PROFILES, f"Unknown team role: {role}")
    access, core, extra, _ = PROFILES[role]
    require(isinstance(selected, (list, tuple)) and all(isinstance(item, str) for item in selected),
            f"Invalid skills for {role}")
    require(len(selected) == len(set(selected)), f"Duplicate skills for {role}")
    for skill in selected:
        require(skill in extra, f"Skill {skill} is unavailable for {role}")
    result = {
        "role": role, "access": access,
        "instructions": (ROOT / "roles" / (role + ".md")).read_text(encoding="utf-8"),
        "skills": {skill: (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
                   for skill in (*SHARED_SKILLS, *core, *selected)},
    }
    # The role's knowledge pack (P3-T2) is part of its revision, so an approval binds the exact
    # knowledge used. A role without a pack keeps the revision it had before packs existed.
    files = pack(role, ROOT / "knowledge")
    if files:
        result["knowledge"] = files
    return {**result, "revision": fingerprint(result)}


def freeze_team(contract):
    require(type(contract["team"]) is int and contract["team"] == 1, "Unsupported team contract version")
    jobs = {}
    for job in contract["jobs"]:
        selected = profile(job["role"], job.get("skills", []))
        require(selected["access"] == "write", f"Role {job['role']} is not a writing role")
        require(job.get("review", "standard") in ("standard", "security"),
                f"Unsupported review level for {job['id']}")
        jobs[job["id"]] = selected
    frozen = {"jobs": jobs, "reviewer": profile("reviewer"),
              "security_reviewer": profile("reviewer", ["security-diff"])}
    # P4-T3: the designer reviews every frontend candidate before the code reviewer does.
    if any(job["role"] == "frontend" for job in contract["jobs"]):
        frozen["designer"] = profile("designer")
    # Every role's pack as approved (P3-T2): mounted at /knowledge for workers and reviewers.
    packs = tree(ROOT / "knowledge")
    if packs:
        frozen["knowledge"] = packs
    return frozen


def render(profile_data):
    text = [f"## Specialist role: {profile_data['role']}", profile_data["instructions"]]
    for skill, instructions in profile_data["skills"].items():
        text.extend((f"## Skill: {skill}", instructions))
    return "\n\n".join(text)


# plan/design.json's fields that must each be a non-empty string; the designer's prompt names them
# (P5-T22a's live smoke: a designer told nothing wrote browser_evidence as a list).
DESIGN_BRIEF = ("audience", "primary_task", "representative_content", "chosen", "reason", "avoid")
DESIGN_TEXT = (*DESIGN_BRIEF, "narrow", "wide", "focus", "motion", "browser_evidence")


def validate_design(spec, artifacts=None):
    """plan/design.json: the brief, two to four directions that differ in composition, one chosen.
    ``artifacts`` ((plan folder, its inventory)) also requires the designer's plan/design/ files
    (P4-T2): a build or design run with a frontend job passes it."""
    require(isinstance(spec, dict) and all(nonempty(spec.get(key)) for key in DESIGN_BRIEF),
            "Design brief needs audience, task, real content, a chosen direction, rationale, and patterns to avoid")
    options = spec.get("directions")
    require(isinstance(options, list) and 2 <= len(options) <= 4 and all(
        isinstance(item, dict) and all(nonempty(item.get(key)) for key in
                                      ("name", "composition", "benefit", "tradeoff")) for item in options),
        "Compare two to four visual directions with composition, benefit, and tradeoff")
    names = {item["name"] for item in options}
    compositions = {item["composition"].strip().casefold() for item in options}
    require(len(names) == len(options) == len(compositions) and spec["chosen"] in names,
            "Each design direction needs a distinct name and composition, with one selected")
    for key in DESIGN_TEXT[len(DESIGN_BRIEF):]:
        require(nonempty(spec.get(key)), f"Design brief is missing {key}")
    states = spec.get("states")
    require(isinstance(states, dict) and states and all(nonempty(value) for value in states.values()),
            "Describe the applicable interaction states")
    if artifacts is not None:
        from .design import check_artifacts
        check_artifacts(*artifacts, spec)
