# Vesper Relay upgrade plan

This folder is the complete, ordered plan for upgrading Vesper Relay. It is written so
that an AI coding assistant (Claude Code, Codex or any other) can implement it one task at a time,
with no access to the conversations that produced it. Everything needed is in these files.

Drop this folder into the repository as `docs/plan/` and copy `CLAUDE.md` to the
repository root (merge it with an existing `CLAUDE.md` if there is one).

**Owner:** start with [GETTING-STARTED.md](GETTING-STARTED.md). The daily loop is `/clear`,
then `/next-task`.

## Files, in reading order

| File | What it holds | Read when |
| --- | --- | --- |
| `GETTING-STARTED.md` | The owner's guide: setup, `/next-task`, `/phase-gate`, `/plan-sync`, when you're needed | Owner, first |
| `README.md` | How to work through the plan, drift handling, rules, status board | Every session |
| `verify-facts.sh` | Checks the code facts the tasks rely on are still true | Every session |
| `superpowers/` | The same tasks as Superpowers `executing-plans` files, one per phase | When using Superpowers |
| `00-context.md` | What Vesper is, what was learned, every owner decision | Every session |
| `phase-1-reliable-runs.md` | Reviewer bug, any-language gates, toolchains, config, any-AI brain adapters, pluggable sandbox, setup wizard | Phase 1 |
| `phase-2-evidence-and-control.md` | Evidence to reviewers, human-only approvals, plan-limit tracking, plan validation | Phase 2 |
| `phase-3-verifying-agents.md` | Shared agent foundation, knowledge packs, QA and reviewer upgrades | Phase 3 |
| `phase-4-building-agents.md` | Designer (top priority), frontend, backend, planner, tech lead | Phase 4 |
| `phase-5-doors-repair-release.md` | Connector, packaging, automatic repair loop, bench, v1.0 release | Phase 5 |
| `SETUP-draft.md` | Draft user setup guide (Mac first; every door); becomes `docs/SETUP.md` in P5-T6 | Phase 1 setup tasks, P5-T6 |
| `archive/discussion-log.md` | The raw decision log and research notes these files were built from. Historical; the plan files win on any conflict | Rarely |
| `appendix-a-research.md` | Design libraries, hosting limits, Claude plan limits, sources | When a task links to it |
| `appendix-b-test-run-evidence.md` | Findings from the live Pocket Todo run | When a task links to it |
| `appendix-c-future-assistant.md` | The longer-term "personal assistant" direction. Do NOT implement yet | Only for context |
| `fixtures/pocket-todo/` | The real approved plan, gates and wireframes from the test run | Phase 1 acceptance, tests |
| `assets/wireframes/` | The wireframe generator used in the test run | Phase 4 designer tasks |

## How to work through the plan

1. **One task per session.** Pick the first task on the status board that is `todo`
   and whose dependencies are `done` (a `blocked` dependency counts as `done` only where
   `00-context.md` says so: P4-G, for P5-T22a, T22b, T23, T9, T10, T12, T11 and T13 only). If no `todo` task can start
   because the tasks left wait on a gate whose own dependencies are `done`, that gate is next:
   `/phase-gate`. Do not start a second task in the same session.
   Run the drift check below first.
2. **Read before writing.** Read `00-context.md`, the task, and every file the task
   lists under "Read first".
3. **Branch per task.** From an up-to-date `dev` (`git switch dev && git pull`):
   `git switch -c plan/<task-id>-<short-name>`. Set the task to `doing` on the board.
4. **Tests first.** Write the failing test named in "Acceptance", watch it fail,
   then implement. While building, run only the tests for what you change and
   `.venv/bin/ruff check .`; the full checks run once, in step 6.
5. **Stay in scope.** Change only the files the task names, plus tests. If another file
   must change, stop and say why before touching it.
6. **Verify, once, on the final commit.** After the PR is open and the independent
   review's fixes are in (step 8), run `sh scripts/step6.sh` and paste its summary into
   the PR description, plus the output of any extra command in the task's "Acceptance".
   It runs these, the unit tests split into two shards, all at the same time, then
   `ruff` and `verify-facts.sh`:
   ```sh
   .venv/bin/python3 -B -m unittest discover -s tests -v
   .venv/bin/python3 -B examples/replay_repo_fix.py "$(mktemp -d)/repo-pilot"
   .venv/bin/python3 -B examples/replay_stockroom.py "$(mktemp -d)/build-pilot"
   .venv/bin/python3 -B examples/replay_repair.py "$(mktemp -d)/repair-pilot"
   ```
   Any code change after it, even a review fix, means running it again. The checks are the
   same as before; only their order and speed changed (owner, 5 Dec 2026). A task that
   changes a stage also runs that stage's smoke on the same commit, beside step 6 (the
   fourth merge condition, "Each task's own smoke" below).
7. **Update this board.** Set the task to `done` (or `blocked` with a reason) in the
   same PR. Add any new finding to `appendix-b-test-run-evidence.md`.
8. **PR and merge into `dev`.** Open the PR into `dev` once the targeted tests and lint
   pass. CI and the independent review then run at the same time; fix what they find,
   run step 6 on the final commit, add its results to the PR, and merge it yourself only
   as "Branches, PRs and merging" below allows. A code change after the review approved
   (a fix for a failed step 6, say) goes back through the review and step 6.
9. **Stop and ask** when a task is ambiguous, when a decision in `00-context.md` seems
   wrong, or when finishing would need more than the task allows. Never guess on
   security, licensing, or anything the owner decided.

## Branches, PRs and merging

`dev` is the default branch and holds all plan work. `main` changes only at phase gates,
and only the owner merges into it.

- Branch every task from an up-to-date `dev`, and open every PR into `dev`.
- Merge into `dev` yourself only when all four are true:
  1. every step-6 check passes locally;
  2. the PR's CI is green: every check in `gh pr checks <n>` passes. macOS is not a PR
     check, and a PR that changes only ignored paths has no checks, which counts as green
     and is stated in the PR (see "CI and macOS" below);
  3. an independent review passes;
  4. a task that changes a stage (how its brain is launched, its prompt, its gates or what
     it writes) has run that stage's smoke on the final commit, its result pasted in the PR
     ("Each task's own smoke" below). A task that changes no stage says so in the PR.

  Then run `gh pr merge <n> --squash --delete-branch` (`--merge` only for a `/plan-sync`
  PR that merged `main` in; see that skill).
- **Independent review:** launch a fresh-context subagent (not a fork of the working
  session) that reads only the PR diff (`gh pr diff <n>`), the task's section in its phase
  file, and `00-context.md`, and reports blockers with evidence (file, line, and the
  failing input or broken rule). Fix the blockers and re-review, at most 2 rounds. If it
  is still blocked, stop and ask the owner. For a PR with no board task (`/plan-sync`,
  housekeeping), the reviewer gets the written request or the synced commits in place of
  the task section. Reviewer prompt:

  > You are reviewing PR #N in this repository. Read only: `gh pr diff N`, the section
  > `<task id>` in `docs/plan/<phase file>`, and `docs/plan/00-context.md`. Report only
  > blockers: a bug, an unmet "Change" or "Acceptance" item, a "Do not" broken, or an
  > owner decision in `00-context.md` contradicted. For each, give file:line and the
  > evidence (the input that fails, or the rule quoted). End with `VERDICT: APPROVE` if
  > there are none, else `VERDICT: BLOCK`.

  The review passes on `VERDICT: APPROVE`. Record each round's verdict in the PR as a
  comment.
- **CI and macOS** (P4-T10): a PR runs every check on Ubuntu: the unit tests in four
  shards on Python 3.11, 3.12, 3.13 and 3.14, the repo-fix replay, `ruff` lint and the
  stockroom browser check. A second push to a PR cancels the first push's run.
  - **macOS is not a PR check.** The step-6 checks run locally on the owner's Mac, so they
    cover macOS for a PR. `verify (macos-latest)` runs on pushes to `dev` and `main`.
    If it ran there and a test failed, `dev` is red: fix it in a new task branch. If it is
    still queued, or ended `cancelled` or failed with no steps run (no runner; check with
    `gh run view <run> --json jobs`), ignore it.
  - **Ignored paths.** A PR that changes only `START-HERE.md` or the top-level
    `docs/plan/*.md` (the `paths-ignore` list in `.github/workflows/checks.yml`: files no
    test and no runner code reads) gets no checks. That counts as green; say so in the PR.
- Never push to or merge into `main`. At each phase gate, `/phase-gate` opens a
  `dev` → `main` PR with the gate results; only the owner merges it.
- **Each task's own smoke** (P5-T23, owner 13 Dec 2026): a stage smoke (P5-T22) runs one
  stage with a real brain on a frozen fixture in `bench/fixtures/`, in minutes. A task
  that changes a stage runs `vesper smoke STAGE` (one fixture is enough; `--fixture NAME`
  picks it) on the final commit, beside step 6, and pastes its result line and the summary
  of `smoke/<stage>-<time>.json` (pass or fail, reason, calls, turns, wall time, plan
  usage) into the PR. The table says what each stage covers; code several stages share
  (an adapter in `builder/brains/`, the sandbox in `builder/sandbox/`, the worker prompt in
  `builder/providers.py`, the guard in `builder/usage.py`) changes every stage that uses it.
  A later code change means running the smoke again, as with step 6.

  | Stage | A change here changes the stage | Fixtures |
  | --- | --- | --- |
  | `design-round` | `builder/design.py` (`draft_design`), `validate_design` in `builder/team.py`, the designer's role, skills and knowledge | both |
  | `qa-draft` | `builder/qa.py` (`draft_checks`, `prove`), QA's role, skills and knowledge | `crumb-and-co` |
  | `critique` | `builder/planning.py` (`review_plan` and its critique prompt), the reviewer's role, skills and knowledge | `pocket-todo` |
  | `worker-components`, `worker-frontend`, `worker-backend` | a worker attempt in `builder/runner.py` (`run`, `verify`, gates), `builder/worker_dependencies.py`, `builder/dependencies.py`, `builder/handoff_mcp.py`, the frontend's or backend's role, skills and knowledge | `crumb-and-co` (components, frontend), `pocket-todo` (backend) |
  | `review` | `builder/review_gate.py`, `review_candidate` in `builder/runner.py`, the reviewer's role, skills and knowledge | `pocket-todo` |
  | `explore` | `builder/exploratory.py`, `builder/worker_dependencies.py` (`prepare`), QA's role and skills | `crumb-and-co` |
  | `export-ci` | `export` in `builder/runner.py`, `builder/ci.py` (no brain) | `crumb-and-co` |
  | `planner` (from P5-T13) | the planning loop P5-T13 builds | P5-T13's |

  Model and readings: a smoke runs on the brains the owner's config maps (Sonnet 5.5 for
  routine runs); `critique` judges quality, so it runs on the top model (`--brain` naming
  an Opus brain; 00-context, "Models while developing"). It takes the plan readings at its
  start and end: answer them with fresh `/usage` figures and stay idle in between. A smoke
  tests Vesper, not the fixture's plan: a blocker the critique raises on the clean plan is
  reported, not failed, and a fixture's plan is never fixed through review loops. A smoke
  that fails because of the task's change is a bug the task fixes before it merges; one
  that fails for a reason an open finding in appendix B already records is named in the PR
  with that finding, and does not hold the merge. A smoke never approves, decides or
  accepts a risk, and never runs in CI.

## What a phase gate runs

Owner, 13 Dec 2026 (P5-T23): a phase gate tests what its phase changed, cheaply; the full
multi-app run belongs to the release bench (P5-T4, P5-T6). From P5-G on, every phase gate
runs these three parts, in this order:

1. **(a) The stage smokes** of every stage the phase's tasks changed, each on its frozen
   fixtures in `bench/fixtures/` (`vesper smoke STAGE --fixture NAME`, the model and
   readings as in "Each task's own smoke" above). Each smoke's pass or fail is a measured
   result.
2. **(b) One end-to-end run** of the smallest brief that exercises the phase's flow, from
   the brief to the exported result, with marked plan readings around it.
3. **(c) The owner's judgements** (picks, ratings, approvals), which may use the stage
   smokes' outputs, such as the directions a design-round smoke drew.

A phase file's "Phase gate (Pn-G)" paragraph names its stages, its brief and its
judgements under these rules; `/phase-gate` reads this section and that paragraph and runs
(a), (b) and (c) in order. P1-G to P4-G are done, or (P4-G) re-run as written, and keep
their own criteria.

## When the code has changed

This plan was written against commit `9d3b223` (2026-11-09) and updated for `b7da4d1`
(2026-11-17); `verify-facts.sh` checks against `b7da4d1`. The code may change before or
between tasks: a small fix by hand, an earlier task, or a merged repair. Tasks describe
**intent first** ("Why"), then specifics, so small changes don't break them. Handle drift
this way:

1. **Every session, before starting a task:** run `sh docs/plan/verify-facts.sh` and
   `git log --oneline b7da4d1..HEAD -- <files in the task's "Read first">`.
2. **DRIFT on a task already `done`** is expected: that task changed the code on purpose.
3. **The code moved, but the intent still applies** (a function renamed, a value already
   configurable, a file split): adapt the task to the current code, and update the task
   text and `verify-facts.sh` in the same PR so the plan stays true.
4. **Someone already did part of the task:** do only the missing part; mark what was
   already done in the PR description.
5. **The change conflicts with a decision in `00-context.md`** (for example, it removes a
   safety check or hard-wires one AI vendor): stop and ask the owner. Never silently
   follow either the plan or the code.
6. **A manual change outside the plan:** add a line to `appendix-b-test-run-evidence.md`
   section 3 or a new task on the board, so the plan keeps matching reality. For several
   such commits, run `/plan-sync`.

**Last plan sync:** `b7da4d1` (2026-11-17). Always a commit on `dev`. `/plan-sync` analyses
what landed on `dev` after it (first-parent), plus `main` commits `dev` lacks, skipping
merges of PRs whose head branch starts with `plan/` (the plan's own work). It sets this
line to the `dev` tip it analysed.

## Using Superpowers

The repo already uses the Superpowers `executing-plans` workflow (`docs/superpowers/plans/`).
`superpowers/` holds one Superpowers-format plan per phase, mirroring the status board with
checkbox steps. P0-T1 copies them to `docs/superpowers/plans/`. With Superpowers, run
"Use superpowers:executing-plans on docs/superpowers/plans/2026-11-17-vesper-upgrade-phase-1.md"
and it will still do one task at a time. The phase files in `docs/plan/` stay the spec, and
this status board stays the task-level source of truth: update both in the same PR.
Without Superpowers, follow "How to work through the plan" above; the result is the same.

## Non-negotiable rules

- The runner (`vesper.py`, `build_local.py`, `builder/`) stays **Python 3.11+ standard
  library only**. Projects Vesper *builds* may use Go, Node, React and so on; Vesper
  itself does not import third-party packages.
- Never push to or merge into `main`; merge into `dev` only as "Branches, PRs and
  merging" allows.
- Never weaken an existing safety property: plan digests, scope checks, read-only
  review copies, the Git bridge preserving unrelated edits, independent review.
- Keep `AGENTS.md` rules: worker code stays separate from accepted snapshots,
  learning and gate files; no broadened permissions; no auto-applied self-edits.
- Every new behaviour gets a test in `tests/`. Every new CLI command gets a line in
  `docs/USAGE.md`.
- Use only MIT or similarly permissive material from outside sources, with attribution
  in the file that uses it. Check `appendix-a-research.md` for known licences.

## Status board

Status values: `todo`, `doing`, `done`, `blocked (reason)`.
Size: S fits easily in one Claude Pro session, M fills one, L may need two (split if so).

| ID | Task | Depends on | Size | Status |
| --- | --- | --- | --- | --- |
| P0-T1 | Add plan folder and CLAUDE.md, confirm baseline is green | none | S | done |
| P1-T1 | Robust reviewer report decoding | P0-T1 | S | done |
| P1-T2 | Structured reviewer output (schema flags) | P1-T1 | S | done |
| P1-T3 | Configurable gate and reviewer limits | P0-T1 | S | done |
| P1-T4 | Gate environment pass-through | P0-T1 | S | done |
| P1-T5 | Command gates (any language) | P1-T3 | M | done |
| P1-T6 | Toolchain support: setup step and ignored build dirs | P1-T5 | L | done |
| P1-T7 | Config files: personal + project, `config show` | P0-T1 | M | done |
| P1-T8 | Brain adapter interface: Claude Code, Codex, Gemini CLI | P1-T2, P1-T7 | L | done |
| P1-T9 | Pluggable sandbox: Docker and Podman backends, selftest | P1-T5, P1-T8 | L | done |
| P1-T10 | Worker tool layer (shell only inside the sandbox) | P1-T9 | M | done |
| P1-T11 | `vesper setup` wizard and `vesper doctor` | P1-T9 | M | done |
| P1-G | Phase 1 gate: Pocket Todo unattended in the sandbox with one AI | P1-T1..T11 | M | done |
| P2-T1 | Gate logs, scripts and artifacts in the review copy | P1-G | S | done |
| P2-T2 | Human-only approvals and a plain-language approval sheet, in every door | P1-G | L | done |
| P2-T3 | Usage ledger and plan-limit estimates | P1-G | M | done |
| P2-T4 | Limit-aware scheduling (pause and resume) | P2-T3 | M | done |
| P2-T5 | Required plan sections by depth (extend `planning.json`) | P1-G | M | done |
| P2-T6 | Additive checks after approval | P1-G, P2-T2 | M | done |
| P2-T7 | Advisory backlog and decision gate (advisories and blockers) | P1-G, P2-T2 | L | done |
| P2-T8 | Review the code a change touches (P2-G finding 53) | P2-T7 | M | done |
| P2-T9 | Estimates you can check: marked readings and `usage check` (P2-G finding 54) | P2-T3 | M | done |
| P2-T10 | Codex reports its token counts (P2-G finding 57) | P2-T9 | S | done |
| P2-G | Phase 2 gate (rerun the two failed criteria; the 20 Nov run's other five stand) | P2-T1..T10 | S | done |
| P3-T1 | Shared agent foundation (reasoning note, claim labels, self-critique) | P2-G | M | done |
| P3-T2 | Knowledge pack structure and `vesper kb` search | P2-G | M | done |
| P3-T3 | QA owns checks; prove-it-fails self-test | P3-T1 | L | done |
| P3-T4 | Reviewer: evidence-backed, multi-lens, calibration | P3-T1 | L | done |
| P3-T3b | Fold P2-G's accepted findings into the Pocket Todo gates | P3-T3, P3-T4 | L | done |
| P3-T5 | Exploratory QA session | P3-T3, P1-T10 | M | done |
| P3-T1b | Worker hand-off without a reasoning note (P3-G finding 65) | P3-T1 | S | done |
| P3-T1c | Grouped hand-off claims reach the reviewer whole (P3-G finding 67) | P3-T1b | S | done |
| P3-T5b | Exploratory report survives a bad field; nothing found is lost (P3-G finding 68) | P3-T5 | S | done |
| P3-T1d | A labelled line takes the lines nested under it (P3-G finding 70) | P3-T1c | S | done |
| P3-G | Phase 3 gate (rerun criterion 3's claims part after P3-T1d; the 23 Nov 11:17 run's first two criteria and G3's exploratory part stand) | P3-T1..T5, P3-T3b, P3-T1b, P3-T1c, P3-T5b, P3-T1d | S | done |
| P4-T10 | Vesper's own CI: one run per commit, shards, macOS on push, pinned actions, ruff | P3-G | S | done |
| P4-T0 | Estimates the reserve guard can trust (P3-G finding 74) | P3-G | M | done |
| P4-T12 | Top model by default (adapter `top_model`, recorded and projected per model) | P4-T0 | M | done |
| P4-T1 | Designer knowledge pack (content) | P3-T2 | L | done |
| P4-T2 | Designer tools and design artifacts | P4-T1 | M | done |
| P4-T3 | Design gates (tokens, anti-patterns, accessibility, fidelity) | P4-T2 | L | done |
| P4-T4 | Frontend role, skills and designer contract | P4-T2 | M | done |
| P4-T5 | Backend (Go) role and skills | P3-G | M | done |
| P4-T7 | Tech lead role, templates and hosting pack | P3-G | M | done |
| P4-T6 | Planner role, templates and estimates | P2-T3, P3-G, P4-T7 | M | done |
| P4-T8 | Starter seeds: Vite app, Astro site, Go API | P1-T6 | M | done |
| P4-T9 | Typed worker hand-off over MCP (`submit_handoff`) | P3-G | M | done |
| P4-T11 | CI runs the gates, not a second list (generated projects; `actionlint`) | P4-T7, P4-T8 | M | done |
| P4-T13 | Runs survive a sleeping Mac; a timed-out review is retried (finding 71) | P3-G | S | done |
| P4-T14 | Every framework and library choice put to the owner (a recommended set; owner, 6 Dec 2026) | P4-T6, P4-T7, P4-T8 | L | done |
| P4-G | Phase 4 gate (re-run after P5-T13; `00-context.md`, "Phase 5 starts with P4-G blocked") | P4-T0..T14, P5-T13 | M | blocked (criterion 1 partial: bakery flow unfinished, Pocket Todo not measured; criteria 3 and 4 not measured: no Pocket Todo pages, no rating, no export; re-run both briefs after P5-T13, owner 15 Dec 2026) |
| P5-T22a | Stage smokes, part 1: `vesper smoke`, budgets, calibration; design-round, qa-draft, critique (owner, 13 and 16 Dec 2026) | P4-G | L | done |
| P5-T24 | The regression gate in shards: the repair replay's `VESPER_REGRESSION` reached 1800 s (finding 112; added 20 Dec 2026) | P5-T22a | M | done |
| P5-T22b | Stage smokes, part 2: the three worker stages, review, explore, export-ci (owner, 16 Dec 2026) | P5-T22a, P5-T24 | L | done |
| P5-T23 | Lighter gates and each task's own smoke (owner, 13 Dec 2026) | P5-T22b | M | done |
| P5-T9 | A limit is a pause: keep the work, resume, wait (owner, 11 Dec 2026) | P4-G, P5-T23 | L | done |
| P5-T10 | Planning-stage writers: guarded, told their shapes, scoped safely (findings 84-88) | P5-T9 | M | done |
| P5-T12 | Product manager: role, knowledge pack and skills (owner, 12 Dec 2026) | P4-G | L | done |
| P5-T11 | `vesper continue` and automatic usage readings | P5-T9 | M | done |
| P5-T27 | QA can build and open the page in an exploratory session (finding 114; owner, 24 Dec 2026) | P5-T22b | S | done |
| P5-T28 | The code review accounts for every changed source file (findings 117 and 121; owner, 24 Dec 2026) | P5-T22b | S | doing |
| P5-T25 | The critique traces each promise to the gate that checks it (finding 111; owner, 21 Dec 2026) | P5-T22a | M | todo |
| P5-T26 | A review that returns no usable report is launched once more (finding 118; owner, 22 Dec 2026) | P5-T9 | S | todo |
| P5-T13 | The planning loop: Vesper plans, asks and stops before implementation | P5-T10, P5-T11, P5-T12, P5-T22b, P5-T25, P5-T26, P5-T27, P5-T28 | L | todo |
| P5-T1 | Local connector (MCP server) | P2-T2, P4-G, P5-T11, P5-T13 | M | todo |
| P5-T14 | The owner's page: plan, questions, risks and progress in one browser page | P5-T2, P5-T13, P5-T16 | M | todo |
| P5-T15 | Tell the owner when Vesper waits (Mac and phone notifications) | P4-G, P5-T13 | S | todo |
| P5-T16 | Ceremony levels: the care a project gets is the owner's choice | P4-G, P5-T13 | M | todo |
| P5-T17 | Slices: a walking skeleton first, then plan the next slice with evidence | P5-T16 | L | todo |
| P5-T18 | Controlled change: amendments, diff-only critiques and incremental proofs | P4-G, P5-T13 | L | todo |
| P5-T19 | The delivery manager: budgets, triage, colleagues' questions, fewest sittings for the owner | P5-T11, P5-T13, P5-T16 | L | todo |
| P5-T20 | Retrospectives: the company learns from each run | P5-T3, P5-T12 | M | todo |
| P5-T21 | Facilities checks: the office is ready before long work | P5-T9, P5-T15 | S | todo |
| P5-T2 | Packaging: Claude Code plugin, uv/pipx, sandbox image, `vesper open` | P4-G | M | todo |
| P5-T3 | Automatic repair loop up to a pull request | P2-T2, P4-G | L | todo |
| P5-T4 | Evaluation bench and scorecard (with model clearance) | P5-T1, P5-T2, P5-T9, P5-T10, P5-T22b | L | todo |
| P5-T5 | Design bench with blind owner rating | P5-T4 | M | todo |
| P5-T7 | Each brain's model chosen explicitly for a real project | P4-G, P4-T12 | M | todo |
| P5-T8 | Deploy and wire the hosted app (facilitated, human-confirmed) | P2-T2, P4-G, P4-T6, P4-T7, P4-T8, P4-T11 | L | todo |
| P5-G | Phase 5 gate (the lighter rules of P5-T23) | P4-G, P5-T1..T5, P5-T7..T28 | M | todo |
| P5-T6 | Release candidates, permission ladder, SETUP.md, v1.0 | P5-T3, P5-T5, P5-T7, P5-T8, P5-T14, P5-T15, P5-T16, P5-T17, P5-T18, P5-T19, P5-T20, P5-T21, P5-G | M | todo |
