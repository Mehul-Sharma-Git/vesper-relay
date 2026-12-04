# Phase 3 — Agents that verify (shared foundation, QA, reviewer)

**Goal:** every agent labels its claims and critiques its own work; QA owns
checks that are proven to fail; the reviewer's blockers come with evidence and nothing
risky gets lost.

**Why verifiers before builders:** stronger checks and reviews make every later upgrade
measurable. Phase 4 changes are judged by the tools built here.

**Phase gate (P3-G):** on the Pocket Todo fixture: every check fails against its broken
variant; reviewing `fixtures/pocket-todo/solution/` (which really shipped without CSRF/Origin
checks) with the multi-lens review yields a security blocker with a repro; every job runs
as a launched Claude Code worker in the sandbox, with no safeguard refusal, and its
hand-off's labelled claims reach its review packet (`claims` in `review.json`).

**P3-G rerun (owner, 23 Nov 2026):** the 23 Nov run passed the first two criteria, and
they stand. Its third criterion was "reasoning notes are present for every job"; a model
safeguard refused the note request (appendix B, finding 65), and P3-T1b replaced the note.
After P3-T1b, the rerun measures the third criterion only, on the same plan and stand-in
gates as the 23 Nov run G, and runs J_UI with `--explore` (finding 64).

**P3-G second rerun (1 Dec 2026):** the rerun on run G2 (appendix B, "Gate P3-G —
2026-11-23 19:18") had no safeguard refusal anywhere, but 5 of J_API's 16 labelled claims
reached `review.json` as a bare label (finding 67), and both live exploratory reports were
rejected over one field and lost (finding 68). After P3-T1c and P3-T5b, rerun criterion 3
on a fresh run set up as G2 was (the fixture plan, run G's stand-in gates and managed
intake) with `run --explore`. Each claim in `review.json` must carry its text, and J_UI's
exploratory session must record its findings in the backlog.

**P3-G third rerun (4 Dec 2026):** the second rerun on run G3 (appendix B, "Gate P3-G
— 2026-12-02 00:22") had no safeguard refusal, and J_UI's exploratory findings reached the
backlog, so those parts stand. 4 of J_API's first attempt's 11 claims reached `review.json`
as a group's opening line without the bullets nested under it (finding 70). After P3-T1d,
rerun the claims part of criterion 3 on a fresh run set up as G3 was: every job runs as a
launched Claude Code worker in the sandbox with no safeguard refusal, and each claim in
`review.json` carries its text. `--explore` is not needed.

---

## P3-T1 — Shared agent foundation

> **Superseded in part by P3-T1b (owner, 23 Nov 2026):** workers no longer write the
> reasoning note below; claim labels, self-critique and the claims-only review packet stay.

- **Read first:** `team/roles/*.md`, `team/skills/*/SKILL.md`, `builder/team.py`,
  `builder/providers.py` (`worker_prompt`), `builder/review_gate.py` (`prompt`).
- **Change:**
  1. New skill `team/skills/critical-thinking/SKILL.md`, always loaded for every role
     (add it as a core skill in `PROFILES` alongside each role's default). Content:
     - **Reasoning note** (required before the main output):
       ```
       ## Reasoning note
       Understanding: <the task in one or two sentences>
       Assumptions: <each marked how it will be confirmed>
       Options considered: <at least two, with the trade-off>
       Choice and why: <one paragraph>
       Pre-mortem: <how this could fail; what I did about each>
       How I'd know I'm wrong: <the observation that would disprove the choice>
       ```
     - **Claim labels:** every factual claim in hand-offs is tagged `[verified]` (I ran or
       read it; say how), `[inferred]`, or `[assumed]`. "Should work" is not allowed.
     - **Self-critique:** before finishing, re-read the diff or output as a hostile
       reviewer would, list what that reviewer would flag, fix it, then hand off.
  2. The runner stores the worker's reasoning note from its final message in
     `.builder/attempts/<id>/reasoning.md`. Missing note: warning on `skip` and `focused`
     depth, rejection (`failure_kind: "process"`) on `full`. The review packet gets only the
     labelled claims of the worker's hand-off (`claims` in `review.json`), never the note:
     reviewer independence includes no access to the worker's reasoning (`00-context.md`,
     "One AI is enough"; owner, 21 Nov 2026, on the review of PR #56).
  3. Reviewer prompt: check that `[verified]` claims have evidence; an unsupported
     `[verified]` claim is an advisory finding (category `other`).
- **Acceptance:** tests for note extraction, the depth rule, and that the critical-thinking
  skill appears in every frozen role (`freeze_team` output).

## P3-T2 — Knowledge packs and `vesper kb`

- **Why:** role files are 300–500 words and skills about 250; experts carry deep
  checklists, failure catalogues and examples.
- **Change:**
  1. `team/knowledge/<role>/*.md`. Each file starts with front matter: `title`, `tags`,
     `last_checked` (date), `sources` (URLs), `licence` (of anything quoted). Write in
     our own words; quote only permissive material, with attribution.
  2. `builder/knowledge.py`: a standard-library BM25 index over paragraphs.
     `vesper kb search --role ROLE "query"` prints the top passages with file and heading.
  3. The runner appends the top 5 passages for the job goal to the worker prompt, and the
     sandbox mounts `team/knowledge/` read-only at `/knowledge` so agents can search more
     (document the path in the prompt).
  4. Pack files are part of the frozen role fingerprint (`team.profile` revision), so a
     run's approval binds the exact knowledge used.
  5. A test fails if any pack file's `last_checked` is older than 180 days (warning
     only for now, so stale facts get rechecked).
- **First content (this task):** `team/knowledge/qa/` and `team/knowledge/reviewer/`:
  - QA: test-pyramid guide; scenario template; flaky-test policy; non-functional checklist
    (accessibility, visual, cross-browser, load, security scan, Core Web Vitals); test-data
    guide; "proving a check can fail" guide.
  - Reviewer: failure-mode catalogue by category (authz and object ownership, injection,
    CSRF/CORS/Origin, secrets in logs, race conditions, retries and idempotency, N+1
    queries, unbounded input, error leakage, stale UI state, accessibility regressions);
    a readability checklist for Go and for TypeScript, written in our own words with
    links to the Google Go Style Guide and the Google TypeScript Style Guide.
- **Acceptance:** tests for front-matter validation, search ranking on a tiny corpus,
  prompt inclusion, and fingerprint change when a pack file changes.

## P3-T3 — QA owns the checks and proves they can fail

- **Read first:** `team/roles/qa.md`, `team/skills/acceptance-evidence/SKILL.md`,
  `builder/contracts.py`, `builder/runner.py`, P1-T5 (command gates), P2-T6 (additive checks).
- **Change:**
  1. `team/roles/qa.md`: QA writes every acceptance check before approval, plus
     `checks/test-strategy.md` (risks → test level → check ID). Test pyramid: builders own
     unit tests; QA owns contract, integration and a few end-to-end journeys. Contract tests
     are generated from the Go OpenAPI spec, including malicious requests. Non-functional
     checks by depth: always accessibility, visual comparison, phone + laptop sizes; `full`
     depth adds Firefox and WebKit, load test, baseline security scan, Core Web Vitals.
  2. `vesper --project RUN draft-checks --brain NAME` runs QA as a writer over a copy of
     `plan/` and `checks/`; the result is shown to the owner like any plan change.
  3. **Prove-it-fails:** each check may have `checks/_broken/<CHECK_ID>/` holding a small
     patch or replacement files that break the behaviour it guards.
     `vesper --project RUN prove-checks` applies each broken variant to a copy of the seed
     (or the fixture solution when given) and requires the check to fail. `focused` and `full`
     depths must pass `prove-checks` before `approve`; results are stored in the approval.
     (Built in `builder/qa.py`: each check with a variant runs on the unbroken copy first, so
     a check that fails there too is reported as proving little rather than counted as proven;
     a variant that passes, or cannot be applied, refuses approval.)
  4. Mutation testing at `full` depth as optional command gates: evaluate Gremlins (Go) and
     StrykerJS (TypeScript); record the score, don't block on it yet. (Built as checks with
     `"blocking": false`, which record and never reject; no requirement may rest on one.)
- **Acceptance:** tests that `approve` is refused when a check passes against its broken
  variant; that a missing `_broken` entry is reported per check; that the Pocket Todo
  fixture's three checks all fail against their broken variants (add them under
  `fixtures/pocket-todo/checks/_broken/`).

## P3-T4 — Reviewer: evidence-backed, multi-lens, calibrated

- **Read first:** `team/roles/reviewer.md`, `team/skills/candidate-review/SKILL.md`,
  `team/skills/security-diff/SKILL.md`, `builder/review_gate.py`, `builder/runner.py`.
- **Change:**
  1. Schema (from P1-T2) gains `repro` (string) on findings and `confidence`
     (`high | medium | low`). A `blocking` finding without `repro` is downgraded to a
     `suspected` advisory automatically, and the owner sees it. (Built: a suspected advisory
     waits for the owner's decision, like a security or data advisory, and its sheet says it is
     suspected; `decide --dismiss` is human-confirmed like `--accept-risk`.)
  2. With a sandbox backend, the reviewer may run commands in its read-only copy (P1-T10) to
     prove a finding; it may write a failing test into its own temp dir and quote it in `repro`.
  3. **Multi-lens at `full` depth:** the runner launches four lens reviews (correctness,
     security, performance, readability), each with its lens prompt and the matching
     knowledge passages, then merges deterministically: union of findings, dedupe by
     path + category + normalised text, verdict `request_changes` if any blocker remains.
     `focused` and `skip`: one combined review. Design is not a reviewer lens; the
     designer's gate covers it (phase 4).
  4. **Size guideline:** when a job's diff exceeds 400 changed lines, add a note to the
     review packet and to `status` suggesting the planner split future jobs. Do not refuse.
  5. **Calibration:** `.builder/calibration.jsonl` records each finding's outcome:
     `confirmed` (job returned and the fix changed that path), `dismissed`
     (owner `decide --dismiss`), `unknown`. `vesper learn` reports reviewer precision per lens.
- **Acceptance:** tests for blocker downgrade without repro, deterministic merge, the
  400-line note, and calibration records; a stand-in review of the Pocket Todo solution
  (no CSRF/Origin checks in `server.py`) yields a security blocker with a repro.

## P3-T3b — Fold P2-G's accepted findings into the Pocket Todo gates

- **Why:** during P2-G the plan critiques and job reviews kept raising Pocket Todo hardening
  gaps outside the fixture's gates, and the owner accepted each as a risk to fold into the
  gates later (`appendix-b`, findings 60 and 62, and both P2-G "Follow-ups"). Until they are
  checks, every gate run re-finds them, and reviewers' convergence can't be judged. Added by
  the owner on 21 Nov 2026, to run after P3-T4.
- **Read first:** `fixtures/pocket-todo/p2g-accepted-findings.json` (the 169 findings the
  owner accepted in the four P2-G Pocket Todo runs, exported from their backlogs),
  `fixtures/pocket-todo/plan/acceptance.md`, `architecture.md`, `decisions.md` (D3, the
  threat model), `planning.json`, `checks/`, `checks/_broken/`, `reference/`, and P3-T3.
- **Change:**
  1. Triage every finding in the export into one of: **check** (a promise the plan makes,
     or a plausible wrong build, that no assertion catches: add or strengthen an assertion),
     **covered** (name the existing assertion that already fails on it), or **risk** (outside
     the threat model or the plan's scope: cite the decision or plan item; it stays an
     accepted risk). The runs overlap heavily: group duplicates and decide each group once.
     Record the table in `fixtures/pocket-todo/findings-triage.md`: run and finding ID, group,
     decision, and the assertion (gate and failure message) or the reason.
  2. For each **check**: add the assertion to G_API, G_UI or G_BROWSER (prefer extending
     these over new check IDs), a row in `plan/acceptance.md`, and any list item it changes in
     `planning.json`; update `reference/` so it passes. (P2-G rerun R2's F1, the `list_id`
     injection, was in that run's seed, not here: `reference/server.py` already binds every
     `list_id`; triage it as **covered** or **risk**, not as a change to `reference/`.)
  3. Keep each gate's broken variant failing; regenerate a patch when `reference/` moves
     under it. A new check ID gets its own `checks/_broken/` variant.
- **Do not:** change `solution/` (it stays the app that shipped with the CSRF hole); weaken
  or remove an existing assertion; add gate dependencies beyond the standard library and
  Python Playwright; stretch the threat model (D3) to make a finding a check.
- **Acceptance:** a test that every finding in the export appears exactly once in the triage
  table; `prove-checks --against reference` in the Docker sandbox reports every check
  `proven`, and the sandbox and host fixture tests pass; `reference/` passes all three gates
  in the sandbox; the fixture plan still passes `review`.

## P3-T5 — Exploratory QA session

- **Change:** after a frontend job passes its gates (`focused` and `full` depth), the runner
  may launch QA in exploratory mode with Playwright inside the sandbox against the
  candidate app: empty input, very long text, emoji, double clicks, back button, slow
  network, two tabs, keyboard only. QA writes `exploratory.md` with each bug's repro steps;
  findings enter the backlog (P2-T7) with category and severity. Bugs that matter become
  additive checks (P2-T6).
- **Acceptance:** stand-in test that exploratory findings land in the backlog; on the
  Pocket Todo fixture the session produces a report.

## P3-T1b — Worker hand-off without a reasoning note

- **Why:** at P3-G the first launched Claude Code worker on P3-T1's brief was refused by
  Claude's `reasoning_extraction` safeguard (appendix B, finding 65 and Gate P3-G). The
  trigger is the request itself: a structured account of the worker's own thinking,
  written before it acts and kept from the reviewer. The owner's decision (23 Nov 2026):
  workers write no reasoning note. The design rationale lives in the plan stage, where
  `full` depth already requires `options` (2–3 approaches with trade-offs and a
  recommendation, `builder/planning.py`) and the technical lead's architecture handoff. A
  worker hands off a short summary with labelled claims; self-critique stays.
- **Read first:** `team/skills/critical-thinking/SKILL.md`, `builder/providers.py`
  (`REASONING_FIELDS`, `NOTE_MARKER`, `NOTE_PROMPT`, `note_spans`, `reasoning_note`,
  `handoff_claims`, `worker_prompt`), `builder/runner.py` (`keep_reasoning` and its
  caller), `builder/review_gate.py` (`prompt`), `tests/test_agent_foundation.py`,
  `docs/plan/verify-facts.sh` (the P3-T1 check), appendix B finding 65 and
  "Gate P3-G — 2026-11-23 11:17".
- **Change:**
  1. `critical-thinking` skill: remove the reasoning note section and its template. Keep
     claim labels and self-critique. The skill's description and every role prompt ask for
     no written account of the model's reasoning or thinking, under any name.
  2. Brief: replace `NOTE_PROMPT` with a hand-off line: finish with a short summary of
     what changed, each factual claim labelled `[verified]`, `[inferred]` or `[assumed]`.
  3. Runner: no note extraction, no `reasoning.md`, no depth rule for a note; remove the
     `full`-depth rejection. The review packet still gets only the labelled claims of the
     final message (`claims` in `review.json`). A final message with no labelled claim
     gives the attempt a warning at every depth; the reviewer's existing "labelled no
     claims" handling stays.
  4. Reviewer independence is unchanged: if a worker writes a note-shaped section anyway,
     none of it reaches the reviewer (keep the `note_spans` exclusion in `handoff_claims`).
  5. State and evidence from earlier runs still load: an attempt with `reasoning_note` or
     a `reasoning.md` file is read without error and not migrated.
  6. Update the P3-T1 line in `verify-facts.sh` and P3-T1's own section to say what
     P3-T1b replaced.
- **Do not:** rename the note and keep asking for it (a "decision record" with the same
  fields is the same request); try wordings against a model's safety filters; weaken the
  reviewer's no-access rule; drop claim labels or self-critique.
- **Acceptance:** tests that the skill and the brief name no note (none of "Reasoning
  note", "Decision record" or the six field labels); a launched stand-in worker at `full`
  depth with labelled claims and no note is accepted, and its claims reach `review.json`;
  a note-shaped section in the final message stays out of `review.json` and the reviewer
  prompt; a final message without labelled claims warns; an old state with
  `reasoning_note` loads. Live: one launched Claude Code worker on the Pocket Todo J_API
  brief, in the Docker sandbox, completes without a safeguard refusal. If it is refused,
  stop and report to the owner; do not reword to get past the filter.

## P3-T1c — Grouped hand-off claims reach the reviewer whole

- **Why:** at the P3-G rerun the J_API worker grouped claims the way people write a report:
  a bold heading, nested bullets, then the label alone on its own line. `handoff_claims`
  keeps each line that carries a label, so 5 of its 16 claims, including its Browser
  safety claims, reached the reviewer as a bare `[verified]` (appendix B, finding 67).
  J_UI put each label inside its line, and all its claims arrived whole.
- **Read first:** `builder/providers.py` (`CLAIM_LABEL`, `CLAIMS_LIMIT`, `CLAIM_LENGTH`,
  `note_spans`, `handoff_claims`, `HANDOFF_PROMPT`), `builder/runner.py`
  (where `claims` enters `review.json`, and the no-claims warning),
  `builder/review_gate.py` (`prompt`), `team/skills/critical-thinking/SKILL.md`,
  `tests/test_agent_foundation.py`, `docs/plan/fixtures/pocket-todo/handoffs/` (the two
  real final messages from the rerun), appendix B finding 67 and "Gate P3-G — 2026-11-23
  19:18".
- **Change:**
  1. A claim is the label with the text it labels. A label on a line with other text keeps
     that line, as now. A label alone on its line (only a bullet marker, spaces or
     punctuation around it) labels the list item directly above it, with every line nested
     under that item, joined into one claim.
  2. `claims` never holds a bare label. A label with nothing above it to attach to is left
     out, and the attempt gets a warning that names how many were left out.
  3. The brief's hand-off line (`HANDOFF_PROMPT`) also asks for one claim per bullet with its label on the
     same line. The parser still handles the grouped form, because workers will not always
     follow it.
  4. `CLAIM_LENGTH` and `CLAIMS_LIMIT` still apply, to the joined claim.
- **Do not:** let any line of a note-shaped section reach `claims` (keep the `note_spans`
  exclusion); send unlabelled text that is not part of a labelled group; reject an attempt
  over its claims' form; raise `CLAIM_LENGTH` or `CLAIMS_LIMIT`.
- **Acceptance:** `handoffs/j-api-grouped-claims.md` gives 16 claims, none a bare label,
  and the Browser safety claim includes "return 403"; `handoffs/j-ui-inline-claims.md`
  gives the same 8 claims as before this task; a note-shaped section stays out; a label
  alone at the top of a message is left out with a warning; a launched stand-in worker's
  grouped claims reach `review.json` whole. The live check is the P3-G rerun.

## P3-T5b — Exploratory report survives a bad field; nothing found is lost

- **Why:** at the P3-G rerun the first live exploratory sessions (J_UI, Playwright in the
  Docker sandbox) found real bugs both times, and both reports were rejected: "finding 1
  repro must be non-empty text". The brief asks for `"repro"` as "the numbered steps",
  which reads as a list, while the validator takes only a string. One bad field discarded
  the whole report, and the report and proposed checks lived in a throwaway folder, so no
  finding reached the backlog and J_UI was accepted with two of the bugs QA had found
  (appendix B, finding 68).
- **Read first:** `builder/exploratory.py` (`TASK`, `REQUIRED`, `text`, `validate`,
  `read_report`, `explore`), `builder/decisions.py` (`record_exploratory`,
  `exploratory_waiting`), `builder/runner.py` (`explore_candidate` and its warning),
  `tests/test_exploratory.py`, P3-T5 above, appendix B findings 64 and 68.
- **Change:**
  1. `repro` takes either one string or a list of non-empty strings, the steps in order.
     A list is stored as numbered text. The brief says both forms are accepted.
  2. The session copies `report/` (both report files and `proposed-checks/`) into
     `.builder/attempts/<attempt>/exploratory/<session>/` before it validates anything,
     so a report is never lost.
  3. One bad finding never discards the others. Every valid finding is recorded as now.
     A finding that fails validation is still recorded, with the reason and its raw JSON
     as evidence, and waits for the owner as a blocker does, so QA's finding can't skip
     the owner by being malformed.
  4. A report that can't be read at all (no `exploratory.md`, JSON that does not parse, a
     probe left unaccounted for) still ends the session with a warning, and the warning
     names the folder where the files were kept.
- **Do not:** let a QA finding skip P2-T7's owner rule; add a proposed check without
  `add-check`; let the session change the tested candidate or its digest binding; drop
  the rule that every probe is accounted for.
- **Acceptance:** stand-in tests: `repro` as a list is recorded as numbered text; a report
  with one malformed finding records the valid ones, keeps the malformed one waiting for
  the owner with its reason, and keeps the files; invalid JSON ends the session and keeps
  the files; the existing P3-T5 tests pass. The live check is the P3-G rerun.

## P3-T1d — A labelled line takes the lines nested under it

- **Why:** at the P3-G second rerun (run G3) the J_API worker put the label on a group's
  opening line ("- [verified] Lists:") and the substance in bullets nested under it.
  `labelled_claims` keeps a labelled line that has other text as it is, so 4 of the
  attempt's 11 claims (Lists, the revision guard, Todos, Browser safety) reached the
  reviewer as the heading alone, without the 19 bullets beneath them (appendix B, finding
  70). P3-T1c joined a label written alone below a group; this is the other placement.
  J_UI and J_API's second attempt wrote one claim per line and arrived whole.
- **Read first:** `builder/providers.py` (`labelled_claims`, `group_start`, `bare_label`,
  `indent`, `LIST_ITEM`, `note_spans`, `CLAIM_LENGTH`, `CLAIMS_LIMIT`), `builder/runner.py`
  (`keep_claims` and its warnings), `tests/test_agent_foundation.py` (P3-T1c's tests),
  `docs/plan/fixtures/pocket-todo/handoffs/` (`j-api-heading-claims.md` is run G3's real
  message), P3-T1c above, appendix B finding 70 and "Gate P3-G — 2026-12-02 00:22".
- **Change:**
  1. A labelled line with other text keeps every line that belongs to it, joined into one
     claim: for a list item, the lines nested deeper than it; for a line that is not a list
     item and ends with ":", the list that starts on the next line, with its nested lines.
     The group ends at the first line at the item's depth or shallower (outside that list),
     a heading, a line that carries its own label, or a note-shaped section.
  2. A nested line that carries its own label is its own claim and is not joined into the
     line above it. A label alone on its line is handled as P3-T1c does.
  3. `CLAIM_LENGTH` and `CLAIMS_LIMIT` still apply, to the joined claim.
- **Do not:** let any line of a note-shaped section reach `claims`; send unlabelled text
  that is not nested under a labelled line; change what P3-T1c's fixtures give; reject an
  attempt over its claims' form; raise `CLAIM_LENGTH` or `CLAIMS_LIMIT`.
- **Acceptance:** `handoffs/j-api-heading-claims.md` gives 11 claims; the Lists claim
  includes "Inbox is created on first start", the revision guard claim "A stale `rev` gives
  409", the Todos claim "Ids are not reused" and the Browser safety claim "give 403"; the 3
  `[assumed]` bullets under "Not checked" stay separate claims, no text from "Not checked" or
  "Choices the contract left open" is joined into a `[verified]` claim, and the unlabelled
  "Choices" bullets reach no claim. `handoffs/j-api-grouped-claims.md` still gives 16 claims
  and `handoffs/j-ui-inline-claims.md` the same 8; a labelled line that is not a list item,
  ends in ":" and is followed by an unindented list takes that list; a nested line with its
  own label stays a separate claim; a note-shaped section nested under a labelled line stays
  out; a launched stand-in worker's heading-line claims reach `review.json` whole. The live
  check is the P3-G third rerun.
