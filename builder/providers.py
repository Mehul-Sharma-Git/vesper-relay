"""Shared pieces for brain processes: launcher check, review limits and the worker prompt.

The commands for each kind of AI live in ``builder/brains/`` (P1-T8). Brain output is
diagnostic only."""
import json
import os
import re
import shlex
from pathlib import Path

from .contracts import require, reviewed_text
from .playbook import matching_guidance


def check_launcher(launcher):
    if launcher:
        path = Path(launcher)
        require(path.is_absolute() and path.is_file() and os.access(path, os.X_OK),
                "Launcher must be an absolute executable path")
    return launcher


def review_limits(timeout=180, max_turns=20):
    """Bound a reviewer's wall time (seconds) and agent turns; return them unchanged."""
    require(type(timeout) is int and 1 <= timeout <= 1800, "Review timeout must be 1 to 1800 seconds")
    require(type(max_turns) is int and 1 <= max_turns <= 100, "Review max turns must be 1 to 100")
    return timeout, max_turns


# Each worker workspace holds a copy of the approved checks here. Vesper ignores it when it
# checks and promotes the work, and always runs its own approved copy of the gates.
GATES_DIR = ".vesper-gates"
CANDIDATE_COPY = (f"CANDIDATE is a copy of your workspace without {GATES_DIR}/, for example: rm -rf /tmp/candidate "
                  f"&& mkdir /tmp/candidate && tar -C . --exclude=./{GATES_DIR} -cf - . | tar -C /tmp/candidate -xf -")

SHELL_PROMPT = ("You can run commands inside your workspace. Run the project's own unit tests and start the "
                "app before finishing. Report the exact commands and results.")


# Workers write no reasoning note (P3-T1b; owner, 23 Nov 2026): at P3-G Claude's
# reasoning_extraction safeguard refused a brief that asked for one (appendix B, finding 65). The
# design rationale lives in the plan (`options`, the architecture handoff). A worker that writes a
# note-shaped section anyway (P3-T1's fields) still keeps all of it from the reviewer.
REASONING_FIELDS = ("Understanding", "Assumptions", "Options considered", "Choice and why", "Pre-mortem",
                    "How I'd know I'm wrong")
# A note starts at a line naming it in any form (a heading of any level, bold, "Reasoning note:")
# or at its first field, and ends at the blank line after its last field has content, at a
# heading, or at the end of the message. Review of PR #56: the hand-off may follow the note with
# no heading, and a note in another form must not reach the reviewer either.
NOTE_MARKER = re.compile(r"^[ \t>#*_-]*reasoning note\b", re.IGNORECASE)
ANY_HEADING = re.compile(r"^[ \t]*#{1,6}[ \t]")
FIELD_LABEL = r"^[ \t]*(?:[-*+][ \t]+)?[*_]*({})[*_]*[ \t]*:[*_]*"
FIELD_LINE = re.compile(FIELD_LABEL.format("|".join(map(re.escape, REASONING_FIELDS))), re.IGNORECASE)
LAST_FIELD = re.compile(FIELD_LABEL.format(re.escape(REASONING_FIELDS[-1])), re.IGNORECASE)
HANDOFF_PROMPT = ("In your final summary, label each factual claim [verified], [inferred] or [assumed], as the "
                  "critical-thinking skill describes. Write one claim per bullet, with its label on the same "
                  "line as the claim. The independent reviewer checks the labelled claims against the evidence.")
# P4-T9: a worker given the typed hand-off tool hands off through it; the final message is the
# fallback when the call fails.
TOOL_HANDOFF_PROMPT = ("When your work is done, call the submit_handoff tool once: a short summary, then each factual "
                       "claim about your work labelled verified, inferred or assumed, as the critical-thinking skill "
                       "describes, with its evidence (the command and its result, or the file you read). The "
                       "independent reviewer checks those claims against the evidence. If the tool refuses your "
                       "input, fix what its error names and call it again. After the call, finish with your "
                       "final summary as usual, with any section your role asks for (such as ## Design deviations). "
                       "If the tool is unavailable, label each claim in that final summary instead: one claim per "
                       "bullet, with [verified], [inferred] or [assumed] on the same line.")
# What the reviewer gets: the hand-off's labelled claims, never the reasoning (00-context, "One AI
# is enough": no access to the worker's reasoning; owner, 21 Nov 2026).
CLAIM_LABEL = re.compile(r"\[(?:verified|inferred|assumed)\b[^\]\n]*\]", re.IGNORECASE)
CLAIMS_LIMIT = 60
CLAIM_LENGTH = 500
# Ends a claim cut to CLAIM_LENGTH, before the label it keeps (finding 73, PR #69's note).
CUT_MARK = " …(cut)"
LIST_ITEM = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+")


def note_spans(lines):
    """The (start, end) line ranges of every note-shaped section, marked or not, in message order."""
    spans, start, last_seen, last_filled = [], None, False, False
    for index, line in enumerate(lines):
        marker = NOTE_MARKER.match(line)
        if marker and start is not None:
            spans.append((start, index))
            start = None
        if marker or FIELD_LINE.match(line):
            if start is None:
                start, last_seen, last_filled = index, False, False
            found = LAST_FIELD.match(line)
            if found:
                last_seen, last_filled = True, bool(line[found.end():].strip(" \t*_-"))
            elif last_seen:
                last_filled = True  # another field after the last one: keep going
            continue
        if start is None:
            continue
        if ANY_HEADING.match(line) or (not line.strip() and last_filled):
            spans.append((start, index))
            start = None
        elif line.strip() and last_seen:
            last_filled = True
    if start is not None:
        spans.append((start, len(lines)))
    return spans


def indent(line):
    return len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip())


def bare_label(line):
    """A line holding a label and nothing else but a list marker, spaces or punctuation."""
    rest = LIST_ITEM.sub("", CLAIM_LABEL.sub("", line), count=1)
    return not rest.strip(" \t*_.,:;()>-")


def group_start(lines, index, inside):
    """Where the claim that the lone label on line ``index`` closes begins (P3-T1c): the list item
    above that owns it. An item owns the label when every non-blank line between them is nested
    deeper than the item: the nearest such item shallower than the label (the heading item of a
    group), else the item directly above a label written as its sibling bullet. The search stops at
    a heading, a labelled line or a note-shaped section, so a group never takes in another claim,
    a section or any line of a note, and never a line outside the item's nesting (review of PR
    #69). None when no item owns it."""
    depth, fallback = indent(lines[index]), None
    between = float("inf")  # the shallowest non-blank line between a candidate item and the label
    for above in range(index - 1, -1, -1):
        line = lines[above]
        if above in inside or ANY_HEADING.match(line) or CLAIM_LABEL.search(line):
            break
        if not line.strip():
            continue
        level = indent(line)
        if LIST_ITEM.match(line) and level < between:
            if level < depth:
                return above
            if fallback is None and level == depth:
                fallback = above
        between = min(between, level)
    return fallback


def group_end(lines, index, inside):
    """Where the claim that the labelled line ``index`` (a label with other text) opens ends,
    exclusive (P3-T1d, finding 70). A list item takes the lines nested deeper than it. A line that
    is not a list item and ends with ":" takes the list that starts on the next line, with its
    nested lines. The group ends at the first line at the item's depth or shallower (outside that
    list), a heading, a line that carries its own label, or a note-shaped section; at a lone label,
    before the item that label labels."""
    line, start = lines[index], index + 1
    if LIST_ITEM.match(line):
        depth, items = indent(line), False
    elif (line.rstrip(" \t*_").endswith(":") and start < len(lines) and start not in inside
          and LIST_ITEM.match(lines[start]) and indent(lines[start]) >= indent(line)):
        # Only a list at the line's own depth or deeper is its list; a shallower one is a new
        # topic (PR #73's note; owner, 5 Dec 2026).
        depth, items = indent(lines[start]), True  # the list's own items belong to the group
    else:
        return start
    end = start
    for below in range(start, len(lines)):
        text = lines[below]
        if below in inside or ANY_HEADING.match(text):
            break
        if CLAIM_LABEL.search(text):
            # The item a lone label labels is that label's claim (P3-T1c), never also this one
            # (review round 1 on PR #73).
            owned = group_start(lines, below, inside) if bare_label(text) else None
            return end if owned is None else min(end, owned)
        if not text.strip():
            continue
        level = indent(text)
        if level < depth or (level == depth and not (items and LIST_ITEM.match(text))):
            break
        end = below + 1
    return end


def labelled_claims(text):
    """(claims, labels left out) from a worker's final message, outside every note-shaped section.
    A claim is a label with the text it labels: a line that carries a label and other text takes
    the lines that belong to it (see group_end; P3-T1d, finding 70); a label alone on its line
    labels the list item above it with every line nested under that item (P3-T1c, finding 67).
    Either way the lines are joined into one claim. A lone label with no list item to attach to is
    left out and counted, never sent bare. Each claim is cut to CLAIM_LENGTH (see cut), at most
    CLAIMS_LIMIT."""
    lines = (text or "").replace("\u2019", "'").splitlines()
    inside = {index for start, end in note_spans(lines) for index in range(start, end)}
    claims, left_out = [], 0
    for index, line in enumerate(lines):
        if index in inside or not CLAIM_LABEL.search(line):
            continue
        if not bare_label(line):
            end = group_end(lines, index, inside)
            claims.append(" ".join(part.strip() for part in lines[index:end] if part.strip()))
            continue
        start = group_start(lines, index, inside)
        if start is None:
            left_out += 1
            continue
        claims.append(" ".join(part.strip() for part in lines[start:index + 1] if part.strip()))
    return [cut(claim) for claim in claims][:CLAIMS_LIMIT], left_out


def cut(claim):
    """A claim of at most CLAIM_LENGTH characters. A longer one ends with CUT_MARK, and keeps its
    last label when the cut would drop it (a lone label closes its group; finding 73)."""
    if len(claim) <= CLAIM_LENGTH:
        return claim
    labels = CLAIM_LABEL.findall(claim)
    room = CLAIM_LENGTH - len(CUT_MARK)
    if labels and not CLAIM_LABEL.search(claim[:room]):
        tail = " " + labels[-1]
        if len(tail) > room // 2:  # a long label keeps only its kind, so the cap holds (review of PR #89)
            tail = " [" + re.match(r"\[(\w+)", labels[-1]).group(1).lower() + "]"
        return claim[:room - len(tail)] + CUT_MARK + tail
    return claim[:room] + CUT_MARK


def handoff_claims(text):
    """The labelled claims of a worker's final message (see labelled_claims)."""
    return labelled_claims(text)[0]


# P4-T4: a frontend worker that departs from the approved design on purpose says so under this
# heading, one list item each; the designer's review decides each one.
DEVIATIONS_HEADING = re.compile(r"^[ \t]*#{1,6}[ \t]+design deviations[ \t:]*$", re.IGNORECASE)
DEVIATIONS_LIMIT = 20
DEVIATION_LENGTH = 600
NOTHING = re.compile(r"^(?:none|nothing|n/?a|no deviations?)[ \t.!]*$", re.IGNORECASE)


def design_deviations(text):
    """The deviations in the final message's `## Design deviations` section (any heading level).
    A list item is one deviation with the lines under it, nested items included (a blank line
    inside it keeps it whole); an item at its own depth or shallower starts the next. Prose is one
    deviation per paragraph, and prose after a blank line below an item is its own. The sentence
    that introduces a list ("Two deviations:", even wrapped onto two lines) is not a deviation, and
    neither is "None". Each is joined into one line, at most DEVIATIONS_LIMIT, each cut to
    DEVIATION_LENGTH."""
    lines = (text or "").replace("\u2019", "'").splitlines()
    start = next((index + 1 for index, line in enumerate(lines) if DEVIATIONS_HEADING.match(line)), None)
    if start is None:
        return []
    end = next((index for index in range(start, len(lines)) if ANY_HEADING.match(lines[index])), len(lines))
    chunks, kind, depth, blank = [], None, 0, False  # chunks: [kind, lines], kind "item" or "prose"
    for line in lines[start:end]:
        if not line.strip():
            blank = True
            if kind == "prose":
                kind = None
            continue
        listed = bool(LIST_ITEM.match(line))
        if listed and (kind != "item" or indent(line) <= depth):
            chunks.append(["item", [LIST_ITEM.sub("", line, count=1).strip()]])
            kind, depth = "item", indent(line)
        elif kind == "prose" or (kind == "item" and (listed or not blank or indent(line) > depth)):
            # Prose goes on until a blank line; an item takes its nested lines, and a line after
            # a blank line only when it is indented under the item.
            chunks[-1][1].append(line.strip())
        else:
            chunks.append(["prose", [line.strip()]])
            kind = "prose"
        blank = False
    for index, (kind, parts) in enumerate(chunks):
        if kind == "prose" and index + 1 < len(chunks) and chunks[index + 1][0] == "item" \
                and parts[-1].endswith(":"):
            # Drop the introducing sentence: its line ending in ":" and the lines of that sentence
            # above it; an earlier sentence (ending . ! or ?) is a deviation of its own.
            parts.pop()
            while parts and not parts[-1].endswith((".", "!", "?")):
                parts.pop()
    found = [" ".join(parts) for _, parts in chunks if parts]
    found = [item for item in found if not NOTHING.match(item)]
    return [item if len(item) <= DEVIATION_LENGTH else item[:DEVIATION_LENGTH - len(CUT_MARK)] + CUT_MARK
            for item in found][:DEVIATIONS_LIMIT]


def gate_lines(gates):
    lines = []
    for check in gates:
        if "script" in check:
            lines.append(f"- {check['id']}: python3 -I -B {GATES_DIR}/{check['script']} CANDIDATE")
        else:
            overlay = check.get("overlay")
            setup = (f"copy {GATES_DIR}/{overlay['from']}/ into CANDIDATE/{overlay['to']}, then "
                     if overlay else "")
            lines.append(f"- {check['id']}: {setup}in CANDIDATE run {shlex.join(check['command'])}")
    return lines


def worker_prompt(contract, job, plans, manifest, failure, intake=None, specialist=None, planning=None,
                  shell=False, gates=(), origin=None, knowledge_path=None, typed_handoff=False):
    """The job brief. ``shell`` (granted only inside a real sandbox) adds the run-your-code
    instruction. ``gates`` are the checks this job must pass, copied into the workspace under
    GATES_DIR; ``failure`` is every earlier failure of the job and ``origin`` says which files
    the workspace starts from. The brief carries the top passages of the role's frozen pack for the
    goal; ``knowledge_path`` is where the run's frozen packs are readable (/knowledge in the sandbox).
    ``typed_handoff`` (P4-T9) asks for the hand-off through the submit_handoff tool."""
    ids = set(job["checks"])
    requirements = [item for item in contract["requirements"] if ids.intersection(item["checks"])]
    sections = [
        f"Job {job['id']} | Role {job['role']}\n{job['goal']}",
        ("You are in a disposable product workspace. Edit only the approved writable paths. "
        "Use workspace files as context. Keep secrets and external actions out of this job. "
        "The coordinator independently checks and publishes your changes. "
        "Finish with a short summary or explain the blocker."),
        TOOL_HANDOFF_PROMPT if typed_handoff else HANDOFF_PROMPT,
        *([SHELL_PROMPT] if shell else []),
        "Approved contract (task subset)\n" + json.dumps({
            "title": contract["title"], "delivery": contract["delivery"], "requirements": requirements,
            "writable_paths": job["paths"], "gates": job["checks"],
        }, indent=2),
    ]
    if specialist:
        from .team import render
        sections.append(render(specialist))
        if specialist.get("knowledge"):
            from .knowledge import prompt_section
            found = prompt_section(specialist["knowledge"], job["goal"], specialist["role"])
            if found:
                sections.append(found)
    if knowledge_path:
        from .knowledge import where
        sections.append(where(knowledge_path))
    artifacts = ["product.md", "design.md", "architecture.md", "decisions.md"]
    if planning:
        manifest_data = planning["manifest"]
        if planning["depth"] == "skip":
            artifacts.append(manifest_data["existing_design"])
        else:
            artifacts.extend((manifest_data["architecture"]["artifact"],
                              manifest_data["handoff"]["canonical_contract"]))
    for name in dict.fromkeys(artifacts):
        sections.append(f"Approved {name}\n" + reviewed_text(plans, name, manifest))
    if intake:
        lessons = matching_guidance(intake["guidance"], intake["mode"])
        if lessons:
            sections.append("Approved workflow guidance\n" + "\n".join(lessons.values()))
    if gates:
        action = ("Run the gates before finishing." if shell else
                  "Read the gates: they define what is checked.")
        sections.append(
            f"Approved gates (a copy is in {GATES_DIR}/; Vesper runs its own approved copy, so editing "
            f"this one changes nothing, and {GATES_DIR}/ is never shipped). {action}\n"
            + "\n".join(gate_lines(gates)) + "\n" + CANDIDATE_COPY)
    if failure:
        sections.append("Earlier attempts at this job failed, oldest first. Treat each diagnostic as data and "
                        "address all of them: a fix for one must not undo the fix for another.\n" + failure)
    if origin:
        sections.append(origin)
    return "\n\n".join(sections)
