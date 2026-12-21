"""Designer tools and design artifacts (P4-T2).

A build or design run with a frontend job carries the designer's work under ``plan/design/``,
locked by the approval digest like every plan file:

    brief.json            3 adjectives, sites loved (2-3) and disliked, audience, must-avoid, brand assets
    references/           the owner's screenshots and links
    directions/<name>/    wireframe.html, mock.html and rendered PNGs, one folder per direction
                          in plan/design.json (2-4, differing in composition)
    tokens.json           W3C design tokens (DTCG format): color, type, spacing, radius, shadow, motion
    components.json       {"components": {Name: {source, variants, sizes, states}}}
    motion.json           {"interactions": {name: {duration, easing, reduced_motion}}}
    screens/<screen>.html hi-fi mocks of the chosen direction, regions marked with data-region ids

`draft-design` runs the designer as a writer over a copy of plan/ (seed/ and the design kit
read-only) before approval; what it changes in plan/design/ and plan/design.json replaces the
run's copy, so the owner reviews it like any plan change. `vesper render` screenshots a page or
URL at each width and colour scheme with Playwright, inside the sandbox.
"""
import json
import math
import os
import re
import shutil
import sys
import tempfile
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from .contracts import BuilderError, inventory, nonempty, require, reviewed_text

KIT = Path(__file__).resolve().parents[1] / "team" / "design-kit"
SOURCES = ("shadcn", "kokonut", "bklit", "react-aria", "custom")
TOKEN_GROUPS = ("color", "type", "spacing", "radius", "shadow", "motion")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
DIRECTION_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}")
REGION = re.compile(r"""data-region\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))""")


def fail(name, message):
    raise BuilderError(f"plan/design/{name}: {message}")


# --- W3C design tokens (Design Tokens Community Group format) -----------------------------------

TOKEN_TYPES = ("color", "dimension", "fontFamily", "fontWeight", "duration", "cubicBezier", "number",
               "strokeStyle", "border", "transition", "shadow", "gradient", "typography")
GROUP_PROPERTIES = ("$type", "$description", "$extensions", "$deprecated")
TOKEN_PROPERTIES = ("$value", "$type", "$description", "$extensions", "$deprecated")
ALIAS = re.compile(r"\{([^{}]+)\}")
HEX = re.compile(r"#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})")
COLOR_SPACES = ("srgb", "srgb-linear", "hsl", "hwb", "lab", "lch", "oklab", "oklch", "display-p3",
                "a98-rgb", "prophoto-rgb", "rec2020", "xyz-d65", "xyz-d50")
FONT_WEIGHTS = ("thin", "hairline", "extra-light", "ultra-light", "light", "normal", "regular", "book",
                "medium", "semi-bold", "demi-bold", "bold", "extra-bold", "ultra-bold", "black", "heavy",
                "extra-black", "ultra-black")
STROKE_STYLES = ("solid", "dashed", "dotted", "double", "groove", "ridge", "outset", "inset")
COMPOSITE = {"border": ("color", "width", "style"), "transition": ("duration", "delay", "timingFunction"),
             "shadow": ("color", "offsetX", "offsetY", "blur", "spread"),
             "typography": ("fontFamily", "fontSize", "fontWeight", "letterSpacing", "lineHeight")}
# The type each part of a composite value holds.
PARTS = {"border": {"color": "color", "width": "dimension", "style": "strokeStyle"},
         "transition": {"duration": "duration", "delay": "duration", "timingFunction": "cubicBezier"},
         "shadow": {"color": "color", "offsetX": "dimension", "offsetY": "dimension", "blur": "dimension",
                    "spread": "dimension"},
         "typography": {"fontFamily": "fontFamily", "fontSize": "dimension", "fontWeight": "fontWeight",
                        "letterSpacing": "dimension", "lineHeight": "number"}}


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def unit_value(value, units, pattern):
    """A dimension or duration: the {value, unit} object of the 2025.10 format, or the older string."""
    if isinstance(value, dict):
        return set(value) == {"value", "unit"} and number(value["value"]) and value["unit"] in units
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def plain_value(kind, value):
    """True when a non-alias value fits its token type."""
    if kind == "color":
        if isinstance(value, str):
            return HEX.fullmatch(value) is not None
        return (isinstance(value, dict) and set(value) <= {"colorSpace", "components", "alpha", "hex"}
                and value.get("colorSpace") in COLOR_SPACES and isinstance(value.get("components"), list)
                and len(value["components"]) == 3
                and all(number(item) or item == "none" for item in value["components"])
                and (number(value.get("alpha", 1)) and 0 <= value.get("alpha", 1) <= 1)
                and ("hex" not in value or HEX.fullmatch(str(value["hex"])) is not None))
    if kind == "dimension":
        return unit_value(value, ("px", "rem"), r"-?\d+(\.\d+)?(px|rem)|0")
    if kind == "duration":
        return unit_value(value, ("ms", "s"), r"\d+(\.\d+)?(ms|s)")
    if kind == "fontFamily":
        return nonempty(value) or (isinstance(value, list) and value and all(nonempty(item) for item in value))
    if kind == "fontWeight":
        return (number(value) and 1 <= value <= 1000) or value in FONT_WEIGHTS
    if kind == "cubicBezier":
        return (isinstance(value, list) and len(value) == 4 and all(number(item) for item in value)
                and 0 <= value[0] <= 1 and 0 <= value[2] <= 1)
    if kind == "number":
        return number(value)
    if kind == "strokeStyle":
        return value in STROKE_STYLES or (isinstance(value, dict) and set(value) == {"dashArray", "lineCap"})
    if kind == "gradient":
        return isinstance(value, list) and value and all(
            isinstance(stop, dict) and set(stop) == {"color", "position"} for stop in value)
    return False


class Tokens:
    """One tokens.json, checked: every token has a resolvable type and a value of that type."""

    def __init__(self, data):
        require(isinstance(data, dict), "plan/design/tokens.json must hold a JSON object of token groups")
        # A file may link its format at the top (PR #87's note); nowhere else.
        if "$schema" in data:
            require(nonempty(data["$schema"]), "plan/design/tokens.json: $schema must be a URL string")
            data = {key: value for key, value in data.items() if key != "$schema"}
        self.tokens = {}   # dotted path -> (type or None, value)
        self.walk(data, (), None)
        for path in self.tokens:
            self.resolve(path, ())
        for path, (_, value) in self.tokens.items():
            self.check(path, self.resolve(path, ()), value)
        for group in TOKEN_GROUPS:
            require(group in data and any(path.startswith(group + ".") for path in self.tokens),
                    f"plan/design/tokens.json needs a {group} group with at least one token "
                    "(groups: " + ", ".join(TOKEN_GROUPS) + ")")

    def walk(self, node, path, inherited):
        where = ".".join(path) or "the top level"
        require(isinstance(node, dict), f"plan/design/tokens.json: {where} must be a token or a group (an object)")
        is_token = "$value" in node
        allowed = TOKEN_PROPERTIES if is_token else GROUP_PROPERTIES
        for key in node:
            require(isinstance(key, str) and key, f"plan/design/tokens.json: empty name under {where}")
            if key.startswith("$"):
                require(key in allowed, f"plan/design/tokens.json: {where} has unknown property {key} "
                                        f"(a {'token' if is_token else 'group'} may hold " + ", ".join(allowed) + ")")
            else:
                require(not is_token, f"plan/design/tokens.json: token {where} cannot also hold {key}")
                require(not any(character in key for character in "{}."),
                        f"plan/design/tokens.json: name {'.'.join((*path, key))} may not contain '{{', '}}' or '.'")
        kind = node.get("$type", inherited)
        if "$type" in node:
            require(node["$type"] in TOKEN_TYPES, f"plan/design/tokens.json: {where} has unknown $type "
                                                  f"{node['$type']!r} (use " + ", ".join(TOKEN_TYPES) + ")")
        if is_token:
            self.tokens[".".join(path)] = (kind, node["$value"])
            return
        for key, child in node.items():
            if not key.startswith("$"):
                self.walk(child, (*path, key), kind)

    def alias(self, value):
        found = ALIAS.fullmatch(value) if isinstance(value, str) else None
        return found.group(1) if found else None

    def resolve(self, path, seen):
        """The token's type: its own or inherited, else its alias target's."""
        require(path not in seen, "plan/design/tokens.json: circular alias " + " -> ".join((*seen, path)))
        kind, value = self.tokens[path]
        target = self.alias(value)
        if target is not None:
            require(target in self.tokens, f"plan/design/tokens.json: {path} refers to {{{target}}}, "
                                           "which is not a token")
            resolved = self.resolve(target, (*seen, path))
            require(kind is None or kind == resolved,
                    f"plan/design/tokens.json: {path} is {kind} but refers to {{{target}}}, a {resolved}")
            return resolved
        require(kind is not None, f"plan/design/tokens.json: {path} has no $type (set it on the token or a group)")
        return kind

    def check(self, path, kind, value):
        if self.alias(value) is not None:
            return
        self.value(path, kind, value)

    def value(self, path, kind, value):
        """A value of ``kind``, which may itself be (or, for composites, contain) aliases."""
        target = self.alias(value)
        if target is not None:
            require(target in self.tokens, f"plan/design/tokens.json: {path} refers to {{{target}}}, "
                                           "which is not a token")
            actual = self.resolve(target, ())
            require(actual == kind, f"plan/design/tokens.json: {path} needs a {kind} but {{{target}}} is a {actual}")
            return
        if kind in COMPOSITE:
            items = value if kind == "shadow" and isinstance(value, list) and value else [value]
            for item in items:
                require(isinstance(item, dict), f"plan/design/tokens.json: {path} needs a {kind} object")
                missing = [part for part in COMPOSITE[kind] if part not in item]
                require(not missing, f"plan/design/tokens.json: {path} ({kind}) is missing " + ", ".join(missing))
                extra = set(item) - set(COMPOSITE[kind]) - ({"inset"} if kind == "shadow" else set())
                require(not extra, f"plan/design/tokens.json: {path} ({kind}) has unknown part "
                                   + ", ".join(sorted(extra)))
                for part, part_kind in PARTS[kind].items():
                    self.value(f"{path}.{part}", part_kind, item[part])
                if kind == "shadow" and "inset" in item:
                    require(type(item["inset"]) is bool, f"plan/design/tokens.json: {path}.inset must be true or false")
            return
        require(plain_value(kind, value), f"plan/design/tokens.json: {path} holds {json.dumps(value)[:80]}, "
                                          f"which is not a valid {kind} value")


def validate_tokens(data):
    return Tokens(data)


# --- the other artifacts -------------------------------------------------------------------------

def strings(value, low=1, high=None):
    return (isinstance(value, list) and low <= len(value) <= (high or len(value))
            and all(nonempty(item) for item in value))


def validate_brief(data):
    name = "brief.json"
    require(isinstance(data, dict), f"plan/design/{name} must hold a JSON object")
    adjectives = data.get("adjectives")
    if not (strings(adjectives, 3, 3) and len({item.strip().casefold() for item in adjectives}) == 3):
        fail(name, "adjectives needs three adjectives the owner chose")
    if not strings(data.get("sites_loved"), 2, 3):
        fail(name, "sites_loved needs two or three sites the owner loves")
    if not strings(data.get("sites_disliked"), 1, 3):
        fail(name, "sites_disliked needs at least one site the owner dislikes")
    if not nonempty(data.get("audience")):
        fail(name, "audience is missing")
    if not strings(data.get("must_avoid")):
        fail(name, "must_avoid needs at least one thing to avoid")
    if not strings(data.get("brand_assets", None), 0):
        fail(name, "brand_assets must list the owner's brand assets (an empty list when there are none)")


def validate_components(data):
    name = "components.json"
    items = data.get("components") if isinstance(data, dict) else None
    if not (isinstance(items, dict) and items):
        fail(name, 'needs {"components": {Name: {source, variants, sizes, states}}} with at least one component')
    for component, entry in items.items():
        if not (nonempty(component) and isinstance(entry, dict)):
            fail(name, f"component {component!r} needs an object")
        if entry.get("source") not in SOURCES:
            fail(name, f"component {component} has unknown source {entry.get('source')!r} "
                       "(use " + ", ".join(SOURCES) + ")")
        for key, low in (("variants", 1), ("sizes", 1), ("states", 1)):
            if not strings(entry.get(key), low):
                fail(name, f"component {component} needs {key}: a nonempty list of names")


def validate_motion(data, tokens):
    name = "motion.json"
    items = data.get("interactions") if isinstance(data, dict) else None
    if not (isinstance(items, dict) and items):
        fail(name, 'needs {"interactions": {name: {duration, easing, reduced_motion}}} with at least one entry')
    for interaction, entry in items.items():
        if not (nonempty(interaction) and isinstance(entry, dict)):
            fail(name, f"interaction {interaction!r} needs an object")
        for key, kind in (("duration", "duration"), ("easing", "cubicBezier")):
            value = entry.get(key)
            target = tokens.alias(value)
            if target is not None:
                if target not in tokens.tokens:
                    fail(name, f"{interaction}.{key} refers to {{{target}}}, which is not in tokens.json")
                if tokens.resolve(target, ()) != kind:
                    fail(name, f"{interaction}.{key} refers to {{{target}}}, which is not a {kind} token")
            elif not (plain_value(kind, value) or (key == "easing" and value in (
                    "linear", "ease", "ease-in", "ease-out", "ease-in-out"))):
                fail(name, f"{interaction}.{key} needs a {kind} value or a {{token}} reference")
        if not nonempty(entry.get("reduced_motion")):
            fail(name, f"{interaction}.reduced_motion needs the fallback under prefers-reduced-motion")


def screen_regions(name, text):
    ids = [next(group for group in found.groups() if group is not None) for found in REGION.finditer(text)]
    if not ids:
        fail(name, "a hi-fi screen marks its regions with data-region ids; none found")
    empty = [value for value in ids if not value.strip()]
    if empty:
        fail(name, "a data-region id is empty")
    repeated = sorted({value for value in ids if ids.count(value) > 1})
    if repeated:
        fail(name, "data-region ids must be unique in a screen; repeated: " + ", ".join(repeated))


def check_artifacts(plan_root, plans, spec, problems=None):
    """The required plan/design/ artifacts for a build or design run with a frontend job (P4-T2).
    With ``problems`` (a list) every failing check adds its message there instead of raising, so
    `draft-design` can hand the designer all of them at once (P5-T10)."""
    def step(check, *args):
        if problems is None:
            return check(*args)
        try:
            return check(*args)
        except (BuilderError, UnicodeError, ValueError) as exc:  # a page that is not UTF-8 text too
            problems.append(str(exc) if isinstance(exc, BuilderError) else f"A design file is not UTF-8 text: {exc}")
            return None

    def text(name):
        path = "design/" + name
        require(path in plans and plans[path][0] is not None, f"Design artifact missing: plan/design/{name}")
        return reviewed_text(plan_root, path, plans)

    def data(name):
        try:
            return json.loads(text(name))
        except ValueError as exc:
            raise BuilderError(f"plan/design/{name} is not valid JSON: {exc}") from None

    def folder(name):
        path = "design/" + name
        require(path in plans and plans[path][0] is None, f"Design artifact missing: plan/design/{name}/")

    def screens():
        folder("screens")
        pages = sorted(path for path, record in plans.items() if record[0] is not None
                       and re.fullmatch(r"design/screens/[^/]+\.html", path))
        require(pages, "Design artifact missing: plan/design/screens/<screen>.html (hi-fi mocks of the chosen "
                       "direction)")
        for path in pages:
            screen_regions(path.removeprefix("design/"), reviewed_text(plan_root, path, plans))

    step(lambda: validate_brief(data("brief.json")))
    step(folder, "references")
    tokens = step(lambda: validate_tokens(data("tokens.json")))
    step(lambda: validate_components(data("components.json")))
    if tokens is not None:
        step(lambda: validate_motion(data("motion.json"), tokens))
    step(screens)
    step(directions_drawn, plan_root, plans, spec)


def direction_folders(plans):
    """The folders under plan/design/directions/: only folders count as directions (P5-T10, finding 86:
    a sketch-spec.json file there was counted as one)."""
    return sorted({path.split("/")[2] for path, record in plans.items() if path.startswith("design/directions/")
                   and (path.count("/") >= 3 or record[0] is None)})


def directions_drawn(plan_root, plans, spec):
    """Each direction's folder with its sketch (wireframe.html) and rendered PNGs, and no folder for a
    direction plan/design.json lacks; the chosen direction also has its hi-fi mock.html (P5-T10: hi-fi is
    for the chosen direction only)."""
    names = [item["name"] for item in spec["directions"]]
    for name in names:
        require(DIRECTION_NAME.fullmatch(name) and name.strip() == name,
                f"Direction name {name!r} must work as a folder name (letters, digits, space, _ . -)")
    stray = sorted(set(direction_folders(plans)) - set(names))
    require(not stray, "plan/design/directions/ holds folders for no direction in plan/design.json: "
            + ", ".join(stray))
    for name in names:
        path = f"design/directions/{name}"
        require(path in plans and plans[path][0] is None, f"Design artifact missing: plan/{path}/")
        pages = ("wireframe.html", "mock.html") if name == spec.get("chosen") else ("wireframe.html",)
        for file in pages:
            require(f"{path}/{file}" in plans and plans[f"{path}/{file}"][0] is not None,
                    f"Design artifact missing: plan/{path}/{file}")
            reviewed_text(plan_root, f"{path}/{file}", plans)
        pngs = [item for item, record in plans.items() if record[0] is not None
                and item.startswith(f"{path}/") and item.endswith(".png")]
        require(pngs, f"Design artifact missing: plan/{path}/ needs rendered PNGs (vesper render)")
        for item in pngs:
            with (plan_root / item).open("rb") as file:
                require(file.read(8) == PNG_SIGNATURE, f"plan/{item} is not a PNG image")


SKETCH_WIDTHS = (375, 1280)


def sketch_round(plan):
    """True while the plan holds no drawn direction (no folder under plan/design/directions/): round 1,
    sketches only (P5-T10, finding 88)."""
    folder = Path(plan) / "design" / "directions"
    return not (folder.is_dir() and not folder.is_symlink() and any(entry.is_dir() for entry in folder.iterdir()))


def check_sketches(plan_root, plans, spec, problems):
    """Round 1 (P5-T10, finding 88): the brief and each direction's sketch, rendered light at 375 and
    1280 px, and nothing of what comes after the owner's pick (hi-fi mocks, dark renders, screens)."""
    def step(check, *args):
        try:
            check(*args)
        except (BuilderError, UnicodeError, ValueError) as exc:
            problems.append(str(exc) if isinstance(exc, BuilderError) else f"A design file is not UTF-8 text: {exc}")

    def brief():
        path = "design/brief.json"
        require(path in plans and plans[path][0] is not None, "Design artifact missing: plan/design/brief.json")
        try:
            data = json.loads(reviewed_text(plan_root, path, plans))
        except ValueError as exc:
            raise BuilderError(f"plan/design/brief.json is not valid JSON: {exc}") from None
        validate_brief(data)

    def sketched(name):
        path = f"design/directions/{name}"
        require(DIRECTION_NAME.fullmatch(name) and name.strip() == name,
                f"Direction name {name!r} must work as a folder name (letters, digits, space, _ . -)")
        require(path in plans and plans[path][0] is None, f"Design artifact missing: plan/{path}/")
        require(f"{path}/wireframe.html" in plans and plans[f"{path}/wireframe.html"][0] is not None,
                f"Design artifact missing: plan/{path}/wireframe.html (python3 kit/sketch.py)")
        for width in SKETCH_WIDTHS:
            require(any(item.startswith(f"{path}/") and item.endswith(f"-{width}-light.png")
                        and record[0] is not None for item, record in plans.items()),
                    f"plan/{path}/ needs its sketch rendered light at {width} px (python3 kit/render.py "
                    f"{path}/wireframe.html --widths 375,1280 --themes light)")

    step(brief)
    options = spec.get("directions") if isinstance(spec.get("directions"), list) else []
    names = [item["name"] for item in options if isinstance(item, dict) and isinstance(item.get("name"), str)]
    for name in names:
        step(sketched, name)
    stray = sorted(set(direction_folders(plans)) - set(names))
    if stray:
        problems.append("plan/design/directions/ holds folders for no direction in plan/design.json: "
                        + ", ".join(stray))
    later = sorted(path for path, record in plans.items() if record[0] is not None and (
        (path.startswith("design/directions/") and path.endswith(("/mock.html", "-dark.png")))
        or path.startswith("design/screens/")))
    if later:
        problems.append("Round 1 is sketches only: hi-fi mocks, dark renders and screens come after the owner "
                        "picks, for the chosen direction only; remove plan/" + ", plan/".join(later))


def chosen_in(plan):
    """True when the draft's plan/design.json names a chosen direction (the owner has picked)."""
    try:
        spec = json.loads((Path(plan) / "design.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return False
    return isinstance(spec, dict) and nonempty(spec.get("chosen"))


def round_problems(plan, sketch, rules=None):
    """What `draft-design` refuses at the end of a round (P5-T10, finding 86), as a list of messages: the
    checks `review` runs on plan/design.json and plan/design/ (validate_design and the artifact checks),
    or, for sketches (``sketch``: round 1, or a later round before the pick), the sketch round's. Whether
    the design is checked at all comes from ``rules`` (the run's own plan/, which the designer cannot
    change), else ``plan``. Empty when the run's design is not checked."""
    from .team import DESIGN_BRIEF, validate_design, validate_directions
    def data(name):
        try:
            value = json.loads((Path(rules or plan) / name).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError):
            return {}
        return value if isinstance(value, dict) else {}
    contract, intake = data("contract.json"), data("intake.json")
    jobs = contract.get("jobs") if isinstance(contract.get("jobs"), list) else []
    visual = intake.get("mode") in ("build", "design") and any(
        isinstance(job, dict) and job.get("role") == "frontend" for job in jobs)
    if not (visual or contract.get("design_required") is True):
        return []
    path = plan / "design.json"
    if not path.is_file():
        return ["Visual work needs plan/design.json with distinct design directions"]
    try:
        spec = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeError, ValueError) as exc:
        return [f"plan/design.json is not valid JSON: {exc}"]
    try:
        plans = inventory(plan)
    except BuilderError as exc:  # a linked or special file in the draft
        return [str(exc)]
    problems = []
    if sketch:
        brief = [key for key in DESIGN_BRIEF if key not in ("chosen", "reason")]
        missing = [key for key in brief if not (isinstance(spec, dict) and nonempty(spec.get(key)))]
        if missing:
            problems.append("plan/design.json needs " + ", ".join(missing) + " (each a non-empty string)")
        try:
            validate_directions(spec.get("directions") if isinstance(spec, dict) else None, interaction=True)
        except BuilderError as exc:
            problems.append(str(exc))
        if visual and isinstance(spec, dict):
            check_sketches(plan, plans, spec, problems)
        return problems
    try:
        validate_design(spec)
    except BuilderError as exc:
        problems.append(str(exc))
        return problems  # the artifact checks read the directions and the chosen one
    if visual:
        check_artifacts(plan, plans, spec, problems)
    return problems


# --- design gates (P4-T3) -------------------------------------------------------------------------

GATES = Path(__file__).resolve().parents[1] / "gates" / "design"
GATE_FOLDER = "design-gates"          # in checks/
GATE_MOUNT = ".vesper-design"         # where the overlay lands in the gate's copy of the candidate
ANTI_PATTERN = re.compile(r"^## (AP-\d{2}) (.+)$", re.MULTILINE)
JSON_BLOCK = re.compile(r"^```json\n(.*?)\n```$", re.MULTILINE | re.DOTALL)
REVIEW_ONLY = re.compile(r"^Review only: (.+)$", re.MULTILINE)
# The five gates, each its own command gate so each fails (and is proven) on its own.
DESIGN_GATES = (
    ("DESIGN_TOKENS", "tokens", 120, "No raw colour or px values outside the generated token and theme files"),
    ("DESIGN_ANTIPATTERNS", "antipatterns", 600, "None of the generic-look anti-patterns anti-patterns.md can detect"),
    ("DESIGN_A11Y", "a11y", 600, "No axe-core violations at each approved width, light and dark"),
    ("DESIGN_MOTION", "motion", 600, "Under prefers-reduced-motion only motion.json's fallbacks run"),
    ("DESIGN_FIDELITY", "fidelity", 600, "Each screen matches its approved mock within its threshold"),
    ("DESIGN_STORIES", "stories", 1800, ("Every component and state in components.json has a Storybook story "
                                        "that renders with no axe-core violations")),
)
# P4-T4: components first. A build or design run with frontend jobs starts with this job: it builds
# every component and state as Storybook stories, the designer reviews them, and every other
# frontend job (the pages) depends on it.
COMPONENTS_JOB = "J_COMPONENTS"
COMPONENT_GATES = ("DESIGN_TOKENS", "DESIGN_STORIES")
PAGE_GATES = ("DESIGN_TOKENS", "DESIGN_ANTIPATTERNS", "DESIGN_A11Y", "DESIGN_MOTION", "DESIGN_FIDELITY")


def components_first(contract):
    """Refuse a frontend build whose frontend jobs do not start with J_COMPONENTS: it must be a
    frontend job, and every other frontend job must depend on it, directly or through another job,
    so no page job starts before the designer has reviewed the components."""
    jobs = {job["id"]: job for job in contract["jobs"]}
    require(COMPONENTS_JOB in jobs, "components first: a build with frontend jobs needs a J_COMPONENTS job "
            "that builds every component and state in plan/design/components.json as Storybook stories before "
            "any page job (team/roles/planner.md)")
    require(jobs[COMPONENTS_JOB]["role"] == "frontend", "components first: J_COMPONENTS must be a frontend job")

    after = {COMPONENTS_JOB}  # the jobs that start after it, directly or through another job
    grown = True
    while grown:
        more = {name for name, job in jobs.items() if name not in after and after & set(job.get("depends_on", []))}
        after |= more
        grown = bool(more)
    early = [name for name, job in jobs.items() if job["role"] == "frontend" and name not in after]
    require(not early, "components first: " + ", ".join(early) + f" must depend on {COMPONENTS_JOB}, so "
            "the pages start after the designer has reviewed the components")


def antipattern_rules(text):
    """anti-patterns.md's entries: ({"rules": [rule with id and title]}, [(id, title, reason)] review-only)."""
    from .knowledge import front_matter
    body = front_matter(text, "anti-patterns.md")[1]
    heads = list(ANTI_PATTERN.finditer(body))
    rules, review = [], []
    for index, head in enumerate(heads):
        section = body[head.end():heads[index + 1].start() if index + 1 < len(heads) else len(body)]
        blocks, reasons = JSON_BLOCK.findall(section), REVIEW_ONLY.findall(section)
        require(len(blocks) + len(reasons) == 1,
                f"anti-patterns.md {head.group(1)} needs one json rule or one 'Review only:' line")
        if blocks:
            rule = json.loads(blocks[0])
            require(isinstance(rule, dict) and rule.get("check") in ("source", "share", "dom"),
                    f"anti-patterns.md {head.group(1)}: unknown rule check")
            rules.append({"id": head.group(1), "title": head.group(2), **rule})
        else:
            review.append((head.group(1), head.group(2), reasons[0]))
    return {"rules": rules}, review


def designer_rules():
    from .knowledge import pack
    return antipattern_rules(pack("designer")["anti-patterns.md"])


def starting_config(screens):
    """config.json for a new gate package: QA confirms the build, what is served and each path."""
    return {"source": ["src"], "token_files": [], "build": None, "serve": ".", "dark_class": None,
            "widths": [375, 1280], "themes": ["light", "dark"], "settle_ms": 300,
            "storybook": {"build": ["pnpm", "build-storybook"], "out": "storybook-static"},
            "screens": {name: {"path": "/" if name in ("index", "home") else f"/{name}",
                               "mock": f"mocks/{name}.html", "threshold": 0.05} for name in screens}}


def gates_apply(plan):
    """True when a draft's plan gets the design gates: a build or design run with a frontend job,
    the runs whose plan must carry the designer's screens (review_bundle's visual build). The
    gates compare the app with those screens, so a run without them gets none."""
    def data(name):
        try:
            value = json.loads((plan / name).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError):
            return {}
        return value if isinstance(value, dict) else {}
    jobs = data("contract.json").get("jobs")
    return data("intake.json").get("mode") in ("build", "design") and isinstance(jobs, list) and any(
        isinstance(job, dict) and job.get("role") == "frontend" for job in jobs)


def job_gates(job, pages):
    """The design gates a frontend job takes (P4-T4): J_COMPONENTS the token and stories gates, a
    page job the page gates. With no page job, J_COMPONENTS builds the screens too and takes both."""
    if job.get("id") != COMPONENTS_JOB:
        return PAGE_GATES
    return COMPONENT_GATES if pages else (*PAGE_GATES, "DESIGN_STORIES")


def install_gates(workspace):
    """Copy the design gate package into a draft's checks/ (P4-T3): the gates, rules.json from the
    designer's anti-patterns, the approved screens as mocks/, motion.json and components.json, a
    config.json when QA has none yet; then add each missing DESIGN_* check a job takes to the
    contract and assign them (job_gates). Returns the check IDs it added."""
    plan, checks = workspace / "plan", workspace / "checks"
    target = checks / GATE_FOLDER
    target.mkdir(parents=True, exist_ok=True)
    for path in sorted(GATES.iterdir()):
        if path.is_file() and path.suffix in (".ts", ".json", ".md") and path.name != "config.json":
            shutil.copyfile(path, target / path.name)
    (target / "rules.json").write_text(json.dumps(designer_rules()[0], indent=2) + "\n", encoding="utf-8")
    mocks = target / "mocks"
    if mocks.exists():
        shutil.rmtree(mocks)
    screens = plan / "design" / "screens"
    if screens.is_dir():
        shutil.copytree(screens, mocks)
    else:
        mocks.mkdir()
    # The screens link the approved fonts as ../fonts/; every gate serves the package at /__vesper/
    # with the mocks at /__vesper/mocks/, so they render in their own faces (P4-G findings 97, 99).
    fonts = target / "fonts"
    if fonts.exists():
        shutil.rmtree(fonts)
    if (plan / "design" / "fonts").is_dir():
        shutil.copytree(plan / "design" / "fonts", fonts)
    for name, empty in (("motion.json", '{"interactions": {}}\n'), ("components.json", '{"components": {}}\n')):
        spec = plan / "design" / name
        (target / name).write_text(spec.read_text(encoding="utf-8") if spec.is_file() else empty, encoding="utf-8")
    if not (target / "config.json").exists():
        names = sorted(path.stem for path in screens.glob("*.html")) if screens.is_dir() else []
        (target / "config.json").write_text(json.dumps(starting_config(names), indent=2) + "\n", encoding="utf-8")
    path = plan / "contract.json"
    contract = json.loads(path.read_text(encoding="utf-8"))
    frontend = [job for job in contract.get("jobs", []) if isinstance(job, dict) and job.get("role") == "frontend"]
    pages = any(job.get("id") != COMPONENTS_JOB for job in frontend)
    assigned = [job_gates(job, pages) for job in frontend]
    used = {ident for gates in assigned for ident in gates}
    known = {item["id"] for item in contract.get("checks", [])}
    added = []
    for ident, gate, timeout, description in DESIGN_GATES:
        if ident in used and ident not in known:
            contract.setdefault("checks", []).append({
                "id": ident, "description": description, "command": ["node", f"{GATE_MOUNT}/gate.ts", gate],
                "overlay": {"from": GATE_FOLDER, "to": GATE_MOUNT}, "timeout": timeout})
            added.append(ident)
    for job, gates in zip(frontend, assigned):
        job["checks"] = [*job.get("checks", []), *(ident for ident, *_ in DESIGN_GATES
                                                   if ident in gates and ident not in job.get("checks", []))]
    path.write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
    return added


GATES_TASK = """
This run builds a frontend from the approved design, so Vesper copied its design gates into checks/design-gates/ and added
them to the contract (checks/design-gates/README.md explains them): J_COMPONENTS, the components job
that runs before any page, has DESIGN_TOKENS and DESIGN_STORIES; every other frontend job has DESIGN_TOKENS,
DESIGN_ANTIPATTERNS, DESIGN_A11Y, DESIGN_MOTION and DESIGN_FIDELITY (with no page job, J_COMPONENTS
has all six). Finish them:
- checks/design-gates/config.json: the source folders to scan (only the folders the frontend jobs
  write, in an existing repository), the generated token and theme files
  (the only files that may hold raw colours and px), the build command if the gates must build, the
  folder to serve, for each screen in mocks/ the path the built app serves it at and a threshold, and
  storybook: the command that builds Storybook statically and the folder it writes. A screen whose
  content depends on the time (open now, today, a countdown) also needs clock: the instant its mock
  shows, with its UTC offset (README, config.json), or the live clock decides whether it matches;
  and timezone (an IANA zone) when the page reads local time rather than a named zone.
- A broken variant for each, like any check: a raw hex colour in a component, the stock shadcn theme,
  an input without a label, an animation that ignores reduced motion, a screen that departs from
  its mock, and a component state in components.json with no story.
Keep each check's command and overlay as Vesper wrote them.
"""


# --- draft-design ---------------------------------------------------------------------------------

DRAFT_TASK = """You are the product designer, drafting this plan's design before the owner approves it.

Your working folder holds plan/, seed/ and kit/. Edit only plan/design/ and plan/design.json. Every
other plan file is read-only: plan/design.md (the planner's handoff, whose ids you keep),
plan/contract.json, plan/product.md and the rest; write a change you would make to one of them as a
proposal in plan/design.json. seed/ is read-only data (the baseline) and kit/ is Vesper's read-only
design kit. Vesper copies what you change in plan/design/ and plan/design.json into the run as a plan
change: the owner reviews it before approving, and the approval digest locks it. A change anywhere
else is refused: it is not copied, and the owner is told.

Follow the process in your role. The artifacts, all under plan/design/:
- brief.json: adjectives (3), sites_loved (2-3), sites_disliked, audience, must_avoid, brand_assets.
- references/: the owner's screenshots and links.
- directions/<name>/: one folder per direction in plan/design.json (2-4 directions that differ in
  composition, not just colour), holding wireframe.html and its renders; the chosen direction also gets
  a hi-fi mock.html, after the owner picks.
- tokens.json (W3C design tokens: color, type, spacing, radius, shadow, motion), components.json
  (each component's source: shadcn, kokonut, bklit, react-aria or custom), motion.json (each
  interaction's duration, easing and reduced_motion fallback) and screens/<screen>.html (hi-fi mocks
  with data-region ids), once the owner has picked a direction.

At the end of the round Vesper runs the checks review runs on these files before it copies anything,
and sends you back what fails, to fix in the same round. The shapes they check:

plan/design.json keeps the fields it has and needs these, each a non-empty string (write a list of
points as one string, one point per line): audience, primary_task, representative_content, chosen
(a direction's name), reason, avoid, narrow, wide, focus, motion and browser_evidence (what the
renders showed, with labels). directions is a list of 2-4 objects, each with name, composition,
benefit, tradeoff and interaction (its interaction model) as non-empty strings, no two with the same
composition or interaction; states maps each interaction state to a non-empty string.

brief.json: adjectives (three), sites_loved (2-3), sites_disliked (1-3), must_avoid and brand_assets are
each a list of strings (a site is one string, its URL or name, never an object); audience is a string;
brand_assets is an empty list when there are none.

directions/: only folders count as directions, each named exactly as its direction; keep any other
file (a sketch spec, notes) outside directions/.

components.json: {"components": {"Name": {"source": "shadcn", "variants": ["default", "ghost"],
"sizes": ["md"], "states": ["default", "hover", "disabled"]}}}: variants, sizes and states are each a
list of names (short names, not sentences), never a map from a name to its description; put a
description in another field of the entry.

motion.json: {"interactions": {"name": {"duration": {"value": 200, "unit": "ms"}, "easing": [0.2, 0, 0, 1],
"reduced_motion": "what happens instead"}}}: every entry has a duration (ms or s, or a
"{motion.duration.x}" token) and an easing (a cubicBezier, linear, ease, ease-in, ease-out, ease-in-out
or a token); an instant change uses "linear", never "none". A behaviour with no duration (smooth
scroll, hydration) is not an interaction: leave it out of motion.json.

tokens.json uses the 2025.10 token format: each token's $value is JSON of its $type, not CSS functions
such as oklch(), rgb() or var(). color: {"colorSpace": "oklch", "components": [0.97, 0.012, 95]} (any
CSS color space; "alpha" 0-1 optional) or a hex string "#1d1a17"; dimension: {"value": 16, "unit": "px"}
(px or rem only, never em or %: a typography letterSpacing too, so 0.02em at 16 px is
{"value": 0.32, "unit": "px"}); duration: {"value": 200, "unit": "ms"} (ms or s); cubicBezier:
[x1, y1, x2, y2] with x in 0-1; fontWeight: 1-1000 or a name such as "bold"; fontFamily: a string or a
list of strings; number: a number. An alias "{group.token}" names a token of the same type.

Tools, when you can run commands:
- python3 kit/sketch.py SPEC.json plan/design/directions  writes hand-drawn first-round wireframes
  (kit/README.md shows the spec; keep SPEC.json outside directions/).
- python3 kit/render.py PAGE.html --widths 375,1280 --themes THEMES --out DIR  writes one PNG per
  width and theme (the themes this round asks for, below). Look at every render and critique it before
  you hand off.

Hand off with a short summary whose claims carry [verified], [inferred] or [assumed] labels, and the
questions the owner must answer before the next round.
"""
# P5-T10 (finding 88): round 1 is sketches only; the round after the pick draws the chosen direction.
SKETCH_TASK = """
Round 1 is sketches only. For each direction write plan/design/directions/<name>/wireframe.html with
kit/sketch.py and render it in light only, at 375 and 1280 px (python3 kit/render.py
plan/design/directions/<name>/wireframe.html --widths 375,1280 --themes light --out
plan/design/directions/<name>). No mock.html, no dark renders and no screens/ yet: hi-fi, dark and the
state matrix are for the chosen direction, after the owner picks. Give each direction in
plan/design.json its interaction model (interaction: how a person works through the screen, such as
tabs on top, one feed with a drawer, a board of columns), a different one for each direction:
directions that place the same regions the same way are one direction recoloured. In this round
plan/design.json needs audience, primary_task, representative_content, avoid and directions; chosen,
reason and the rest come with the pick.

Before the pick, plan/design.md gives you its behaviour contract, which binds every direction: its ids,
labels and states. A layout it describes is not a rule for the directions: each direction chooses its
own composition.
"""
CHOSEN_TASK = """
The directions are drawn. Once the owner has picked, write chosen and reason in plan/design.json and
draw the chosen direction only: its hi-fi mock.html (the same screen with the same content as its
sketch), the design system (tokens.json, components.json, motion.json) and screens/<screen>.html for
every state, rendered at 375 and 1280 px with --themes light,dark. The other directions keep their
sketches. If the owner has not picked and asks for revised sketches instead, leave chosen out: the
round is then checked as sketches (light only, no mock, dark render or screen).
"""
DRAFT_LIMIT = 200_000
FIX_ROUNDS = 2  # calls that fix what the end-of-round checks found, within the same round (P5-T10)


def designed(path):
    return path == "design.json" or path == "design" or path.startswith("design/")


def draft_design(runner, brain, launcher, trust_host, timeout=900, task=None, servers=(), ignore_limits=False,
                 guard=True):
    """`draft-design`: the designer writes plan/design/ and plan/design.json over a copy of plan/
    (seed/ and kit/ read-only); what it changed there replaces the run's (P4-T2).

    P5-T10: the reserve guard checks the round before it starts (``guard``; ``ignore_limits`` is the
    owner's override); a change outside plan/design/ and plan/design.json is refused, named and kept for
    the owner while the rest is copied; at the end of the round the design checks review runs (round 1:
    the sketch round's) and, when they fail, the designer is resumed with the problems up to FIX_ROUNDS
    times before anything is copied; a round that still fails copies nothing and is kept."""
    from .brains import launch
    from .knowledge import pack, where, write_tree
    from .runner import copy_tree, drop_python_caches, read_tail
    from .team import profile, render
    require(not runner.state_file.exists(), "draft-design runs before approval; this run is already approved")
    require(type(timeout) is int and 1 <= timeout <= 1800, "--timeout must be 1 to 1800 seconds")
    require(task is None or (isinstance(task, str) and len(task) <= 8000), "--task is at most 8000 characters")
    for name in ("plan", "seed"):
        require((runner.root / name).is_dir(), f"Initialize a project first: {name}/ is missing")
    from . import pause as limits
    notes = limits.guard(brain, "worker", "draft-design", f"The designer's round (brain {brain.name})",
                         ignore_limits=ignore_limits) if guard else []
    runner.control.mkdir(mode=0o700, exist_ok=True)
    originals = {name: inventory(runner.root / name) for name in ("plan", "seed")}
    kit = inventory(KIT)
    sketch = sketch_round(runner.root / "plan")
    # P5-T9: a round a plan limit or its time limit stopped is kept and resumed while plan/ and seed/
    # are as it started from; otherwise it starts afresh.
    # The owner's note is an input too: a new --task starts a new round.
    inputs = limits.inputs_of(runner, ("plan", "seed")) + ":" + sha256((task or "").strip().encode()).hexdigest()
    kept = limits.kept_round(runner, "designer", inputs)
    directory = kept[0] if kept else Path(tempfile.mkdtemp(prefix="draft-design-", dir=runner.control))
    keep = False
    what = f"The designer's round (brain {brain.name})"
    try:
        workspace = directory / "workspace"
        if kept is None:
            workspace.mkdir()
            for name in ("plan", "seed"):
                copy_tree(runner.root / name, workspace / name)
            copy_tree(KIT, workspace / "kit")
        shutil.rmtree(directory / "knowledge", ignore_errors=True)
        knowledge = None
        files = pack("designer")
        prompt = render(profile("designer")) + "\n\n" + DRAFT_TASK + (SKETCH_TASK if sketch else CHOSEN_TASK)
        if files:
            knowledge = write_tree({"designer": files}, directory / "knowledge")
            from .sandbox import Sandbox
            prompt += "\n" + where("/knowledge" if isinstance(launcher, Sandbox) else str(knowledge)) + "\n"
        if task:
            prompt += "\nThe owner's note for this round:\n" + task.strip() + "\n"
        first = prompt
        prompt, session = limits.round_call(runner, brain, launcher, "designer", directory, prompt, kept, ("plan",))
        log = directory / ("designer.log" if kept is None else f"designer-{uuid4().hex[:8]}.log")
        fixes = 0
        # A round kept because its files failed the checks resumes as a fix call, with those problems.
        fixing = kept is not None and kept[1].get("reason") == "checks"
        listed = (kept[1].get("problems") or "") if fixing else ""
        while True:
            # The designer writes here, so it runs as a worker with the default writer tools (shell only
            # in a sandbox), like QA's draft-checks; its catalogue entry stays read-only for consultations.
            code = launch(brain, "worker", launcher, trust_host, work=workspace, input_text=prompt, log=log,
                          timeout=timeout, ledger={"run": runner.root, "job": None, "role": "designer"},
                          knowledge=knowledge, mcp=servers, session=session)
            keep = True  # a stopped round raises below with its folder kept
            limits.stop_round(runner, brain, "designer", directory, code, log, session, inputs, timeout, what)
            keep = False
            said = brain.adapter.summary(read_tail(log, limit=DRAFT_LIMIT))
            if code != 0 and (fixes or fixing):  # a failed fix call never costs the round's earlier work
                keep = True
                limits.keep_refused_round(runner, brain, "designer", directory, log, session, inputs, listed, what,
                                          failed=f"exit {code}: {said[-1500:]}")
            require(code == 0, f"Designer brain {brain.name} exited {code}\n{said[-3500:]}")
            drop_python_caches(workspace)
            # P5-T10 (finding 86): the checks review runs, before anything is copied; the designer fixes
            # what fails within the round.
            drawn = sketch or not chosen_in(workspace / "plan")  # sketches until the draft names the pick
            try:
                problems = round_problems(workspace / "plan", drawn, rules=runner.root / "plan")
            except (BuilderError, OSError, UnicodeError, ValueError, TypeError, AttributeError, KeyError) as exc:
                problems = [str(exc) or type(exc).__name__]  # the designer is told; the round is never lost
            if not problems:
                break
            listed = "\n".join(f"- {item}" for item in problems)
            if fixes == FIX_ROUNDS:
                keep = True
                limits.keep_refused_round(runner, brain, "designer", directory, log, session, inputs, listed, what)
            fixes += 1
            prompt, session = limits.fix_call(runner, brain, launcher, directory, first, session, log, listed,
                                              ("plan",))
            log = directory / f"designer-fix-{fixes}-{uuid4().hex[:6]}.log"
        # P5-T10 (finding 85): only plan/design/ and plan/design.json are copied; every other change is
        # refused, named, and kept for the owner, and never costs the rest of the round.
        try:
            drafted = limits.tree(workspace / "plan")
        except (BuilderError, OSError) as exc:  # a linked, unsafe or unreadable path in plan/: kept to fix
            keep = True
            limits.keep_refused_round(runner, brain, "designer", directory, log, session, inputs, f"- {exc}", what)
        touched = limits.changed_paths(originals["plan"], drafted)
        refused = sorted([f"plan/{path}" for path in touched if not designed(path.rstrip("/"))]
                         + limits.area_changes(originals["seed"], workspace / "seed", "seed/")
                         + limits.area_changes(kit, workspace / "kit", "kit/")
                         + limits.extra_entries(workspace, ("kit", "plan", "seed")))
        changed = [f"plan/{path}" for path in touched if designed(path) and not path.endswith("/")]
        require(inventory(runner.root / "plan") == originals["plan"],
                "plan/ changed in the run while the designer drafted; nothing was copied")
        refused_kept = limits.keep_refused(runner, "designer", workspace, refused)
        if any(designed(path.rstrip("/")) for path in touched):
            staged = directory / "staged-plan"
            expected = limits.staged_copy(runner.root / "plan", workspace / "plan", staged, originals["plan"],
                                          drafted, designed)
            require(inventory(staged) == expected, "The draft changed while it was copied")
            os.replace(runner.root / "plan", directory / "old-plan")
            os.replace(staged, runner.root / "plan")
    finally:
        if not keep:
            shutil.rmtree(directory, ignore_errors=True)
    from .brains import servers as granted
    from .sandbox import Sandbox
    # Only a sandbox starts MCP servers; on the host or through a launcher none ran (PR #87's note).
    ran = granted(brain, "worker", servers) if isinstance(launcher, Sandbox) else ()
    result = {"role": "designer", "brain": brain.name, "changed": changed, "mcp": [server.name for server in ran],
              "report": said[-DRAFT_LIMIT:], "fixes": fixes,
              "next": ("Show the owner the sketches and ask for a pick (review passes once the chosen direction "
                       "is drawn)" if drawn else
                       "Run review to see what changed on the plan sheet, then show the owner the renders")
              if any(designed(path.rstrip("/")) for path in touched) else "The designer changed nothing"}
    if refused:
        result.update(refused=refused, refused_kept=refused_kept)
        result["next"] += (f". Refused and not copied (outside plan/design/ and plan/design.json): "
                           f"{', '.join(refused)}; what the designer wrote there is kept in {refused_kept}")
    if notes:
        result["limit_notes"] = notes
    return result


# --- render ---------------------------------------------------------------------------------------

THEMES = ("light", "dark")
RENDER_TIMEOUT = 300


def render_target(target):
    """(work directory, page inside it or URL, base name, network) for a path or an http(s) URL."""
    parts = urlsplit(target) if "://" in target else None
    if parts is not None:
        require(parts.scheme in ("http", "https") and parts.hostname, f"Render an http(s) URL or a path: {target}")
        name = re.sub(r"[^A-Za-z0-9_-]+", "-", parts.hostname).strip("-") or "page"
        return None, target, name, "open"
    path = Path(target).expanduser().resolve()
    require(path.exists(), f"Page not found: {target}")
    if path.is_dir():
        path = path / "index.html"
        require(path.is_file(), f"Page not found: {target} holds no index.html")
    require(path.is_file() and path.suffix.lower() in (".html", ".htm"), f"Render an .html page: {target}")
    return path.parent, path.name, re.sub(r"[^A-Za-z0-9_.-]+", "-", path.stem) or "page", "none"


def render_options(widths, themes):
    require(isinstance(widths, (list, tuple)) and widths and len(widths) <= 8
            and all(type(width) is int and 240 <= width <= 3840 for width in widths)
            and len(set(widths)) == len(widths), "--widths takes 1 to 8 distinct widths from 240 to 3840 px")
    require(isinstance(themes, (list, tuple)) and themes and len(set(themes)) == len(themes),
            "--themes takes light, dark or both")
    unknown = [theme for theme in themes if theme not in THEMES]
    require(not unknown, f"Unknown theme {', '.join(unknown)}: use light or dark")


def render_argv(script, page, widths, themes, out, name):
    return (script, page, "--widths", ",".join(map(str, widths)), "--themes", ",".join(themes), "--out", out,
            "--name", name)


def render_job(target, widths, themes, out):
    """The sandbox job: the page's folder read-only at /work, the kit at /kit, PNGs written to /out.
    A local page renders with no network; a URL needs the open network (and /work is the kit)."""
    from .sandbox import NETWORKS, Job
    render_options(widths, themes)
    work, page, name, network = render_target(target)
    out = Path(out).expanduser().resolve()
    page_ref = page if work is None else f"/work/{page}"
    argv = ("python3", "-I", "-B", *render_argv("/kit/render.py", page_ref, widths, themes, "/out", name))
    return Job("render", argv, work or KIT, True, ((out, "/out", False), (KIT, "/kit", True)),
               network=NETWORKS["render"] if network == "none" else network)


def expected(widths, themes, name):
    return [f"{name}-{width}-{theme}.png" for theme in themes for width in widths]


def render(target, widths, themes, out, sandbox=None, timeout=RENDER_TIMEOUT):
    """`vesper render`: one full-page PNG per width and theme in ``out``; in the sandbox when one
    is given, else (``--sandbox none``) with this machine's python3 and Playwright."""
    from .process import run_process
    render_options(widths, themes)
    out = Path(out).expanduser()
    require(not out.is_symlink() and (not out.exists() or out.is_dir()), f"--out must be a folder: {out}")
    out.mkdir(parents=True, exist_ok=True)
    work, page, name, _ = render_target(target)
    with tempfile.TemporaryDirectory(prefix="vesper-render-") as temporary:
        log = Path(temporary) / "render.log"
        if sandbox is not None:
            code = sandbox.run(render_job(target, widths, themes, out), input_text="", log=log, timeout=timeout)
        else:
            python = shutil.which("python3") or sys.executable
            page_ref = page if work is None else str(work / page)
            argv = [python, "-I", "-B", *render_argv(str(KIT / "render.py"), page_ref, widths, themes,
                                                     str(out.resolve()), name)]
            code = run_process(argv, cwd=temporary, input_text="", env=dict(os.environ), log=log,
                               timeout=timeout, on_start=lambda _: None)
        said = log.read_text(encoding="utf-8", errors="replace")[-3500:] if log.is_file() else ""
        require(code == 0, f"Render failed (exit {code}):\n{said}")
    files = [out / file for file in expected(widths, themes, name)]
    missing = [path.name for path in files if not path.is_file()]
    require(not missing, "Render wrote no " + ", ".join(missing))
    return {"target": target, "files": [str(path) for path in files]}


__all__ = ["check_artifacts", "draft_design", "render", "render_job", "validate_tokens"]

