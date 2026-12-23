"""Usage ledger and plan-limit estimates (P2-T3).

The owner pays a fixed fee and has session and weekly limits, so estimates are in % of those
limits and wall time, never dollars. Vendors do not publish exact plan numbers, so Vesper
calibrates from the owner's own runs:

- every AI call adds a line to ``<state_home>/usage.jsonl`` (run, job, role, brain, adapter,
  model, effort, start, end, and tokens when the adapter reports them);
- ``vesper usage record --account claude --session 42 --week 13`` adds an observed plan reading;
  ``--before RUN`` and ``--after RUN`` mark the reading as bracketing one stretch of Vesper's own
  work on that run (a `review-plan` or `run` invocation), taken with the assistant otherwise idle;
- each marked pair (a ``before`` reading followed directly by the same run's ``after`` reading)
  with calls between them gives one sample of "% per 1k tokens" for the account (and for its model
  when the calls used one model). Unmarked readings, which can include the host assistant's own
  use of the same account, never calibrate (P2-T9). A session reset between two readings (the %
  went down) is no sample for that limit;
- tokens are weighted (P4-T0): cache reads count 0.1, input, cache writes and output count 1;
  the ledger keeps the raw counts. A call is logged with the model its brain names, else the
  model the adapter reports. A model with fewer than ``CONFIDENT`` samples of its own is
  uncalibrated: its band uses every sample of the account, and the guard projects it at their
  maximum;
- before every attempt of a job the reserve guard (``limit_check``) projects one attempt at the
  80th percentile of call sizes and rates; the plan sheet's band stays min–max;
- a call stopped on a plan limit (P5-T9) adds a reading of 100 % for that limit (``source: limit``,
  with the reset the pause waits for: the CLI's time, else the guard's predicted ``next_reset``): the
  guard reads it as full until that reset, then counts the window from zero, and only for that limit;
- the status-line hook (P5-T11, ``builder/statusline.py``) adds readings of its own (``source:
  statusline``) with each window's reset time: the guard uses the newest reading of any kind, and
  these never calibrate or split a marked pair;
- ``vesper --project RUN usage check`` compares a run's observed rise after approval with the
  estimate ``approve`` kept (P2-T9).
"""
import fcntl
import itertools
import json
import math
import os
import statistics
from contextlib import contextmanager
from datetime import UTC, datetime

from .contracts import BuilderError, require

ACCOUNTS = {"claude-code": "claude", "codex": "chatgpt", "gemini-cli": "gemini"}
LIMITS = ("session", "week")
CONFIDENT = 5  # calibrated runs before an estimate is more than "low" confidence
CACHE_READ_WEIGHT = 0.1  # a cache read costs a tenth of a fresh token (P4-T0)
CACHE_READS = frozenset({"cache_read_input_tokens"})  # Claude Code's name in a call's token_detail


def ledger_path():
    from .learning import state_home
    return state_home() / "usage.jsonl"


@contextmanager
def locked(path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (path.parent / (path.name + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def append(entry, path=None):
    path = path or ledger_path()
    with locked(path):
        descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(descriptor, "a", encoding="utf-8") as file:
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")
        os.chmod(path, 0o600)
    return entry


FIELDS = {"call": ("account", "start", "end"), "reading": ("account", "at", "session", "week")}


def well_formed(item):
    fields = FIELDS.get(item.get("kind")) if isinstance(item, dict) else None
    return bool(fields) and all(item.get(name) is not None for name in fields) and (
        item["kind"] != "reading" or all(isinstance(item[name], (int, float)) for name in LIMITS)) and (
        item.get("source") != "statusline" or isinstance(item.get("resets"), dict))


def entries(path=None):
    """The ledger's rows; a torn line or a row missing a field is skipped, never fatal."""
    path = path or ledger_path()
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            item = json.loads(line)
        except ValueError:
            continue  # a torn last line from an interrupted write
        if well_formed(item):
            rows.append(item)
    return rows


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def total_tokens(counts):
    """One number from an adapter's usage block (flat, or per model as Gemini reports it)."""
    if not counts:
        return None
    if isinstance(counts, dict):
        values = [total_tokens(value) if isinstance(value, dict) else value for value in counts.values()]
        numbers = [value for value in values if type(value) is int]
        return sum(numbers) if numbers else None
    return None


def weigh(counts):
    """An adapter's usage block as one number, cache reads at ``CACHE_READ_WEIGHT``."""
    numbers = []
    for key, value in counts.items():
        if isinstance(value, dict):
            value = weigh(value)
            if value is not None:
                numbers.append(value)
        elif type(value) is int:
            numbers.append(value * CACHE_READ_WEIGHT if key in CACHE_READS else value)
    return sum(numbers) if numbers else None


def weighted_tokens(call):
    """A logged call's tokens as calibration, estimates and the guard count them (P4-T0): from its
    ``token_detail`` with cache reads at 0.1; a call with no detail counts its ``tokens``."""
    detail = call.get("token_detail")
    value = weigh(detail) if isinstance(detail, dict) else None
    if value is None:
        return call.get("tokens")
    return round(value)


def record_call(*, run, job, role, brain, start, end, counts, model=None, turns=None):
    """Called once per AI call (``brains.launch``). ``model`` is the model the adapter reports;
    the call is logged with the brain's own model when it names one, else with that (P4-T0).
    ``turns`` is the agent turns the adapter reports, for a stage smoke's budget (P5-T22)."""
    return append({"kind": "call", "run": str(run) if run else None, "job": job, "role": role,
                   "brain": brain.name, "adapter": brain.adapter.name,
                   "account": ACCOUNTS.get(brain.adapter.name, brain.adapter.name),
                   "model": brain.model or model, "effort": brain.effort, "start": start, "end": end,
                   "tokens": total_tokens(counts), "token_detail": counts or None, "turns": turns})


MARKS = ("before", "after")


def record_reading(account, session, week, *, before=None, after=None):
    """An observed plan reading; ``before``/``after`` name the run folder whose work it brackets."""
    known = sorted(set(ACCOUNTS.values()))
    account = account.strip().lower() if isinstance(account, str) else ""
    require(account in known, "Name the account: claude, chatgpt or gemini")
    for name, value in (("session", session), ("week", week)):
        require(isinstance(value, (int, float)) and 0 <= value <= 100,
                f"The {name} reading must be a percentage between 0 and 100")
    require(before is None or after is None, "Mark a reading as before or after a run, not both")
    entry = {"kind": "reading", "account": account, "session": session, "week": week, "at": now()}
    run = before if before is not None else after
    if run is not None:
        from pathlib import Path
        folder = Path(run).resolve()
        require((folder / "plan").is_dir(), f"{folder} is not a Vesper run folder (it has no plan/)")
        entry.update(mark="before" if before is not None else "after", run=str(folder))
    return append(entry)


# Calibration ---------------------------------------------------------------------------------

def readings_of(rows, account):
    return sorted((row for row in rows if row.get("kind") == "reading" and row["account"] == account),
                  key=lambda row: parse_time(row["at"]))


def marked_pairs(rows, account):
    """(before, after) for each marked pair: a ``before`` reading followed directly, with no other
    reading of the account between, by the same run's ``after`` reading."""
    # A limit hit's reading (P5-T9) or the status line's (P5-T11) is not one the owner took: it never
    # splits a pair.
    readings = readings_for(rows, account)
    return [(before, after) for before, after in itertools.pairwise(readings)
            if before.get("mark") == "before" and after.get("mark") == "after"
            and before.get("run") and before.get("run") == after.get("run")]


def inside_window(call, before, after):
    return parse_time(before["at"]) <= parse_time(call["start"]) and parse_time(call["end"]) <= parse_time(after["at"])


def calibrate(rows):
    """{(account, model or None): [{"session": rate or None, "week": rate or None, "tokens": n}]},
    rates in % per 1k weighted tokens, one sample per marked pair of readings with calls between
    (P2-T9). The None key holds every sample of the account; a model's key, the samples whose
    calls all ran on that model."""
    calls = [row for row in rows if row.get("kind") == "call"]
    samples = {}
    for account in sorted({row["account"] for row in rows if row.get("kind") == "reading"}):
        for before, after in marked_pairs(rows, account):
            window = [call for call in calls if call.get("account") == account and inside_window(call, before, after)]
            if not window or any(not call.get("tokens") for call in window):
                continue  # nothing ran, or some call's tokens are unknown
            tokens = sum(weighted_tokens(call) for call in window)
            if not tokens:
                continue  # a few cache reads weigh nothing once rounded
            sample = {"tokens": tokens}
            for limit in LIMITS:
                rise = after[limit] - before[limit]
                sample[limit] = rise / (tokens / 1000) if rise >= 0 else None  # a reset is no sample
            models = {call.get("model") for call in window}
            keys = [(account, None)] + ([(account, models.pop())] if len(models) == 1 and None not in models else [])
            for key in dict.fromkeys(keys):
                samples.setdefault(key, []).append(sample)
    return samples


def model_calibrated(calibration, account, model):
    """Whether `model` has ``CONFIDENT`` samples of its own; None (no model named) is the account."""
    return model is None or len(calibration.get((account, model)) or []) >= CONFIDENT


def samples_for(calibration, account, model):
    """The samples a projection for `model` uses: its own once it has ``CONFIDENT`` of them, else
    every sample of the account, of any model (P4-T0)."""
    if model_calibrated(calibration, account, model):
        return calibration.get((account, model)) or []
    return calibration.get((account, None)) or []


def uncalibrated_note(calibration, account, model):
    count = len(calibration.get((account, model)) or [])
    return (f"{account}: model {model} has {count} calibrated run{'' if count == 1 else 's'} of its own "
            f"(fewer than {CONFIDENT}), so it is projected from all of the account's runs, and the guard "
            "uses their highest rate; marked readings around its runs will calibrate it")


def typical_bad(values):
    """The guard's size of a value (P4-T0): the 80th percentile, interpolated between the closest
    ranks, from ``CONFIDENT`` values; the maximum below that."""
    values = list(values)
    if len(values) < CONFIDENT:
        return max(values)
    return statistics.quantiles(values, n=10, method="inclusive")[7]


def guard_rate(calibration, account, model, limit):
    """(rate, note) the guard projects `model` at, in % of `limit` per 1k weighted tokens: the 80th
    percentile of its rates, or for an uncalibrated model the maximum of all the account's rates
    with a note. (None, None) when nothing is calibrated."""
    rates = [sample[limit] for sample in samples_for(calibration, account, model) if sample.get(limit) is not None]
    if not rates:
        return None, None
    if not model_calibrated(calibration, account, model):
        return max(rates), uncalibrated_note(calibration, account, model)
    return typical_bad(rates), None


def percent_band(calibration, account, model, tokens, limit):
    """(low, high) % of `limit` for `tokens`, from the lowest and highest calibrated rates."""
    rates = [sample[limit] for sample in samples_for(calibration, account, model) if sample.get(limit) is not None]
    if not rates:
        return None
    return (min(rates) * tokens / 1000, max(rates) * tokens / 1000)


def confidence(samples):
    count = len(samples)
    return "low" if count < CONFIDENT else "medium" if count < 2 * CONFIDENT else "high"


# Estimates -----------------------------------------------------------------------------------

def spread(values):
    return (min(values), max(values)) if values else None


def estimate(contract, bundle, rows, *, brains, reserve=25, explore=False):
    """Jobs, AI calls, tokens, wall time and % of each account's limits for an approved plan, as
    low–high bands. ``brains`` maps a role to the Brain that will run it. With ``explore``
    (`run --explore`, P3-T5) each attempt of a job that gets an exploratory session adds a QA call."""
    team = "team" in bundle
    planning = bundle.get("planning") or {}
    critique = planning.get("depth") not in (None, "skip") and not bundle.get("plan_critique")
    plan = []  # (role, account, model, low calls, high calls)
    # P3-T4: a full-depth review is four lens reviews.
    from .review_gate import LENSES
    reviews = len(LENSES) if planning.get("depth") == "full" else 1
    for job in contract["jobs"]:
        attempts = job.get("max_attempts", 2)
        plan.append(("worker", job["role"], brains(job["role"]), 1, attempts))
        if team:
            plan.append(("reviewer", "reviewer", brains("reviewer"), reviews, attempts * reviews))
            # P4-T3: the designer reviews a frontend candidate first, on the designer brain.
            if design_reviewed(bundle, job):
                plan.append(("reviewer", "designer", brains("design-review"), 1, attempts))
        if explore and team:
            from .exploratory import why_not
            if why_not(bundle, job) is None:
                plan.append(("worker", "qa", brains("qa"), 1, attempts))
    if critique:
        plan.append(("reviewer", "critic", brains("reviewer"), 1, 1))
    calls = [row for row in rows if row.get("kind") == "call"]
    calibration = calibrate(rows)
    durations = {}
    tokens_by_kind = {}
    for call in calls:
        kind = "worker" if call.get("role") not in ("reviewer", "critic", "consult") else "reviewer"
        try:
            seconds = (datetime.fromisoformat(call["end"]) - datetime.fromisoformat(call["start"])).total_seconds()
        except (KeyError, TypeError, ValueError):
            continue
        durations.setdefault(kind, []).append(seconds)
        if call.get("tokens"):
            tokens_by_kind.setdefault((kind, call.get("account")), []).append(weighted_tokens(call))
    result = {"jobs": len(contract["jobs"]), "calls": [sum(item[3] for item in plan), sum(item[4] for item in plan)],
              "reserve_percent": reserve, "accounts": {}}
    seconds = [0.0, 0.0]
    known_time = True
    for kind, _, brain, low, high in plan:
        span = spread(durations.get(kind, []))
        if span is None:
            known_time = False
        else:
            seconds[0] += low * span[0]
            seconds[1] += high * span[1]
        account = ACCOUNTS.get(brain.adapter.name, brain.adapter.name) if brain else "unassigned"
        entry = result["accounts"].setdefault(account, {"calls": [0, 0], "tokens": [0, 0], "models": set(),
                                                        "known_tokens": True})
        entry["calls"][0] += low
        entry["calls"][1] += high
        entry["models"].add(brain.model if brain else None)
        per_call = spread(tokens_by_kind.get((kind, account), []))
        if per_call is None:
            entry["known_tokens"] = False
        else:
            entry["tokens"][0] += low * per_call[0]
            entry["tokens"][1] += high * per_call[1]
    result["wall_time_seconds"] = [round(value) for value in seconds] if known_time else None
    for account, entry in result["accounts"].items():
        models = entry.pop("models")
        model = models.pop() if len(models) == 1 else None
        if not entry.pop("known_tokens"):
            entry["tokens"] = None
        samples = samples_for(calibration, account, model)
        entry["calibrated"] = bool(samples) and entry["tokens"] is not None
        if not entry["calibrated"]:
            continue
        entry["confidence"] = confidence(samples)
        entry["calibrated_runs"] = len(samples)
        if not model_calibrated(calibration, account, model):
            entry["confidence"] = "low"
            entry["model_note"] = uncalibrated_note(calibration, account, model)
        for limit in LIMITS:
            low = percent_band(calibration, account, model, entry["tokens"][0], limit)
            high = percent_band(calibration, account, model, entry["tokens"][1], limit)
            if low and high:
                entry[limit] = [round(low[0], 1), round(high[1], 1)]
        if "session" in entry:
            usable = max(1, 100 - reserve)
            entry["sessions_needed"] = max(1, math.ceil(entry["session"][1] / usable))
    result["schedule"] = schedule(result["accounts"], reserve, result["wall_time_seconds"])
    return result


WINDOWS_A_DAY = (4, 2)  # five-hour windows a day can hold: around the clock, or in the owner's working day


def schedule(accounts, reserve, seconds):
    """The whole plan as five-hour windows and days at the owner's reserve (P5-T11), each low–high, or
    None when no account is calibrated. Windows come from the busiest account's session % and from the
    wall time; days from the windows at ``WINDOWS_A_DAY``, and from the weeks its weekly % spans."""
    known = {name: entry for name, entry in accounts.items() if entry.get("calibrated") and "session" in entry}
    if not known:
        return None
    usable = max(1, 100 - reserve)
    windows, days = [], []
    for end in (0, 1):
        needed = max(1, *(math.ceil(entry["session"][end] / usable) for entry in known.values()))
        if seconds:
            needed = max(needed, math.ceil(seconds[end] / WINDOWS["session"].total_seconds()))
        weeks = max(1, *(math.ceil(entry["week"][end] / usable) for entry in known.values() if "week" in entry), 1)
        windows.append(needed)
        days.append(max(math.ceil(needed / WINDOWS_A_DAY[end]), 7 * (weeks - 1) + 1))
    return {"windows": windows, "days": days,
            "uncalibrated": sorted(name for name in accounts if name not in known and name != "unassigned")}


def schedule_text(plan, reserve):
    def band(pair):
        return str(pair[1]) if pair[0] == pair[1] else f"{pair[0]} to {pair[1]}"
    windows, days = plan["windows"], plan["days"]
    text = (f"about {band(windows)} five-hour window{'' if windows[1] == 1 else 's'} "
            + ("within a day" if days[1] == 1 else f"over {band(days)} days") + f", keeping your {reserve}% reserve")
    if plan["uncalibrated"]:
        text += f" (not counting {', '.join(plan['uncalibrated'])}: uncalibrated)"
    return text


def minutes(seconds):
    return f"{max(1, round(seconds / 60))} min"


def render(result):
    """The estimate as plain text, for `estimate` and the plan sheet."""
    low, high = result["calls"]
    lines = [f"Estimate: {result['jobs']} job{'' if result['jobs'] == 1 else 's'}, {low}–{high} AI calls"]
    time = result.get("wall_time_seconds")
    lines.append("  wall time: " + (f"{minutes(time[0])}–{minutes(time[1])}" if time else "unknown (no earlier calls)"))
    if result.get("schedule"):
        lines.append("  schedule: " + schedule_text(result["schedule"], result["reserve_percent"]))
    for account, entry in sorted(result["accounts"].items()):
        tokens = entry.get("tokens")
        size = f"{tokens[0]:,}–{tokens[1]:,} tokens" if tokens else "tokens unknown"
        if account == "unassigned":
            lines.append(f"  unassigned: {entry['calls'][0]}–{entry['calls'][1]} calls whose role has no brain "
                         "in the config yet ([roles] or --brain), so no plan % is shown")
            continue
        if not entry.get("calibrated"):
            lines.append(f"  {account}: {entry['calls'][0]}–{entry['calls'][1]} calls, {size}; uncalibrated "
                         "(record marked plan readings with `vesper usage record --before RUN` and "
                         "`--after RUN` around runs)")
            continue
        parts = [f"{account}: {size}"]
        if "session" in entry:
            parts.append("session {:.1f}–{:.1f}%".format(*entry["session"]))
        if "week" in entry:
            parts.append("weekly {:.1f}–{:.1f}%".format(*entry["week"]))
        if "sessions_needed" in entry:
            parts.append(f"{entry['sessions_needed']} session{'' if entry['sessions_needed'] == 1 else 's'} "
                         f"needed (keeping a {result['reserve_percent']}% reserve)")
        parts.append(f"confidence {entry['confidence']} ({entry['calibrated_runs']} calibrated runs)")
        lines.append("  " + ", ".join(parts))
        if entry.get("model_note"):
            lines.append("  " + entry["model_note"])
    return "\n".join(lines)


def configured_brains():
    """Role → Brain from the config, as `run` would choose them; None when no brain is mapped."""
    from .brains import Selection
    selection = Selection()

    def brain(role):
        try:
            if role == "design-review":
                return selection.designer(lambda: selection.reviewer(lambda: selection.worker("frontend")))
            return selection.reviewer(lambda: selection.worker("frontend")) if role == "reviewer" \
                else selection.worker(role)
        except BuilderError:
            return None
    return brain


def for_project(contract, bundle):
    from .brains import load_settings
    try:
        reserve = load_settings().get("limits.reserve_percent", 25)
        return estimate(contract, bundle, entries(), brains=configured_brains(), reserve=reserve)
    except BuilderError as exc:
        return {"error": str(exc)}


# Limit-aware scheduling (P2-T4) ---------------------------------------------------------------

from datetime import timedelta

WINDOWS = {"session": timedelta(hours=5), "week": timedelta(days=7)}


def parse_time(text):
    when = datetime.fromisoformat(text)
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def readings_for(rows, account, limit=None):
    """An account's readings in time order, as seen for one limit: a limit hit's reading (P5-T9) counts
    only for the limit it names, never for the other (whose value it merely carries), and a status-line
    reading (P5-T11) only for the windows it gave; with no limit, only the readings the owner took."""
    def counts(row):
        if row.get("source") == "limit":
            return limit is not None and row.get("limit") == limit
        if row.get("source") == "statusline":
            return limit in row["resets"]
        return True
    return sorted((row for row in rows if row.get("kind") == "reading" and row["account"] == account and counts(row)),
                  key=lambda row: parse_time(row["at"]))


def last_reading(rows, account, limit=None):
    readings = readings_for(rows, account, limit)
    return readings[-1] if readings else None


def hit_reset(reading, limit):
    """The reset time a recorded limit hit (P5-T9) or status-line reading (P5-T11) gave for `limit`, or None."""
    if reading and reading.get("source") == "statusline" and reading["resets"].get(limit):
        return parse_time(reading["resets"][limit])
    if reading and reading.get("source") == "limit" and reading.get("limit") == limit and reading.get("resets_at"):
        return parse_time(reading["resets_at"])
    return None


def window_reset(readings, reading, limit):
    """When the window ``reading`` fell in resets, as the status line gave it (P5-T11): with that reading, or
    with another of the same window, such as the one before a figure the owner typed. Never a limit hit's
    time, which can be the guard's own guess (``pause_for``) and hours late (review round 2 of PR #142)."""
    at = parse_time(reading["at"])
    given = (hit_reset(row, limit) for row in readings if row.get("source") == "statusline")
    return min((when for when in given if when and at < when <= at + WINDOWS[limit]), default=None)


def next_reset(rows, account, limit, now):
    """When the `limit` window should next reset: the last recorded reset (a reading lower than
    the one before it) plus whole windows, the first after `now`. A limit hit that is the last reading
    gives its own reset time (P5-T9). None when no reset is recorded."""
    readings = readings_for(rows, account, limit)
    told = window_reset(readings, readings[-1], limit) or hit_reset(readings[-1], limit) if readings else None
    if told and told > now:
        return told
    # A drop right after a recorded hit happened at the reset the CLI gave, not at the later reading.
    recorded = [hit_reset(earlier, limit) or parse_time(later["at"])
                for earlier, later in itertools.pairwise(readings) if later[limit] < earlier[limit]]
    known = [when for when in (*recorded[-1:], told) if when]
    if not known:
        return None
    reset = max(known)
    while reset <= now:
        reset += WINDOWS[limit]
    return reset


def certain_reset(rows, account, limit, reading, now):
    """When the window holding `reading` certainly reset by `now`: the earliest it could have
    reset (count usage from there); else None.

    Windows start at first use, so a reset is only certain inside the window that began at the
    last recorded drop, between P (the reading before the drop) and R (the reading that showed
    it). That window ended somewhere in (P + window, R + window]: it has certainly ended once now
    is past R + window, and the last reading must fall in it (before P + window). Usage counts from
    P + window, the earliest end, so calls after it are never dropped (round-3 review)."""
    readings = readings_for(rows, account, limit)
    # A lower figure before the reset the status line gave is a rounded one, not a new window (P5-T11).
    drops = [(earlier, later) for earlier, later in itertools.pairwise(readings) if later[limit] < earlier[limit]
             and not ((given := window_reset(readings, earlier, limit)) and given > parse_time(later["at"]))]
    if not drops:
        return None
    before, after = drops[-1]
    window = WINDOWS[limit]
    earliest, latest = parse_time(before["at"]) + window, parse_time(after["at"]) + window
    if parse_time(reading["at"]) < earliest and latest <= now:
        return earliest
    return None


def reading_base(reading, limit, rows, account, now):
    """(points, since) the guard counts `limit` from: the last reading and its time, or 0 from the reset
    once the window certainly reset after it: at the time the status line gave for that window (P5-T11), else
    as inferred from a recorded drop or a limit hit's own reset time (P5-T9)."""
    given = window_reset(readings_for(rows, account, limit), reading, limit)
    if given:
        reset_since = given if given <= now else None
    else:
        reset_since = certain_reset(rows, account, limit, reading, now)
        told = hit_reset(reading, limit)
        if told and told <= now:
            reset_since = max(filter(None, (reset_since, told)))
    if reset_since:
        return 0.0, reset_since.astimezone(UTC).isoformat(timespec="seconds")
    return reading[limit], reading["at"]


def tokens_since(rows, account, reading, start):
    """The weighted tokens logged on `account` from ``start`` (``reading_base``'s). A status-line reading
    (P5-T11) can fall inside a running call, so a call that ended after it counts too, in full."""
    edge = "end" if reading.get("source") == "statusline" else "start"
    return sum(weighted_tokens(row) or 0 for row in rows if row.get("kind") == "call"
               and row.get("account") == account and parse_time(row[edge]) >= parse_time(start))


def wait_until(hhmm, *, clock=None, sleep=None):
    """`run --start-after HH:MM`: wait for the next local HH:MM (today, else tomorrow)."""
    import re
    import sys
    import time
    match = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", hhmm or "")
    require(match, "--start-after takes a 24-hour time, for example 07:30")
    clock = clock or (lambda: datetime.now().astimezone())
    sleep = sleep or time.sleep
    now = clock().astimezone()  # HH:MM is local time
    target = now.replace(hour=int(match[1]), minute=int(match[2]), second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    print(f"vesper: waiting until {target:%Y-%m-%d %H:%M} before starting", file=sys.stderr, flush=True)
    while clock() < target:
        sleep(min(300, (target - clock()).total_seconds()))
    return target


def kind_of(role):
    return "reviewer" if role in ("reviewer", "critic", "consult") else "worker"


def design_reviewed(bundle, job):
    """True when the designer reviews this job's candidates before the code reviewer (P4-T3); that
    review runs on the designer brain (``brains("design-review")``)."""
    return bool(bundle.get("design_review")) and job["role"] == "frontend" and "designer" in bundle.get("team", {})


def attempt_calls(bundle, job, brains, explore=False):
    """(kind, brain, count) for one attempt of `job`: its worker call, its reviews (four lens
    reviews at full depth, P3-T4, plus the designer's for a frontend job, P4-T3) and, with
    ``explore``, its exploratory QA session (P3-T5)."""
    from .review_gate import LENSES
    calls = [("worker", brains(job["role"]), 1)]
    if "team" in bundle:
        full = (bundle.get("planning") or {}).get("depth") == "full"
        calls.append(("reviewer", brains("reviewer"), len(LENSES) if full else 1))
        if design_reviewed(bundle, job):
            calls.append(("reviewer", brains("design-review"), 1))
        if explore:
            from .exploratory import why_not
            if why_not(bundle, job) is None:
                calls.append(("worker", brains("qa"), 1))
    return calls


def project_attempt(bundle, job, rows, *, brains, explore=False):
    """({account: {"session": points, "week": points, "rate": {limit: guard rate}}}, notes): what the
    guard projects one attempt of `job` to use (P4-T0); ``project_calls`` on its calls."""
    return project_calls(attempt_calls(bundle, job, brains, explore), rows)


def project_calls(calls, rows):
    """What the guard projects ``calls`` ((kind, brain, count) each) to use, as ``project_attempt``.
    Each call is sized at the 80th percentile of its kind's logged calls (weighted tokens) and counted
    at the guard rate of its brain's model. An account missing from the result is uncalibrated, or its
    calls' sizes are unknown."""
    notes = []
    calibration = calibrate(rows)
    sizes = {}
    for row in rows:
        if row.get("kind") == "call" and row.get("tokens"):
            sizes.setdefault((kind_of(row.get("role")), row.get("account")), []).append(weighted_tokens(row))
    plan = {}
    for kind, brain, count in calls:
        if brain is not None:
            plan.setdefault(ACCOUNTS.get(brain.adapter.name, brain.adapter.name), []).append((kind, brain.model, count))
    projection = {}
    for account, items in sorted(plan.items()):
        if any((kind, account) not in sizes for kind, _, _ in items):
            continue
        entry = {"rate": {}}
        for limit in LIMITS:
            points, rates = 0.0, []
            for kind, model, count in items:
                rate, note = guard_rate(calibration, account, model, limit)
                if rate is None:
                    break
                if note and note not in notes:
                    notes.append(note)
                rates.append(rate)
                points += count * typical_bad(sizes[(kind, account)]) * rate / 1000
            else:
                entry[limit] = points
                entry["rate"][limit] = max(rates)
        if any(limit in entry for limit in LIMITS):
            projection[account] = entry
    return projection, notes


def limit_check(contract, bundle, job, rows, *, brains, reserve, now, explore=False, attempt=1, ignore_limits=False):
    """(pause or None, notes), checked before every attempt of a job (P4-T0): ``check_calls`` on the
    attempt's calls. A running attempt is never stopped: the runner calls this only between attempts."""
    pause, notes = check_calls(job["id"], f"{job['id']} attempt {attempt}", attempt_calls(bundle, job, brains, explore),
                               rows, reserve=reserve, now=now, ignore_limits=ignore_limits,
                               projected=project_attempt(bundle, job, rows, brains=brains, explore=explore))
    if pause:
        pause = {"job": job["id"], "attempt": attempt, **pause,
                 "resume": (f"run again after {pause['resets_at_local']} (local time), for example "
                            f"`run --start-after {pause['start_after']}`" if pause["start_after"] else
                            f"run again after {pause['resets_at_local']} (local time)" if pause["resets_at_local"] else
                            "record a new plan reading once the window has reset, then run again")}
    return pause, notes


def check_calls(name, subject, calls, rows, *, reserve, now, ignore_limits=False, projected=None):
    """(pause or None, notes): the reserve guard before ``calls`` ((kind, brain, count) each) start:
    one attempt of a job (``limit_check``), or one planning-stage writer's call (P5-T10). ``name`` (a job
    id or a command) and ``subject`` (with the attempt) name it in the notes. Pause when the last plan
    reading, the usage logged since it and the projected calls (``project_calls``) would cross 100%
    minus the reserve, for any account and limit. Calls since the reading count at the guard's rate.
    Calls projected above the threshold on their own start while the usage so far is below it, with a
    note, since no wait could bring them under (finding 93). With ``ignore_limits`` (the owner's
    override, P4-G, 15 Dec 2026) nothing pauses: every account and limit is still checked, and each one
    the calls would cross becomes a note. The pause's ``start_after`` is the local HH:MM a minute after
    a reset under 23 hours away, else None. ``projected`` is ``project_calls``'s answer when the caller has
    it (``limit_check`` asks ``project_attempt``)."""
    threshold = 100 - reserve
    projection, notes = projected or project_calls(calls, rows)
    notes = list(notes)
    oversized = []  # notes kept only when nothing pauses (calls that start despite their size)
    ignored = []  # with ignore_limits: one note per account and limit the calls would cross
    accounts = sorted({ACCOUNTS.get(brain.adapter.name, brain.adapter.name)
                       for _, brain, _ in calls if brain is not None})
    for account in accounts:
        if all(last_reading(rows, account, limit) is None for limit in LIMITS):
            notes.append(f"{account}: no plan reading yet, so {name} started without a limit check "
                         "(record one with `vesper usage record`)")
            continue
        entry = projection.get(account)
        if entry is None:
            notes.append(f"{account}: uncalibrated, so {name} started without a limit check")
            continue
        for limit in LIMITS:
            # P5-T9: each limit from its own last reading (a limit hit counts only for the limit it names).
            reading = last_reading(rows, account, limit)
            if limit not in entry or reading is None:
                continue
            # A window that certainly reset after the reading starts again from 0 at the reset.
            base, start = reading_base(reading, limit, rows, account, now)
            since = tokens_since(rows, account, reading, start)
            used = entry["rate"][limit] * since / 1000
            projected = base + used + entry[limit]
            if projected > threshold and entry[limit] > threshold and base + used < threshold:
                # The calls are projected above all a window allows over the reserve, so no wait can
                # bring them under: start while the window has room, and say so (owner, 12 Dec 2026,
                # P4-G finding 93). The guard still never stops a running attempt.
                oversized.append(f"{account}: {subject} is projected at {entry[limit]:.1f}% of "
                             f"the {limit} limit, more than the {threshold}% your reserve leaves, so waiting "
                             f"would not bring it under; it starts with {base + used:.1f}% used and may reach "
                             f"the limit before it finishes")
                continue
            if projected > threshold and ignore_limits:
                ignored.append(f"{account}: {subject} started with --ignore-limits: projected "
                               f"{projected:.1f}% of the {limit} limit, over the {threshold}% your reserve leaves; "
                               "it may reach the limit before it finishes")
                continue
            if projected > threshold:
                reset = next_reset(rows, account, limit, now)
                local = reset.astimezone() if reset else None
                soon = bool(reset) and reset - now < timedelta(hours=23)
                return {"account": account, "limit": limit,
                        "last_reading": base, "used_since": round(used, 1),
                        "job_estimate": round(entry[limit], 1), "projected": round(projected, 1),
                        "threshold": threshold,
                        "resets_at": reset.isoformat(timespec="minutes") if reset else None,
                        "resets_at_local": local.strftime("%Y-%m-%d %H:%M") if local else None,
                        "start_after": (local + timedelta(minutes=1)).strftime("%H:%M") if soon else None}, notes
    return None, notes + oversized + ignored


# Checking estimates (P2-T9) ------------------------------------------------------------------

STEP = 1  # plan readings are whole points, so a rise within one point of the band counts as inside


def run_key(value):
    """A run folder as one string, whichever spelling of its path a row used (symlinks resolved)."""
    from pathlib import Path
    return str(Path(value).resolve()) if value else None


def check_run(run, state, rows):
    """Compare, per account and limit, a run's observed rise after approval (the sum over its
    marked pairs taken after `approve`) with the estimate `approve` kept: inside, below, above or
    unchecked. Pairs around `review-plan` come before approval, so they calibrate but are left out."""
    run = run_key(run)
    report = {"run": run, "accounts": {}, "summary": []}
    approved = (state or {}).get("approved_at")
    estimate_kept = (state or {}).get("estimate")
    if not approved:
        report.update(result="unchecked", reason="the run is not approved yet")
        report["summary"].append("unchecked: the run is not approved yet")
        return report
    if not isinstance(estimate_kept, dict) or "accounts" not in estimate_kept:
        reason = "the approval kept no estimate" + (f" ({estimate_kept['error']})"
                                                    if isinstance(estimate_kept, dict) and "error" in estimate_kept
                                                    else " (approved before estimates were kept)")
        report.update(result="unchecked", reason=reason)
        report["summary"].append("unchecked: " + reason)
        return report
    since = parse_time(approved)
    for account, entry in sorted(estimate_kept["accounts"].items()):
        if account == "unassigned":
            continue
        ours = [reading for reading in readings_of(rows, account)
                if run_key(reading.get("run")) == run and parse_time(reading["at"]) >= since]
        pairs = [pair for pair in marked_pairs(rows, account)
                 if run_key(pair[0].get("run")) == run and parse_time(pair[0]["at"]) >= since]
        paired = {id(reading) for pair in pairs for reading in pair}
        calls = [row for row in rows if row.get("kind") == "call" and row.get("account") == account
                 and run_key(row.get("run")) == run and parse_time(row["start"]) >= since]
        open_part = None
        if not pairs:
            open_part = "no marked readings around the run's work after approval"
        elif any(id(reading) not in paired for reading in ours if reading.get("mark")):
            open_part = "a marked reading without its partner (a part not bracketed by marked readings)"
        elif any(not any(inside_window(call, *pair) for pair in pairs) for call in calls):
            open_part = "a part of the run's work is not bracketed by marked readings"
        results = report["accounts"][account] = {}
        for limit in LIMITS:
            band = entry.get(limit) if isinstance(entry, dict) else None
            item = {"band": band, "parts": len(pairs)}
            rises = [after[limit] - before[limit] for before, after in pairs]
            if pairs and all(rise >= 0 for rise in rises):
                item["observed"] = round(sum(rises), 2)
            if not band:
                item.update(result="unchecked", reason="the estimate approve kept has no band for this account "
                                                       "(it was uncalibrated)")
            elif open_part:
                item.update(result="unchecked", reason=open_part)
            elif "observed" not in item:
                item.update(result="unchecked", reason="the window reset inside a bracketed part")
            else:
                low, high = band
                observed = item["observed"]
                item["result"] = ("below" if observed < low - STEP else "above" if observed > high + STEP
                                  else "inside")
            results[limit] = item
            text = f"{account} {limit}: "
            if "observed" in item:
                points = item["observed"]
                text += (f"rose {points:g} point{'' if points == 1 else 's'} over {len(pairs)} marked "
                         f"part{'' if len(pairs) == 1 else 's'}")
            else:
                text += "no observed rise"
            if band:
                text += f"; approved band {band[0]:.1f}–{band[1]:.1f}%"
            text += f" → {item['result']}" + (f" ({item['reason']})" if "reason" in item else "")
            report["summary"].append(text)
    found = [item["result"] for account in report["accounts"].values() for item in account.values()]
    report["result"] = ("unchecked" if not found else
                        "outside" if any(value in ("below", "above") for value in found) else
                        "unchecked" if "unchecked" in found else "inside")
    return report


def has_marked_readings(run, state, rows):
    """Whether a marked reading for this run was taken after its approval (`status` shows the check)."""
    approved = (state or {}).get("approved_at")
    return bool(approved) and any(row.get("kind") == "reading" and row.get("mark")
                                  and run_key(row.get("run")) == run_key(run)
                                  and parse_time(row["at"]) >= parse_time(approved) for row in rows)
