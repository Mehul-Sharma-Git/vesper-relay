# Phase 5 — Doors, self-repair, measurement and the v1.0 release

**Goal:** Vesper is usable from any AI app that supports connectors, installs in one step,
helps its user deploy what it builds to their chosen free hosts, repairs itself up to a pull
request, is measured on a fixed bench, and reaches v1.0 when the owner promotes a release
candidate.

**One engine, many doors.** All doors share the same engine and run data, so a run started
in one door can be followed in another.

| Door | v1.0 | Later |
| --- | --- | --- |
| Command line (`vesper …`) | Yes | |
| Skill (`/vesper-relay`) in AI coding assistants | Yes | |
| Claude Code plugin / marketplace | Yes (P5-T2) | |
| Local connector (MCP, stdio) | Yes (P5-T1) | |
| Python tool install (uv / pipx) | Yes (P5-T2) | |
| Sandbox image on GitHub's container registry | Yes (P5-T2) | |
| `vesper open` (plans and wireframes in the browser) | Yes (P5-T2) | |
| Full local dashboard | | After v1.0 |
| Remote connector + service mode (`vesper serve`) | | After v1.0 (needs a server that can run containers; free PaaS tiers can't) |
| GitHub integration (issue label → plan → PR) | | After v1.0 |
| Homebrew | | After v1.0 |
| Raw-API and local-model brains (kind 3) | | After v1.0 |

**v1.0 definition:** the first release candidate the owner promotes after P5-T5, against
criteria agreed before it runs.

**Phase gate (P5-G), before the release (owner, 13 Dec 2026; the rules in README "What a phase gate
runs", P5-T23):** (a) **stages:** the stage smokes for every stage phase 5 changed, each on its frozen
fixtures in `bench/fixtures/`: `planner`, `design-round`, `qa-draft`, `critique` (on the top model),
the three worker stages (`worker-components`, `worker-frontend`, `worker-backend`), `review`,
`explore` and `export-ci`; (b) **brief:** one end-to-end run of a one-screen brief (Pocket Todo's:
one owner, one screen with a list) through `vesper continue`, from the brief to the export, with the
planning loop asking the owner, a limit pause and resume, the owner's page and a notification;
(c) **judgements:** the owner picks among the design round's directions and judges the end-to-end
result. The full multi-app run is the release bench's (P5-T4, P5-T6).

---

## P5-T22 — Stage smoke tests on frozen fixtures (first in phase 5)

- **Owner, 13 Dec 2026 (during P4-G):** Vesper's parts should be tested on their own, like the parts
  of a product: design, frontend build, backend build, checks, review. P4-G ran the whole flow, idea
  to export, for two apps with real brains on the top model, and spent days and several plan windows
  before a single page was built. Its twelve findings (appendix B, 83 to 94) all came from real brains
  and real tools meeting the runner, which the stand-in unit tests cannot show, but each would have
  shown in a few minutes in a small test of that one stage: a writer capped at 20 turns (83), a
  planning round discarded (84, 85), shapes and depth not given (86, 87), a design gate passing on a
  missing story (89), a critique that fails silently or never ends (91, 92), the guard's deadlock (93),
  a worker with no packages (94).
- **Why:** three levels of testing are needed and only two exist. The runner's logic has unit tests
  and replays with stand-in brains (free, minutes). The whole flow has the phase gate (days). Each
  stage with a real brain, on a fixed input, has nothing: that is where the expensive surprises are,
  and it is the cheap place to find them. P5-T4's bench measures quality over whole projects; this
  task tests that each stage works, quickly and with a pass or fail.
- **Split and inputs (owner, 16 Dec 2026):** two board tasks. **P5-T22a** builds `vesper smoke`, the
  manifests, budgets, the guard check, readings and calibration (Change 2 to 6), with the fixtures and
  live smokes of `design-round`, `qa-draft` and `critique`. **P5-T22b** adds the three worker stages,
  `review`, `explore` and `export-ci`. The inputs P4-G never finished come from what it left, labelled
  "from partial P4-G output" and refreshed after the P4-G re-run: `export-ci` exports the bakery's
  accepted J_COMPONENTS snapshot; `explore`'s reference app is the bakery's J_PAGE candidate (all 15
  gates passed, one design-review blocker); the same candidate is `qa-draft`'s known-good tree, so
  `qa-draft` has the bakery's fixture only until Pocket Todo has a finished build. The fixtures are
  committed as they are, renders included (about 30 to 40 MB).
- **Approved runs and the frontend input (owner, 20 Dec 2026, asked during P5-T22b):** the stages after
  approval start from a copy of the owner's own P4-G approval of the fixture's run (its digest, the
  macOS-dialog confirmation, the risks accepted with it, the plan critique it covers, and the jobs
  accepted after it), and only while the copy gives exactly that digest; otherwise the smoke refuses and
  the fixture needs a fresh owner approval. A smoke never creates an approval. `worker-frontend` runs the
  bakery's J_PAGE on its accepted J_COMPONENTS (page gates, no API); Pocket Todo's J_UI with its API
  gets a fixture once the P4-G re-run accepts a J_API, since P4-G never did and G_BROWSER runs the
  candidate's own Go server.
- **Read first:** `examples/replay_*.py` and `examples/specialist_evals/` (fixed inputs with stand-in
  and real brains), `builder/design.py` (`draft_design`), `builder/qa.py` (`draft_checks`,
  `prove_tree`), `builder/planning.py` (`review_plan`), `builder/runner.py` (`run`, `review_candidate`,
  `export`), `builder/exploratory.py`, `builder/usage.py` (`record_call`, the guard),
  `docs/plan/fixtures/pocket-todo/`, the P4-G section and findings 83 to 94 of appendix B, P5-T4,
  `.claude/skills/phase-gate/SKILL.md`.
- **Change:**
  1. **Stage fixtures, frozen from P4-G.** `bench/fixtures/<project>/<stage>/` for Pocket Todo and
     Crumb & Co.: the input a stage gets and what a good result looks like, taken from P4-G's approved
     artifacts. A `manifest.json` per fixture names the stage, its inputs, the expected outcome and
     the budget. The stages and their fixtures:

     | Stage | Input (frozen) | Passes when (checked by the program) |
     | --- | --- | --- |
     | `design-round` | the product brief, the owner's brief answers and a picked direction | the round's files pass `validate_design` and the artifact checks |
     | `qa-draft` | the approved plan and locked design | the contract validates and every new check is proven against the fixture's known-good tree |
     | `critique` | a full plan packet with known gaps (from P4-G's blocked critiques), and the clean plan | every known gap is raised; the critique ends with a verdict; blockers on the clean plan are reported, not failed (owner, 19 Dec 2026) |
     | `worker-components` | the approved plan and the seed, with an approved package to add | the candidate passes the job's gates and review, and the package arrived through Vesper (finding 94) |
     | `worker-frontend` | the approved plan, the accepted components and a stand-in API from `api-contract.md` | the candidate passes the page gates and review |
     | `worker-backend` | the approved plan and `api-contract.md` | the candidate passes G_API, the Go gates and review |
     | `review` | a candidate with seeded defects, and its clean twin | every seeded defect is found; no blocker on the twin |
     | `explore` | the reference app with a broken variant applied | the variant's bug is reported with its repro |
     | `export-ci` | an accepted run's snapshot | `export` succeeds, and `vesper.ci` and `vesper.actionlint` pass on the exported CI file |

     "Crumb & Co." is P4-G's bakery landing page (P5-T4's `landing-bakery`). Fixtures hold no
     `node_modules` or secrets; the owner's answers for these test projects (brief answers, picks,
     the recommended set) are part of them. Inputs that come from P4-G's builds (accepted
     candidates, snapshots) are taken once those builds finish. P4-G closed FAILED before they did
     (appendix B, findings 106 and 107): it left both apps' accepted J_COMPONENTS and the bakery's
     unaccepted J_PAGE candidate, and no export. A stage whose input P4-G never produced (such as
     `export-ci`) is a question for the owner before its fixture is built. P5-T13 adds the `planner` stage.
     Known defects use one format, `defects.json` in the stage's fixture (an id, where it is, and
     what a finding must say to count), which P5-T4 reuses.
  2. **`vesper smoke STAGE [--fixture NAME]`** runs one stage with the configured brain in the
     sandbox on a throwaway copy of its fixture and reports pass or fail with the reason, the attempts,
     turns, wall time, weighted tokens and plan usage, written to `smoke/<stage>-<time>.json`.
     `vesper smoke --all` runs every stage once and prints the estimate first.
     A smoke takes plan readings around itself: once P5-T11's automatic readings exist it records a
     marked pair (`--before` and `--after` its run folder); before then it asks the owner for the two
     readings at its start and end, with the host assistant idle in between, as P4-G did.
  3. **Budgets.** Each fixture sets a budget (turns, wall time, weighted tokens); going over fails the
     smoke with the numbers, so a stage that suddenly costs more is caught. The reserve guard checks
     before each smoke.
  4. **Calibration from cheap runs.** A smoke's calls go to the usage ledger with their model, and its
     marked pair of readings makes one calibration sample (`usage.calibrate`), so a model gets
     calibrated runs from cheap smokes instead of from a whole build (finding 93's cause: Opus had none).
  5. **The same fixtures without AI.** Each stage fixture also runs through the runner with stand-in
     brains and stand-in gates (no pnpm, Go or browser) in the unit suite, so the runner around every
     stage is regression-tested in step 6 without nearing the regression gate's time limit (finding 82).
  6. **Fixtures stay true.** A change to a stage's contract (shapes, gates, prompts) updates its
     fixture in the same PR; `verify-facts.sh` checks that every fixture manifest is valid.
- **Do not:** run smokes in CI (no credentials there); let a smoke approve, decide or accept a risk;
  weaken a gate, check, review or the dependency check to make a smoke pass; put secrets or owner data
  in a fixture.
- **Acceptance:** tests with stand-in brains: each stage's smoke passes with a good stand-in and fails
  with a bad one (a designer writing the wrong shapes, a QA check that passes its broken variant, a
  critique that misses a known gap or never gives a verdict (a blocker on the clean plan is reported, not failed), a worker over its budget, a worker whose
  package never arrives, a reviewer that misses a seeded defect, an export whose CI drops a gate);
  a budget overrun fails with the numbers; smoke calls land in the ledger with their model, and a smoke
  bracketed by a marked pair of readings gives a calibration sample for its model; each fixture's
  stand-in run is in the unit suite, with stand-in gates. Live, on the owner's brains: one smoke per
  stage, the results in the PR.

## P5-T24 — The regression gate in shards

- **Why (findings 40, 82, 112):** a maintenance or repair attempt's `VESPER_REGRESSION` gate
  (`MAINTENANCE_GATE` in `builder/maintenance.py`) copies the candidate and runs Vesper's whole
  baseline suite in one process. On the owner's Mac the suite now takes about 1775 s in all (P5-T22a's
  step 6: 527 + 1247 s in two shards) against the 1800 s a check may set at most, and the repair
  replay timed out twice on one of P5-T22a's last commits (14c260d), once with the machine idle. The owner's rule
  (7 Dec 2026, finding 82): when the suite nears the limit, the gate needs a different shape, not a
  higher number. Every later task adds tests, so this comes before P5-T22b.
- **Read first:** `builder/maintenance.py` (the gate script), `builder/repair.py` (the repair plan's
  checks), `builder/contracts.py` (a maintenance contract must have `VESPER_REGRESSION` with the
  reviewed gate text), `builder/qa.py` (`check_timeout`), `builder/runner.py` (`REGRESSION_TIMEOUT`),
  `scripts/step6.sh` and `scripts/ci_shard.py` (the split step 6 and CI use, which checks that every
  test file is in exactly one shard), `examples/replay_repair.py`, findings 40, 82 and 112.
- **Change:**
  1. The gate runs the baseline suite in shards at once, each in its own process on its own copy, and
     passes only when every shard passes and the shards together ran every test the suite has
     (none dropped, none run twice), as step 6 checks. Standard library only.
  2. The reviewed gate text and the check that pins it change with the shape; a maintenance contract
     still requires `VESPER_REGRESSION`.
- **Do not:** raise `REGRESSION_TIMEOUT` or the 1800 s most a check may set; drop, skip or sample
  tests in the gate; weaken the reviewed-gate-text check; add a third-party import.
- **Acceptance:** tests with a stand-in suite: the gate fails when one test in any shard fails, fails
  when the shards ran fewer tests than the suite has, and passes when all pass. Live:
  `examples/replay_repair.py` passes on the owner's Mac with the full suite, its gate's wall time in
  the PR, with room to spare under 1800 s.

## P5-T23 — Lighter gates and each task's own smoke

- **Owner, 13 Dec 2026:** a phase gate tests what the phase changed, cheaply, and the full multi-app run
  belongs to the release bench; a new P5-G gate before the release follows these rules, as does every
  later phase's gate. A task that changes a stage runs that stage's smoke before it merges.
- **Why:** P4-G's criteria ran two whole apps through every stage; the stage smokes (P5-T22) test each
  stage on frozen inputs in minutes, so a gate needs only those, one small end-to-end run to prove the
  stages fit, and the owner's judgements.
- **Read first:** `.claude/skills/phase-gate/SKILL.md`, `.claude/skills/next-task/SKILL.md`,
  `docs/plan/README.md` ("How to work through the plan", "Branches, PRs and merging"), `CLAUDE.md`
  ("Branches, PRs and merging"), each phase
  file's "Phase gate (Pn-G)" paragraph, 00-context.md ("Step 6 once per task"), P5-T22.
- **Change:**
  1. **The gate rules.** README gets a section "What a phase gate runs": (a) the smoke of every stage
     the phase's tasks changed, on the frozen fixtures; (b) one end-to-end run of the smallest brief
     that exercises the phase's flow; (c) the owner's judgements (picks, ratings), which may use stage
     outputs. From P5-G on, a phase file's "Phase gate (Pn-G)" paragraph names its stages, its brief and
     its judgements under those rules (P1-G to P4-G are done and stay as written). `/phase-gate` reads both and runs them in that order.
  2. **P5-G** (the gate paragraph at the top of this file) follows them.
  3. **Each task's own smoke.** README's merge rule, and its copies in `CLAUDE.md` and `docs/plan/CLAUDE.md`, gain a fourth
     condition: a task that changes a stage (how its brain is launched, its prompt, its gates or what it
     writes) has run that stage's smoke on the final commit, its result pasted in the PR. `/next-task`
     runs it beside step 6; 00-context's "Step 6 once per task" row says so.
- **Do not:** drop a check, a review or step 6; run a smoke in CI; merge a task that changes a stage without its smoke.
- **Acceptance:** README and both CLAUDE.md copies hold the fourth merge condition, README the gate section; `/phase-gate` and
  `/next-task` follow them; P5-G names its stages, brief and judgements; 00-context's rows agree;
  `verify-facts.sh` checks that the gate section and the P5-G paragraph exist.

## Runs across plan limits (P5-T9, P5-T10, P5-T11; early in phase 5)

**Owner, 11 Dec 2026 (during P4-G):** a real project, planning to production, crosses the plan's
5-hour and weekly limits many times. Vesper must carry it across them: a limit is a pause, work
done before it is kept, and the run continues from where it stopped, with the owner needed only
for the owner's own steps. P4-G lost five planning rounds to limits and timeouts (appendix B,
findings 84 to 88). These three tasks come early in phase 5, right after P5-T22 and P5-T23: P5-T1's connector calls `vesper
continue` (P5-T11) instead of re-implementing resumption, and P5-T4's bench, the heaviest user of
the plan, runs on P5-T9 and measures the planning flow P5-T10 fixes.

What the agent CLIs offer (official docs, read 11 Dec 2026): a limit hit is reported as text only
("You've hit your session limit · resets 3:45pm"; seen in P4-G as "You've hit your 5-hour limit ·
resets 6:10pm (UTC)"), with no documented JSON code or timestamp; a headless session resumes with
its whole conversation (`claude -p --resume <session_id>`, the id in `--output-format json`; the
tool flags passed again; transcripts in the CLI's config folder for 30 days; Codex: `codex exec
resume <id>`, never with `--ephemeral`); neither `claude -p` nor `codex exec` waits out a limit (only
interactive Claude Code does), so Vesper owns the wait; the only documented machine-readable plan
usage is Claude Code's status line input `rate_limits.five_hour` and `seven_day`
(`used_percentage`, `resets_at`) for Pro and Max, not documented for `-p` runs.

## P5-T9 — A limit is a pause: keep the work, resume, wait

- **Why:** today a worker that hits the limit inside an attempt fails it ("the worker failed",
  kind `provider`), using one of the job's attempts and losing its edits; the planning-stage writers
  (`draft-design`, `draft-checks`, `review-plan`, `explore`, `spike`) lose the whole round; and
  nobody resumes until the owner reruns by hand.
- **Read first:** `builder/brains/__init__.py` (`launch`, `run_brain`, `note_call`), each adapter in
  `builder/brains/` (`summary`, the worker command), `builder/runner.py` (`run_jobs`, `finish`,
  `FAILURE_LABELS`, the `paused_for_limits` status), `builder/usage.py` (the reserve guard,
  `next_reset`, `record_reading`), `builder/sandbox/__init__.py` (`HOME` is a tmpfs: the CLI's
  session transcript is gone with the container), `builder/design.py` (`draft_design`),
  `builder/qa.py` (`draft_checks`), `builder/planning.py` (the critique), `builder/exploratory.py`,
  `builder/spike.py`, `builder/process.py` (`kept_awake`), `builder/doctor.py` (each brain's checks),
  P4-T0 and P4-T13 in the phase 4 file.
- **Change:**
  1. **Detect.** Each adapter declares how its CLI reports a plan limit (its `limit_hit(text)`
     returns the limit, session or weekly, and the reset time when the text gives one, else None).
     Claude Code: the "You've hit your … limit · resets …" result text, with or without a time
     zone (none means local time). Codex and Gemini CLI: their observed texts, from a recorded
     sample each; an adapter with none declares `limit_hit = None` and keeps today's behaviour,
     and `vesper doctor` says so for each configured brain on it (Codex is the owner's intended
     reviewer, 00-context: record its sample the first time it is seen).
  2. **A limit is a pause, never a failure.** A call that stopped on a limit gets outcome `limit`:
     in `run` the attempt is not counted, not failed and not reviewed; the run is
     `paused_for_limits` with `resets_at` (the parsed time, else the guard's `next_reset`, else
     unknown) and `resume`, as the guard's pause is. The hit is recorded in the usage ledger as a
     reading of 100 % for that limit at that time (it calibrates the guard).
  3. **Keep the work.** The stopped call's workspace is kept under the run's control folder with
     its log and, for an adapter that can resume, its session: Claude Code runs with a per-call
     session folder mounted into the sandbox (`CLAUDE_CONFIG_DIR` or the transcripts folder) and
     its `session_id` is read from the JSON reply; Codex keeps its rollout files the same way once its
     limit sample is recorded (step 1): the owner deferred Codex's session resume to then (21 Dec 2026,
     during P5-T9), since the Codex CLI was not installed to check `codex exec resume` and its login
     would sit in the kept folder. Until then Codex and Gemini CLI declare no session support, so a kept
     planning round on them continues as a fresh session given the kept work (step 4).
  4. **Resume where it stopped.** The next `run` (or the same planning command run again) resumes
     the kept call: the same session (`--resume <id>`, the same tool flags, a short "the limit has
     reset; continue the task" prompt) when the transcript is small enough to be cheaper than a fresh
     start, else a fresh session given the kept workspace, its diff against the attempt's start and
     the last summary. A resumed call is still a call of the same attempt or round: the gates, scope
     checks, dependency check and independent review run on what it finally hands off, as before.
  5. **Wait.** `run --wait` (and the planning commands' `--wait`) sleep until `resets_at` plus two
     minutes, keeping the Mac awake (`kept_awake`), then continue; with no reset time they wait for
     a fresh reading (`vesper usage record`). They stop for every owner step (an approval, a
     decision, a design pick) and say what it is; on macOS they post a notification.
  6. **Planning-stage writers keep what they wrote.** A `draft-design` or `draft-checks` round that
     stops on a limit or its time limit keeps its workspace for the next round to resume (step 4)
     instead of discarding it (findings 84 and 87's timeout).
  7. `docs/USAGE.md` explains pausing, `--wait` and resuming.
- **Do not:** stop an attempt that is running (the guard acts only between attempts, owner 4 Dec
  2026); count a limit as an attempt or as a reviewer's verdict; skip any gate, scope check,
  dependency check or review for resumed work; resume a session across a changed plan digest;
  retry in a loop with no reset time; read or copy the user's own interactive session files.
- **Acceptance:** tests with a stand-in CLI that prints each adapter's limit text and exits 1:
  the attempt is not counted and the run is `paused_for_limits` with the parsed reset; the
  workspace and session are kept; the next `run` resumes the same session (argv carries `--resume`
  and the same tool flags) and the candidate then goes through gates and review; a planning round
  stopped on a limit or its time limit keeps its work and the next round resumes it; `run --wait`
  waits until the reset (an injected clock) and continues, and stops at an owner step; an adapter
  with no `limit_hit` behaves as today.

## P5-T10 — Planning-stage writers: guarded, told their shapes, scoped safely

- **Why:** P4-G's designer and QA rounds were unguarded (finding 84), were discarded whole for one
  out-of-scope file (85), were not told the shapes `review` checks (86) or the plan's depth (87),
  and round 1 built three hi-fi mocks where the role asks for sketches first (88).
- **Read first:** `builder/design.py` (`DRAFT_TASK`, `draft_design`, `check_artifacts`),
  `builder/team.py` (`validate_design`), `builder/qa.py` (`DRAFT_TASK`, `draft_checks`),
  `builder/usage.py` (the guard, `project_attempt`), `builder/planning.py` (depth),
  `team/roles/designer.md`, `team/roles/qa.md`, appendix B findings 84 to 88.
- **Change:**
  1. **Guard.** `draft-design`, `draft-checks`, `review-plan`, `explore` and `spike` are estimated
     and checked by the reserve guard before they start, like an attempt, and pause the same way.
  2. **Scope.** A round that also changed files outside its scope copies the in-scope changes,
     refuses only the others (named in the result, kept in the round's folder for the owner), and
     never loses the rest. The task text names which plan files are read-only.
  3. **Shapes.** `DRAFT_TASK` states the exact shapes `review` checks (`design.json`'s keys,
     `brief.json`'s string lists, W3C colour and dimension values, `components.json`'s name lists,
     `motion.json`'s timed entries), and `draft-design` runs `validate_design` and the artifact
     checks at the end of the round and, when they fail, resumes the designer's session (P5-T9) with
     the errors to fix within the same round, before anything is copied;
     only folders under `directions/` count as directions.
  4. **Depth and notes for QA.** `draft-checks` tells QA the plan's depth and takes `--task`, like
     `draft-design`.
  5. **Sketch first.** Round 1 is sketches only (`kit/sketch.py`), rendered at 375 and 1280 px in
     light; hi-fi, dark and the state matrix are for the chosen direction. Before the pick the
     designer gets the behaviour contract (ids, labels, states), not layout rules; `validate_design`
     refuses directions whose sketches place their regions nearly alike (or that name the same
     interaction model).
- **Do not:** widen what a planning writer may change; copy out-of-scope edits; weaken
  `validate_design`.
- **Acceptance:** tests: each planning writer pauses before it starts when the guard projects past
  the reserve; a round that edited `plan/design.md` keeps its `plan/design/` work and names the
  refused file; a draft that breaks a shape is told the error in the same round (a stand-in designer
  fixes it when resumed with the errors); `draft-checks` passes the depth and the note; round 1 with hi-fi
  mocks or three look-alike sketches is refused.

## P5-T27 — QA can build and open the page in an exploratory session

- **Owner, 24 Dec 2026 (after P5-T11's smokes):** fix this before the next task on the board.
- **Why (findings 114, 117 and 121):** the exploratory session exists to try the app the way people do, and its
  prompt tells QA to run it and drive it with Playwright. QA's copy of the candidate has no installed
  packages and the sandbox has no network, so `pnpm install` fails at once (`ERR_PNPM_NO_OFFLINE_META`) and
  no probe runs in a browser: QA reads the source instead, and missed the seeded focus bug in two of the
  three sessions that finished. Vesper already prepares a worker's packages before it starts (finding 94);
  QA's session never got that. In the first live session QA also wrote a complete report and then hit the
  time limit, and none of its findings were recorded.
- **Read first:** `builder/exploratory.py` (`explore`, `read_report`, `TASK`, `SHELL`),
  `builder/worker_dependencies.py` (`plan`, `prepare`, the notes), `builder/runner.py` (`run`'s use of
  `prepare`, `explore_candidate`), `builder/sandbox/__init__.py` (the worker's cache and its environment),
  `builder/brains/__init__.py` (`launch`), findings 94, 95 and 114, `bench/fixtures/crumb-and-co/explore/`.
- **Change:**
  1. **Vesper prepares the packages.** Before the session starts in a sandbox, Vesper (no AI) installs the
     candidate's packages in QA's throwaway copy, `app/`, as it does for a worker: from the lockfile only
     (`pnpm install --frozen-lockfile`, and `go mod download` for each `go.mod`), with egress to the package
     registries only and the same refusal of a copy the dependency check does not accept. It never adds,
     removes or updates a package, whichever job owns `package.json`. The session gets the run's cache
     read-only, as a worker does.
  2. **QA is told what it has.** The prompt says that the packages are installed and that nothing new can be
     fetched; when preparing failed or was skipped, why; and when the build has no packages to prepare,
     only that nothing can be fetched. A failed preparation is a warning on the attempt
     and never stops the session. The session's record keeps the preparation's steps.
  3. **A complete report is not lost to the time limit.** When a session ends on its time limit but its report
     reads and accounts for every probe, its findings are recorded as from any session, with a warning that
     the session was cut off. Any other failed exit, and a report that cannot be read, end as today.
- **Do not:** give QA's session network beyond its own API; let anything QA does in `app/` reach the candidate;
  install anything the lockfile does not name; run outside a sandbox what is only done in one today; change
  QA's role, skills or pack (the fixtures' approvals would move); tune the prompt to the fixture's bug.
- **Acceptance:** unit tests: in a sandbox the session's copy is prepared from the lockfile, with no add or
  remove, for a job that owns `package.json` too, and the candidate is unchanged; the cache reaches the
  session; a failed or skipped preparation starts the session with the reason in the prompt and a warning;
  without a sandbox nothing is prepared; a timed-out session with a complete report records its findings and
  the warning; one with an incomplete or unreadable report fails as today, its files kept. Live: `vesper smoke explore` on the final
  commit, whose QA report shows probes run in a browser; the result in the PR. If
  `builder/worker_dependencies.py` changes, the three worker smokes too (README, "Each task's own smoke").

## P5-T28 — The code review accounts for every changed source file

- **Owner, 24 Dec 2026 (after P5-T11's smokes):** fix this before the next task on the board.
- **Why (findings 117 and 121):** the `review` smoke seeds two bugs in a 61-path candidate. On Sonnet the
  review missed the same one, R1, in two of three runs (P5-T9 and P5-T11). Both times the correctness
  reviewer found R2 and stopped after 8 to 11 turns, and its evidence vouched for the component that holds
  R1: on 21 Dec "I read ... ConfirmDialog ... in full. ConfirmDialog ignores Escape and backdrop clicks while
  busy", on 23 Dec "AddTodoForm and ConfirmDialog handle busy state ... correctly as far as I read them". The
  first repeats the file's own comment ("Escape and the backdrop do nothing") as a fact about the code; the
  code keeps the promise for Escape and breaks it for the backdrop. So the reviewer did not skip the file: it
  took a comment for the behaviour, and nothing asks it to point at the code that keeps each promise. On 21
  Dec it also said it had not read four other components in detail, and nothing showed the owner that.
- **Read first:** `builder/review_gate.py` (`CANDIDATE_SWEEP`, `lens_prompt`, `prompt`, `validate_report`,
  `merge`, `JS_SUFFIXES`), `builder/runner.py` (`review_candidate`, the packet's `paths`, the attempt's
  warnings), `tests/test_reviewer_lenses.py`, findings 50, 53, 117, 118 and 121,
  `bench/fixtures/pocket-todo/review/`.
- **Change:**
  1. **A promise is checked in the code.** The correctness lens, and the whole review where there are no
     lenses, is told that a comment, a type's documentation or a name says what the code should do, never
     what it does. For each promise a changed source file makes (in its comments and types) or the plan makes
     of it, it finds the line that keeps it, for every way in (each handler, key, pointer action, route,
     method and caller the promise covers); a promise with no such line on one of them is a finding, judged
     by the blocking rule as it is. It does not stop at the first blocker.
  2. **File by file.** It gets the list of changed source files and goes through each one. For each, the
     `correctness` evidence gives the path and the promises checked, each with the line that keeps it, or says that
     the file makes none. The prompt says that it may read several files in one turn, so that the list
     fits the turn limit; no default limit changes. The list holds the files in the packet's `paths` that
     the candidate still has and that are code: JavaScript and TypeScript, Python, Go, SQL, shell, HTML,
     CSS, Astro, Vue and Svelte. Tests, stories, lockfiles, data and deleted files are not on it.
  3. **Vesper shows what was not covered.** After a code review, Vesper adds a warning to the attempt naming
     each listed file that the correctness reviewer's own `correctness` evidence and findings do not name
     (the whole review's where there are no lenses; another lens naming a file does not count). A file is
     named by its path, or by its file name with the extension when no other listed file shares it; a bare
     component name does not count ("label" and "button" are ordinary words, and "I did not read ListHeader"
     is no coverage).
     This shows coverage only: it cannot tell whether a promise was really checked, which is what 1 and 2
     are for. The report is still used: the warning never refuses a report, sends a candidate back or
     approves one. When the designer blocks first, no code review ran and there is no warning.
  4. **The rule lives in the review prompt**, not in the reviewer's role, a skill or the pack, so no approved
     digest moves.
- **Do not:** tune the prompt to the fixture's bugs or name them; change what blocks (`CANDIDATE_BLOCKER_RULE`)
  or the report's schema; relax `validate_report`; change the model the owner's config maps to the reviewer;
  change the plan critique (P5-T25).
- **Acceptance:** unit tests: the correctness lens and the whole review get the list and the rule, the other
  lenses and the designer's review do not; tests, stories, lockfiles, binary and deleted files are not on the
  list; a report that leaves a listed file out is used as before and the attempt's warning names the file, also when
  another lens names it; one that names them all, by path or by an unshared file name with its extension, adds no warning; a designer's block
  adds none. Live: `vesper smoke review --fixture pocket-todo` on the final commit three times, all three
  raising both seeded defects with no blocker on the clean twin; the results, with each correctness
  review's turns and seconds, in the PR. If one of the three fails (a missed defect or a blocker on the clean
  twin), the cause is read from its log and fixed
  in general terms once, and three run again on the new final commit; a second failure leaves the task `doing`
  and goes to the owner with the reports.

## P5-T25 — The critique traces each promise to the gate that checks it

- **Owner, 21 Dec 2026 (during P5-T9):** the plan critique must find a promise no gate checks, before
  P5-T13 builds the planning loop on it.
- **Why (finding 111):** the critique's rule already blocks "a requirement or recorded decision that no
  gate asserts at all", yet the live critique smoke missed both known gaps on `pocket-todo` four times
  (P5-T22a on Sonnet and Opus, when `gaps.patch` still left the plan's text claiming both checks; then twice
  on the fixed fixture: its rerun and P5-T9's run, both on Opus): D1 (no gate runs the
  served app, so seed chrome or a missing dark theme passes) and D2 (only Add is probed for busy writes).
  Both are `gate-adequacy` gaps: the plan's promise is there, the gate code that would check it is not,
  and the critique appears to read the promise and the gate's name without tracing the gate code. P5-T13 ends the
  critique loop after two fix rounds, so a critique blind to such gaps passes them to the owner unseen.
- **Read first:** `builder/planning.py` (`review_plan`, its critique prompt, `plan_report_schema`,
  `validate_critique`, `attach_critique`), `builder/review_gate.py` (`CATEGORIES`, `category_schema`),
  `builder/team.py` and `builder/contracts.py` (what goes into the approved digest: `freeze_team`, the
  reviewer's profile and the knowledge tree), `builder/smoke.py` (the `critique` stage and its
  judgements), `builder/smoke_jobs.py` and `bench/fixtures/README.md` (the fixtures' recorded approvals),
  `bench/fixtures/pocket-todo/critique/` (`gaps.patch`, `defects.json`, `manifest.json`),
  `integrations/vesper-relay/SKILL.md` (the attested-report path), findings 47, 92 and 111.
- **Change:**
  1. **A trace in every new critique.** The critique's report gains a trace, in `plan_report_schema` as
     well as the prompt, with a cap on quote length and an entry cap set from the contract (never below its number of
     requirement ids; past the cap, every requirement id first, then the promises most at risk), so a
     full-depth report stays under the 256,000-character limit: one entry per promise, a promise being each checkable clause of a requirement,
     each state or failure path `plan/design.md`, `plan/design/components.json` or the contract promises, and each recorded decision a
     gate should check. An entry names what it belongs to (a requirement id; else a decision or job id; else the design or
     contract file and line that makes the promise), the gate (check id), the supplied
     file and line that asserts it (in `checks/`, or in `seed/` when the gate runs that file) or, for a
     command gate, its entry in `plan/contract.json`, and that line quoted; "accepted" for an item the plan proposes for the owner to accept
     (`accept` instead of `gates` in `planning.json`) and for a threat outside the owner's threat model,
     both still reported as advisories as today; or "none".
  2. **The rule lives in the critique prompt.** The prompt (in `review_plan`, not a reviewer skill or a
     knowledge-pack file, so the fixtures' approved digests do not move) says how to trace: read the gate
     code for each promise, not the plan's description of it; what counts is a line that fails when the
     promise is broken, not a gate's name, a comment or a test-strategy sentence. Finding 47's rule now
     works per promise: a promise no line asserts is a requirement with no assertion. More blockers per
     round may follow (finding 92); P5-T13's two fix rounds bound the loop.
  3. **Vesper checks the trace of a new report.** `review_plan` refuses a new report whose trace leaves out
     a requirement id, cites a check id the contract lacks, cites a file and line the packet does not hold,
     or quotes text that is not on that line (whitespace normalised, on the cited line or within one line of it).
     A "none" entry needs a blocking finding, in whatever category `CATEGORY_PROMPT` gives it, whose path or scenario
     names what the entry belongs to and whose scenario says gate adequacy (matched without case, with a hyphen or a space); without one the report is refused. A
     refused trace from a launched reviewer spends that critique, as any refused launched report does
     today (at most three per packet), so the match is lenient where it can be and the prompt shows the
     trace's exact shape. A report sent with `review-plan --report FILE --attest-independent` needs the
     trace too (update `integrations/vesper-relay/SKILL.md` to say so); its trace is checked with its other
     checks, before the human confirmation, and a refused one spends nothing (the report-size check, which
     runs after the confirmation today, moves ahead of it with them). A recorded
     critique receipt checked by `attach_critique` (P4-G's, the fixtures') is not held to the trace:
     `validate_critique` keeps its checks and the trace check is separate, called from `review_plan`.
- **Do not:** move either fixture's approved digest (no change to the reviewer's profile, skills or the
  knowledge tree; P5-T22b's job smokes start only from the owner's recorded approvals); refuse a recorded
  critique receipt for lacking a trace; add a finding category; weaken finding 47's proportionality rules (a gate gap blocks only for
  a requirement with no assertion or a plausible mistake by a competent engineer); fix the fixture's plan
  through review loops (the smokes test Vesper; widening `defects.json`'s `must_say` words to the ways a
  real catch is phrased, and raising the critique smoke's budget, `review_max_turns` and `review_timeout`
  in `manifest.json` to what a traced critique measures, within the loader's caps (1800 s, 100
  turns) and with `budget.wall_seconds` kept at or above the timeouts, stated in the PR with each added `must_say` word and the finding text that needed it, are allowed; the plan and gates are not touched); add a third-party import.
- **Acceptance:** unit tests: a new report without the trace, with a requirement id missing from it,
  citing a check or line the packet lacks, or quoting text that is not on the cited line is refused; a
  "none" entry without a matching blocking finding is refused; an attested report with a bad trace is refused before the confirmation and spends nothing, and
  the size check runs before the confirmation too; a recorded receipt without a trace still attaches; both fixtures still give their approved digests (`tests/test_smoke_jobs.py`). Live: `vesper smoke critique --brain top` on `pocket-todo` passes (it raises D1 and D2 on the gapped
  plan, and the clean plan's critique gives a verdict with a trace Vesper accepts), its
  result in the PR (README, "Each task's own smoke"). If it misses, it runs once more; a second miss leaves the task `doing` and goes to the owner with both reports.

## P5-T26 — A review that returns no usable report is launched once more

- **Owner, 22 Dec 2026 (after P5-T10's smokes):** one reviewer's malformed output should cost one
  relaunch of that reviewer, not the job.
- **Why (finding 118):** in P5-T10's `worker-frontend` smoke, J_PAGE attempt 1 passed its gates and four
  of the five code reviewers approved, but the readability reviewer ended
  `error_max_structured_output_retries` (Claude Code could not fit its report to the review schema in five
  tries) and exited 1. After its limit-stop and timed-out-with-no-reply checks, `review_session` fails every
  other non-zero exit (`require(code == 0, ...)`), so the run stopped ("Reviewer (readability lens) exited 1. Tested candidate remains pending.") and the owner had to
  run it again. P4-T13 already relaunches a review that timed out with no reply (finding 71); a reviewer
  that answered with no usable report is the same kind of transient miss.
- **Read first:** `builder/runner.py` (`review_candidate`, `launch_review`, `review_session`,
  `ReviewTimedOut`, `replied`, `reply_path`), `builder/brains/__init__.py` (`parse_result`) and
  `builder/brains/base.py`, `builder/review_gate.py` (`decode_provider_report`, which refuses an error
  result, and `validate_report`), `builder/pause.py` (`hit`), `builder/brains/claude_code.py` (how a result reports
  an error), P4-T13's section in `phase-4-better-websites.md`, findings 71 and 118.
- **Change:**
  1. **One relaunch for a call with no usable report.** In `run` (where P4-T13's retry applies), a review
     call (the designer's review, a lens or the whole review) that ends without a usable report is launched
     once more in a fresh read-only copy with the same limits, as a timed-out review is today. "No usable
     report": a call that is not a plan-limit stop (P5-T9's pause) and ends with a non-zero exit (a timeout
     included, with or without a reply), with no reply file, or with a reply that does not parse as the
     report or fails `validate_report`. A usable report (a zero exit and a reply that parses and passes
     `validate_report`) is never relaunched. `validate_report` runs in
     `review_candidate` today, after `launch_review` returns, so it moves inside the relaunch's scope.
  2. **One relaunch per call, whatever the cause.** A timeout and a malformed report share the single
     relaunch; the second failure leaves the candidate pending as today, its message naming both causes.
     Neither call is one of the job's attempts; the note goes on the attempt's warnings as P4-T13's does.
  3. **What is never relaunched:** a reviewer that changed its read-only copy, a linked reply or a reply
     file over the 256,000-byte limit (both fail closed as today), and a plan-limit stop (a pause, P5-T9).
     The read-only copy check, which today runs only after a zero exit, runs before the limit-stop check
     and the relaunch decision, whatever the exit (a limit stop that changed its copy fails closed).
  4. **The first call's reply is kept.** Before the relaunch, the failed call's reply (if any) is copied
     beside the attempt's review logs and named in the warning, so a blocker it raised is not lost with the
     session's temporary folder.
- **Do not:** relaunch outside `run` (a direct `review` keeps failing at once, as P4-T13 does); change
  `review-plan`'s critique accounting (a refused launched critique still spends one); relax
  `validate_report` or the read-only copy check; add a third-party import.
- **Acceptance:** unit tests (a stand-in reviewer): a call that exits 1 with an error result and no report
  is launched once more and its second, valid report is used; a reply that fails `validate_report` is
  relaunched once; a second failure leaves the candidate pending with both causes in the message; a
  timeout then a malformed report spends one relaunch, not two; a reviewer that modified its copy, a
  linked reply and a limit stop are not relaunched (a reviewer that changed its copy and exited 1
  included); the failed call's reply is kept and named; a direct `review` is not relaunched. Live: `vesper
  smoke review --fixture pocket-todo` and `vesper smoke worker-frontend` on the final commit, results in
  the PR (README, "Each task's own smoke").

## Planning inside Vesper (P5-T12, P5-T13)

**Owner, 12 Dec 2026 (during P4-G):** the planner becomes an agent inside Vesper, a product manager
like the tech lead, the designer, QA and the engineers, so that everything from the first idea to the
approved plan resides in Vesper. Today the planner role is instructions the host assistant follows by
hand: its interview, its edits to the plan and its cost are outside Vesper (the usage ledger and the
reserve guard never see them), and when the critique blocks, the host assistant patches the plan and
even QA's checks itself. P4-G showed the cost: 13 and 10 critique rounds on two plans, each fixed by
hand, with no end rule (appendix B, finding 92).

The model stays the one P4 built for the designer and QA: Vesper launches each planning-stage role
as a writer in the sandbox over a copy of `plan/`, with its role, skills and knowledge pack, and
checks what it wrote. What is new is that the roles can ask the owner questions, and that Vesper, not
an AI, carries the questions and the answers. P5-T12 is the content (the product manager's pack and
skills), P5-T13 the tools (the planning loop). Supervised planning by the host assistant stays
possible.

## P5-T12 — Product manager: role, knowledge pack and skills (content)

- **Why:** the planner role (`team/roles/planner.md`) and its two skills (`discovery`,
  `owner-decisions`) are a good outline, but the planner has no knowledge pack. Every other role
  that works at senior level got one in phases 3 and 4 (designer, tech lead, QA, backend,
  reviewer). Without one, a planner brain falls back to generic habits: feature lists instead of a
  person's journey, vague acceptance ("fast", "easy"), questions about routine details, silent
  defaults, and scope that grows.
- **Read first:** `team/roles/planner.md`, `team/skills/discovery/SKILL.md`,
  `team/skills/owner-decisions/SKILL.md`, `docs/PLANNER.md`, `builder/knowledge.py` (the pack
  format, P3-T2), `builder/team.py` (`PROFILES`, role revisions), the designer and tech-lead packs
  (`team/knowledge/designer/`, `team/knowledge/technical-lead/`) for the house style, P4-T1, P4-T6
  and P4-T7 in the phase 4 file, appendix B findings 84 to 92.
- **Change:**
  1. **The role.** `team/roles/planner.md` becomes "Product manager (planner)". The role id stays
     `planner`, so frozen runs and the board keep their names. It owns: the conversation with the
     owner (through Vesper's questions, P5-T13), the problem, the product brief, the scope and its
     exclusions, the acceptance criteria and their failure paths with QA, the decision log and the
     owner's recommended set, the phases and the job list with the tech lead. The tech lead keeps
     the architecture, QA the checks, the designer the design. Add how it works with each of them:
     what it hands over, what it waits for, and what it never decides for them.
  2. **The knowledge pack** `team/knowledge/planner/` (format from P3-T2: front matter `title`,
     `tags`, `last_checked`, `sources`, `licence`; one flat folder of `*.md`). Research at
     implementation time from the sources named, write in our own words, and record the date read.

     | File | Contents |
     | --- | --- |
     | `problem-framing.md` | Why before what: the problem statement, who has it and when, the success measure, non-goals; build, buy or don't build; the working-backwards press release and FAQ (Amazon) as a short exercise; jobs to be done (the job, the trigger, the hiring criteria) |
     | `discovery-interview.md` | The question bank by depth (skip 2–3, focused 5–8, full 10–15 over rounds); asking about past behaviour, not hypotheticals (The Mom Test); one example person and journey first; follow-ups that find the edge cases; when to stop asking |
     | `question-design.md` | How to write a question the owner can answer in seconds: plain words, why it matters, two to four real options with their limits and the date checked, the recommendation first, the consequence of each, no leading wording, never a silent default; kinds of question (an owner decision, a fact, a preference, a confirmation); at most three per round; batching related ones into one recommended set |
     | `product-brief.md` | The template for `plan/product.md`: the user and journey, scope, exclusions, content, delivery target, success measures, open questions, what is carried over from earlier runs; a filled example for an app and one for a site |
     | `acceptance-criteria.md` | Turning a need into a checkable claim (precondition, action, observable result, who checks it); Given/When/Then; INVEST for jobs; user story mapping (backbone, walking skeleton, slices; Jeff Patton); the failure-path taxonomy (empty, loading, partial, error, retry, offline, permissions, limits, two actors at once, time and time zones, long and hostile content, accessibility) and how each becomes a row with a gate |
     | `scope-and-slicing.md` | The smallest slice that delivers a complete observable outcome; appetite and fixed time with variable scope, rabbit holes and no-gos (Shape Up); MoSCoW, RICE and Kano for when the owner must choose; cutting scope without cutting quality; phases and jobs of about 400 changed lines |
     | `metrics.md` | Success measures a project can actually observe; leading and lagging measures and guardrails; the HEART framework (Google); a north-star measure for a product, a single checkable outcome for a small build |
     | `risks-and-assumptions.md` | The four big risks (value, usability, feasibility, viability; SVPG); the pre-mortem (Gary Klein); the assumption log (the assumption, how it is confirmed, when) and assumption mapping; which risks are the owner's to accept, put in plain words |
     | `product-types.md` | Short playbooks by kind of project (landing page or local business site, content site, CRUD web app, dashboard, internal tool, SaaS with sign-in, API or service, Git change to an existing product): typical journeys, the capabilities that usually apply (from `capabilities.md`), the questions that usually matter, and the traps |
     | `privacy-and-compliance.md` | What the owner must hear about early: personal data and where it lives, cookies and analytics consent, accessibility expectations (WCAG 2.2 AA), commercial terms of free tiers, licences of content and fonts; plain-language prompts, never legal advice |
     | `anti-patterns.md` | Planning mistakes, each with how to spot it in a plan: solution first, a feature list with no journey, acceptance that cannot be checked, asking routine questions, a silent default, a hidden risk, gold-plating, scope that grew without a decision, a plan the critique keeps patching without a decision from the owner |

     Licences: the sources above are read for ideas only and written up in our own words; quote
     nothing longer than a short phrase, and name each source in the file's `sources`. GOV.UK's
     Service Manual (user needs, discovery, plain language) is under the Open Government Licence and
     may be adapted with attribution.
  3. **Skills.** Keep `discovery` and `owner-decisions` as core skills and tighten them to the pack.
     Add three: `product-brief` (writing `product.md` and `decisions.md` from the interview),
     `acceptance-criteria` (requirements, failure paths and the hand-off to QA), and
     `scope-and-slicing` (phases and jobs with the tech lead). Each skill names the pack files it
     uses.
  4. **Revisions.** The new pack and skills change the planner's revision (its knowledge pack and core
     skills count toward it); update the tests that pin the planner's skills
     (`tests/test_planner_role.py`) and the `verify-facts.sh` line for P4-T6 if its pinned text
     changes.
- **Do not:** give the planner the tech lead's, QA's or the designer's decisions; let any text
  suggest the planner may answer for the owner or take silence as a choice; copy text from the
  sources.
- **Acceptance:** every pack file has valid front matter and names its sources and date;
  `vesper kb search --role planner "landing page questions"` returns `product-types.md` and
  `discovery-interview.md`; `vesper kb search --role planner "acceptance criteria"` returns
  `acceptance-criteria.md`; each `anti-patterns.md` entry says how to spot it in a plan; the role
  file names what the planner owns and what it hands to each other role; the planner's revision
  changes; the pinned tests and `verify-facts.sh` are updated.

## P5-T13 — The planning loop: Vesper plans, asks and stops before implementation

- **Why:** with a product manager, a tech lead, a designer and QA all able to write the plan, Vesper
  can run planning end to end: the owner answers questions and approves, and nothing reaches an
  engineer before that approval. Today `start` hands the plan to the host assistant, and P4-G's
  critique loop had no end rule (finding 92). Once this task is `done`, the owner re-runs P4-G
  (`/phase-gate`: both briefs, Vesper writing the plans; `00-context.md`, "Phase 5 starts with
  P4-G blocked").
- **Read first:** `vesper.py` (`start`, `draft-design`, `draft-checks`, `review-plan`, `continue`
  from P5-T11), `builder/design.py` (`draft_design`: a consult role launched as a worker for one
  planning round), `builder/qa.py` (`draft_checks`), `builder/planning.py` (`validate_planning`,
  `review_plan`, depth, the recommended set on the plan sheet), `builder/decisions.py` (blockers and
  `decide`), `builder/approvals.py` (the human-only confirmer), `builder/team.py` (`PROFILES`,
  `freeze_team`), `builder/knowledge.py` (`pack`), `builder/usage.py` (the guard), P5-T22 (`vesper smoke`, the fixtures), P5-T9, P5-T10,
  P5-T11, P5-T12, P4-T14 (the recommended set), P2-T2 (confirmations), AGENTS.md.
- **Change:**
  1. **Planning rounds, not new permissions.** The planner and the tech lead keep `consult` access in
     `PROFILES`, so `freeze_team` still refuses them as job roles. Like `draft_design` and
     `draft_checks`, a planning round launches the role as a worker for that one call, in the sandbox,
     over a copy of `plan/` (`seed/` and `checks/` read-only). The planner's round mounts its own pack
     and the tech lead's (`capabilities.md`, `hosting.md` and the records template are what its
     owner-decisions skill reads); the tech lead's mounts its own.
  2. **Who writes what.** Each round may change only what its role owns; a round that also changes
     something else keeps its own changes, refuses only the others and names them (P5-T10):

     | Writer | Files | `planning.json` sections |
     | --- | --- | --- |
     | Planner | `product.md`, `decisions.md`, `contract.json` (title, delivery, requirements, jobs), `adr/` records decided by the owner, `questions/planner.json` | `problem`, `assumptions`, `risks`, `stack`, `threat_model`, `phases`, `decisions`, `impact`, `rationale` |
     | Tech lead | `architecture.md`, `api-contract.md`, `adr/` records decided by the technical lead, `questions/technical-lead.json`, `proposals.json` (the stack, framework, API style and library lines it recommends, with alternatives, limits and packages) | `architecture` (except `author` and `revision`), `handoff`, `options`, `components`, `reachability`, `concurrency` |
     | Designer | `design/`, `design.json`, `design.md`, `questions/designer.json` | none |
     | QA | `acceptance.md`, the checks in `checks/`, `questions/qa.json` | `failure_paths`; the contract's `checks` and their job assignments |
     | Vesper | `answers.json`, `estimate` | `version`, `authors` (each round's session id), `architecture.author` and `architecture.revision` (the tech lead's round and role revision), `existing_design` at skip depth |

     An ADR's `Decided by:` line says whose it is; a record that says the owner decided is accepted
     only with the confirmed answer it cites (item 4).
  3. **Questions, carried by Vesper.** Any writer that needs the owner writes its own
     `questions/<role>.json`: at most three questions per round per writer, each `{id, kind:
     decision | recommended_set | fact | preference | confirmation, question, why, options:
     [{label, limits, consequences}], recommended, decision_id}`. A `recommended_set` question is the
     owner's recommended set (P4-T14): its `lines` are `[{decision_id, recommended, alternatives,
     limits, packages}]`, it counts as one question, and the owner accepts it whole (`vesper answer
     Q_ID --accept`) or changes any line (`--line DECISION_ID=LABEL`, repeatable); each line is
     recorded as the owner's answer. Vesper refuses a question that names a `decision_id`, or whose
     subject is an owner decision kind (stack, framework, API style, a library, database, hosting,
     auth, deployment, scope, a risk), unless its kind is `decision` or `recommended_set`. Vesper
     puts the questions to the owner: in a terminal it asks them one by one; otherwise it prints them
     and the owner answers with `vesper answer`; P5-T1's connector asks them through MCP elicitation.
  4. **Every answer is the owner's, and the program checks it.** Every answer, whatever its kind, is
     confirmed through the human-only confirmer (P2-T2): the terminal prompt the owner types, the
     macOS dialog showing the question and the answer, or the connector's elicitation. The host
     assistant can never record one. Vesper alone writes `plan/answers.json` (each answer with the
     owner's words, the time and the confirmation); a round that changes it is refused. `review`
     refuses an ADR with `Status: accepted` and `Decided by: the owner` unless it cites a confirmed
     answer that matches it. "You decide" is recorded as the owner accepting the recommendation in
     their own words, never as silence.
  5. **`vesper plan`, one planning round.** From the run's state it runs the next step, in this order:
     the planner drafts the problem, journey and scope and asks its questions; the tech lead writes the
     options memo and the components, and proposes the stack, framework, API style and library lines
     (`proposals.json`); the planner assembles them with its own lines (database, hosting, auth,
     deployment, build or buy) into one `recommended_set` question and records the answers as
     decisions and records; the tech lead completes the architecture with those answers; then the
     designer (`draft-design`, with its owner rounds), QA (`draft-checks`), Vesper's estimate and the
     critique (`review-plan`). Each round gets the answers so far and the findings addressed to its
     files. It stops whenever questions are waiting and says what the owner must do (P5-T19 later holds
     questions and keeps running the rounds that do not depend on them); it is safe to run
     any number of times; it runs under the reserve guard and keeps stopped rounds (P5-T9, P5-T10).
  6. **The critique loop has an end.** After a blocking critique, Vesper sends each blocker to the role
     that owns its path, for at most two fix rounds. After that, or as soon as a blocker can only be
     settled by the owner, the remaining blockers go to the owner, who decides each with `decide`
     (fix, or accept the risk). From the second critique on, the critique is told which earlier
     findings were fixed and how, so it judges against the same bar.
  7. **`continue` runs it.** In a run planned by Vesper, P5-T11's `vesper continue` runs `vesper plan`
     for every planning step and stops at the owner's steps; in a supervised run it keeps printing the
     planner's step for the host assistant.
  8. **Supervised planning stays.** The host assistant can still write the plan by hand
     (`docs/PLANNER.md`); `vesper plan` is the default for a new run.
  9. **Pinned facts.** Update the Pocket Todo fixture's `architecture.revision` if the tech lead's
     revision changes, and any `verify-facts.sh` line whose pinned text changes.
  10. **Its stage smoke.** Add the `planner` stage to P5-T22's smokes: an idea and scripted owner
     answers in, a plan that passes `review` out, with its fixture and budget.
  11. `docs/USAGE.md` and `docs/WORKFLOWS.md` explain the loop; the entry skill tells the host
     assistant to run `vesper plan` (or `continue`) and relay the questions, never to answer them or
     plan itself.
- **Do not:** give the planner or the tech lead `write` access in `PROFILES` or let them take a job;
  let any AI answer a question meant for the owner, or record an answer outside the confirmer; take
  silence or a delegated default as an owner decision; approve; let a writer change another role's
  file or section, or `answers.json`; start any job before approval; remove supervised planning;
  weaken `review`, the critique, `prove-checks` or `approve`.
- **Acceptance:** tests with stand-in brains: a stand-in planner writes `product.md` and two
  questions, Vesper asks them in a terminal and records `answers.json` with the owner's words, and
  the next round's prompt carries the answers; an answer of each kind needs the confirmer, and an
  attempt to record one without it is refused; a question that names a `decision_id` with kind
  `preference` is refused; a `recommended_set` question accepted whole records every line, and one
  changed with `--line` records the changed line; a round that edits `answers.json` or another role's
  file keeps its own changes and names the refused path; `review` refuses an owner-decided ADR with
  no matching confirmed answer; the planner and the tech lead still cannot be a job's role; the round
  order is as item 5 and stops at waiting questions; a blocking critique routes each blocker to its
  owner's role, and after two fix rounds the rest reach the owner as `decide` items; a stand-in run
  from `start` to an approvable full-depth plan passes `review` with no hand-written plan file;
  `vesper continue` runs `vesper plan` for planning steps in a Vesper-planned run; the `planner` smoke
  passes with a good stand-in and fails with a bad one.

## P5-T11 — `vesper continue` and automatic usage readings

- **Why:** across many windows the owner (or the host assistant) must know which command comes
  next; today that lives in a chat session (`/next-task`, `/phase-gate`), not in Vesper. And the
  guard sees only readings the owner pastes, never the host assistant's own use.
- **Read first:** `vesper.py` (the commands), `builder/runner.py` (`status`), `builder/usage.py`
  (`record_reading`), `builder/wizard.py` (`vesper setup`), P5-T9, P5-T1 (which will call this).
- **Change:**
  1. **`vesper continue`** reads the run's state and does the next safe step: a planning round, the
     critique, `review`, `run` (resuming any kept call), the exploratory session, `export`; or, when
     the next step is the owner's (the recommended set, approval, a decision, a design pick, a
     rating, where to export, the answers to waiting questions) or the planner's, which the host assistant does (write or revise the plan after `start`, revise the plan
     for a critique's blockers, write the note for a design round; for a critique blocker it names
     both ways on: the planner revises the plan, or the owner runs `decide F_ID --fix` or
     `--accept-risk`). It prints
     exactly what to do, says whose step it is, and stops. `export` runs only with the destination
     the owner gave (`--to DIR`); without one it is the owner's step. It is safe to run any number of
     times, takes `--wait` (P5-T9) and says what it did in one line per step.
  2. **Readings without pasting.** `vesper setup` offers to install a status-line hook for the
     owner's interactive Claude Code that records `rate_limits` (five-hour and seven-day
     `used_percentage` and `resets_at`) into the usage ledger, at most once a minute (an existing
     `statusLine` setting is shown to the owner and kept: the hook runs it and passes its output
     through, never replacing it silently); the guard
     uses the newest reading from it or from `vesper usage record`. First check in a spike whether
     the status line's data reaches `-p` runs; if it does, the sandboxed calls record too.
  3. **Whole-project schedule.** `review` shows the plan's estimate as windows and days at the
     owner's reserve (for example "about 6 five-hour windows over 2 to 3 days").
  4. `docs/USAGE.md` explains `continue` and the hook; `SETUP-draft.md` the hook's setup.
- **Do not:** take an owner step (approve, decide, accept a risk, pick, rate) or answer a
  confirmation; install the hook without asking; read anything from the status line but the
  rate-limit fields.
- **Acceptance:** tests: `continue` from each run state does the right next step, or prints the
  owner's or the planner's step (naming whose) and stops, including a run just started, a critique
  with blockers and an export with no destination; run twice in a row it does no step twice; the
  hook script turns a sample status-line JSON into one ledger reading, ignores JSON without
  `rate_limits`, and keeps an existing status line's output; the plan sheet shows the estimate in
  windows and days.

---

## P5-T14 — The owner's page: plan, questions, risks and progress in one browser page

- **Owner, 12 Dec 2026 (during P4-G):** one page shows the owner everything a run needs from them,
  instead of terminal output and files spread across a run folder.
- **Why:** P5-T2's `vesper open` is a static index of plan files, wireframes and check results. In
  P4-G the owner compared directions on a hand-built page, read the recommended sets as long
  messages and could not see at a glance what was waiting for them, what it would cost or what they
  were accepting.
- **Read first:** P5-T2 (`vesper open`), P5-T13 (`questions.json`, `answers.json`), P5-T11
  (`continue`), `builder/sheets.py` (the plan sheet), `builder/usage.py` (the estimate),
  `builder/runner.py` (`status`), `builder/decisions.py` (the backlog).
- **Change:** `vesper open` grows into the owner's page, still a static HTML file the runner writes
  (no server, no JavaScript dependency, works offline), rewritten after every command that changes
  the run:
  1. **Waiting for you:** the questions, the recommended set (each line, its alternatives and their
     limits), the design directions side by side (phone and laptop, light and dark), the findings
     awaiting a decision, and the approval; each with the exact command to run, which the page shows
     and never runs.
  2. **The plan in brief:** the problem, the journey, scope and exclusions, the ceremony level and what
     it includes and leaves out (P5-T16), the requirements with their gates, the jobs and their order,
     and the risks the owner accepts by approving, in plain words.
  3. **Progress and cost:** each job's state and attempts, the gates, the reviews, the plan-limit
     estimate in windows and days, the readings so far, and whether the run is paused for limits and
     until when.
  4. **History:** the owner's answers and decisions with their dates and words.
- **Do not:** add a server, a login or a write action to the page (approvals stay in the terminal or
  dialog); load anything from the internet; show a secret.
- **Acceptance:** tests: the page lists waiting questions, the recommended set, directions and
  findings for a stand-in run in each state; every command it shows is the one `continue` would ask
  for; it loads with no network request; it is rewritten after `answer`, `decide`, `approve` and
  `run`.

## P5-T15 — Tell the owner when Vesper waits

- **Owner, 12 Dec 2026 (during P4-G):** a run that waits for the owner (a question, a pick, a
  decision, an approval, a limit reset) says so where the owner will see it.
- **Why:** P4-G's runs sat waiting for hours: overnight on a sleeping Mac, and for answers nobody
  knew were needed. A multi-day run (P5-T9's `--wait`) only works if the owner hears when it needs
  them.
- **Read first:** P5-T9 (`--wait`, pauses), P5-T11 (`continue`), P5-T13 (questions), P5-T14 (the
  owner's page), `builder/approvals.py` (the macOS dialog), `builder/config.py` (the personal
  config).
- **Change:**
  1. **On the Mac:** a notification (`osascript display notification`, standard library only) when a
     run starts waiting for the owner, finishes, or pauses for limits (with the reset time), naming
     the run and what is waiting; clicking it is not required to act.
  2. **On the phone, opt-in:** `[notify]` in the personal config may name a push service the owner
     sets up (for example a self-hosted ntfy topic or Pushover; set up by `vesper setup`, the token in
     the Keychain). The message carries only the run's name and the kind of wait, never plan content,
     code or secrets.
  3. **No repeats:** one message per new wait; a reminder at most once a day while it lasts.
  4. A wait for the Mac to wake (P4-T13) or power (`pmset` says battery is low) is reported once.
- **Do not:** send plan content, code, findings' text or secrets anywhere; enable phone notifications
  without the owner's setup; act on a reply (answers stay in Vesper's channels).
- **Acceptance:** tests with stand-in notifiers: a run that reaches a question, a decision, an
  approval, a limit pause and completion sends one message each with only the run name and the kind
  of wait; no message for the same wait twice within a day; the phone notifier is off without
  config; no message contains plan text.

## Working like a company (P5-T16 to P5-T21)

**Owner, 12 Dec 2026 (after P4-G's planning stage):** Vesper's agents should work like employees of a
real company, not only follow a fixed process. P4-G spent four days planning two small apps: every
build ran at the highest depth; any change after a critique restarted the critique and the proofs;
nobody decided "good enough"; colleagues could not ask each other; the lessons stayed in the gate
report; and the Mac's battery, Docker and a new Go advisory stopped work unannounced. These six
tasks give Vesper what a company has: a level of care chosen per project, delivery in slices,
controlled change, a delivery manager, retrospectives and facilities checks.

## P5-T16 — Ceremony levels: the care a project gets is the owner's choice

- **Why:** every build runs at `full` depth today (`builder/planning.py`: a build is `full`), so a
  landing page got four review lenses, 23 gates and an 81-row failure matrix, the same as a product
  that holds people's data. Depth should follow risk and the owner's intent.
- **Read first:** `builder/planning.py` (depth), `builder/runner.py` (`LENSES`, the review per job),
  `builder/qa.py` (the full-depth extras), `team/roles/qa.md`, `team/skills/discovery/SKILL.md`,
  P5-T13 (the recommended set), 00-context.md (planning decisions).
- **Change:**
  1. **Three levels**, put to the owner on the recommended set (a line `ceremony`):
     `prototype` (prove an idea: today's `skip` depth sections, no plan critique, the seed's gates and
     one journey check, and the independent review of every job's candidate, which no level drops),
     `product` (today's `focused` depth: its plan sections and the plan critique, a combined job review,
     the gates for each requirement),
     `production` (today's `full`: every section, the plan critique, the four lenses on every job,
     the full-depth QA extras). The planner recommends one from the product type and the impact (data, money, other
     people's information, the internet), with a reason.
  2. **Depth follows the level**, raised but never lowered by impact: a project with material data,
     security, integration or deployment impact is planned at `production` whatever level was chosen
     (00-context, "Process proportional to risk"), and the sheet says why.
  3. **The bar is shown:** the plan sheet shows the level and what it includes and leaves out, so the
     owner accepts the risks of a lower level knowingly (P5-T14's page shows it too).
- **Do not:** pick the level for the owner; lower the level below what the impact requires; drop the
  independent review of a job's candidate at any level, or the plan critique at `product` and
  `production`; reduce the lenses at `production`; weaken digests, scope checks or read-only review
  copies.
- **Acceptance:** tests: each level drives the sections `review` requires, whether the plan critique
  runs, the lenses per job and the QA extras as listed; every job's candidate is independently reviewed
  at every level; material impact raises a project to `production` and the sheet says why; a run with
  no recorded `ceremony` answer cannot be approved (builds only: a Git change, a repair and the
  replays keep today's depth rules).

## P5-T17 — Slices: a walking skeleton first, then plan the next slice with evidence

- **Why:** Vesper plans the whole product up front and locks it before any code. A company builds a
  thin, working slice early and learns from it. P4-G planned every state of two apps before a single
  page existed, and the critique kept finding gaps that a running skeleton would have shown.
- **Read first:** `builder/contracts.py` (the contract, jobs), `builder/runner.py` (`approve`, `run`,
  `export`), `builder/planning.py` (`phases`), P5-T13, P5-T16.
- **Change:**
  1. **Slices in the plan.** `planning.json` `phases` becomes the slice plan: slice 1 is a walking
     skeleton (one complete journey end to end, deployable or exportable), later slices add scope.
     The owner approves slice 1's jobs, gates and risks; later slices stay drafts.
  2. **One run, several approvals.** After slice 1 is accepted, `vesper plan` plans slice 2 with the
     built code as the seed's baseline and what the reviews and gates found; the owner approves it the
     same way. Each slice has its own digest; an approved slice is never changed by a later one
     except through the next slice's own jobs.
  3. **Export per slice.** Each accepted slice can be exported or applied, so the owner can use or
     show the skeleton early.
- **Do not:** start a slice's jobs before its own approval; let a later slice change an earlier
  slice's approved plan; drop the independent review or the gates for any slice.
- **Acceptance:** tests: a two-slice stand-in run approves and builds slice 1, then plans and approves
  slice 2 against slice 1's accepted code; slice 2 cannot start before its own approval; slice 1's
  digest and records are unchanged; each slice exports.

## P5-T18 — Controlled change: amendments, diff-only critiques and incremental proofs

- **Why:** any change to a check or plan file after a critique invalidates the critique and every
  proof (P4-G: six proof runs of about an hour, 23 critiques). A company handles small change
  requests without restarting the project.
- **Read first:** `builder/planning.py` (`review_plan`, the critique record), `builder/qa.py`
  (`prove_tree`, the proof record), `builder/contracts.py` (`review_bundle`, the packet digest),
  `builder/runner.py` (`approve`, `add-check`), `builder/amendments.py` (P2-T6: additive amendments
  whose digests chain to the approval digest), P5-T13.
- **Change:**
  1. **Incremental proofs.** The proof record keeps each check's result with the digests of what it
     depends on (the check's files, its broken variant, the base). After a change, `prove-checks`
     reruns only the checks whose inputs changed and reuses the rest.
  2. **Diff-only critiques.** A critique after a revision gets the earlier critique, the findings and
     how each was addressed, and the diff; it judges the diff and any earlier finding, and may raise
     a new blocker only for the changed parts or for a defect the change caused.
  3. **Amendments after approval.** A small change to an approved plan (a check fix, a wording or a
     requirement detail) is an amendment, built on `builder/amendments.py`: the amendment records the
     diff, its digest chains to the previous amendment's (the first one's to the approval digest),
     and the run's state keeps the chain, so a changed, removed or reordered amendment is refused like
     a changed approval; `run`, `export` and the Git patch verify the chain. The owner confirms it on
     its own sheet showing the diff (a protected action, P2-T2); only the affected checks are
     re-proven and only the diff is critiqued. This lifts `builder/amendments.py`'s additive-only rule
     for owner-confirmed amendments only; `add-check` stays additive. A job whose frozen inputs (its
     paths, goal, checks and the plan files it reads) the amendment does not change keeps its accepted
     result, bound to the same frozen digest; an accepted job whose inputs it changes is re-gated and
     independently reviewed again before the run can export; any other unfinished job runs against the
     amended plan.
- **Do not:** reuse a proof whose inputs changed; let an amendment widen scope, permissions or a
  job's paths without the owner seeing it on the sheet; skip the independent review of a changed job.
- **Acceptance:** tests: a change to one check reruns only that check's proof; a diff-only critique
  is given the earlier findings and the diff and cannot block on an unchanged part; an amendment to an
  approved plan needs the owner's confirmation, chains its digest to the approval's, is refused when
  changed or reordered afterwards, reruns only affected proofs and keeps untouched jobs accepted;
  `export` refuses a run whose amendment chain does not verify.

## P5-T19 — The delivery manager: budgets, triage, colleagues' questions and fewest sittings for the owner

- **Why:** nobody in Vesper decides "good enough" or owns the schedule. In P4-G reviewers and the
  critique raised findings without end, QA could not ask the tech lead what a rule meant, and the
  owner was asked something many times over four days.
- **Read first:** `builder/decisions.py` (the backlog, `decide`), `builder/usage.py` (estimates, the
  guard), `builder/runner.py` (attempts, reviews), P5-T11, P5-T13, P5-T14, P5-T16.
- **Change:**
  1. **Budgets.** Each job and each planning round gets a budget (weighted tokens and wall time) from
     the estimate at the project's level (P5-T16). An overrun pauses the work and asks the owner to
     extend, simplify or stop, with the numbers.
  2. **Triage.** Every finding (critique, review, exploratory) is triaged by rules against the level:
     a blocker under the level's bar is fixed by its owning role; above the fix-round cap, or a choice
     only the owner can make, it goes to the owner; an advisory below the bar goes to the backlog
     without a fix round, except security and data advisories, which still wait for the owner's
     decision as they do today (`awaiting_decision`). The rules are in the delivery manager's role file, and every triage is
     recorded with its reason.
  3. **Colleagues ask colleagues.** A role's question about another role's work (QA to the tech lead,
     the frontend to the designer) goes to that role's next round through Vesper, with the answer
     recorded. P5-T13's rule applies first: a question that names a `decision_id` or concerns an owner
     decision kind (stack, framework, API style, a library, database, hosting, auth, deployment,
     scope, a risk) always goes to the owner, never to a colleague, and Vesper refuses an agent's
     answer to one.
  4. **Fewest sittings.** This changes P5-T13 item 5: `vesper plan` (and `run`) hold an owner question
     and keep running every round that does not depend on it; the owner is asked only when no round
     can proceed without an answer, and then every held question is asked in that one sitting. A
     planning run therefore asks the owner at most once per step that needs them (the brief's
     questions, the recommended set, the design pick, the approval).
  5. A `delivery-manager` role file (no brain of its own unless triage needs judgement, then the
     reviewer brain) holds the triage rules and the escalation wording.
- **Do not:** let triage drop a blocker silently or accept a risk (only the owner accepts); spend over
  a budget without the owner's answer; route an owner's question to an agent.
- **Acceptance:** tests: an overrun pauses with the numbers and the three choices; triage sends a
  below-bar advisory to the backlog and an above-cap blocker to the owner, each with a recorded
  reason; a QA question for the tech lead reaches the tech lead's next round and its answer comes back;
  a colleague question about an owner decision kind goes to the owner and an agent's answer to it is
  refused; a planning run with questions from the planner and the designer that do not block each
  other asks them in one sitting, and rounds that do not depend on a held question keep running.

## P5-T20 — Retrospectives: the company learns from each run

- **Why:** P4-G taught lessons a senior team would keep (Go's HTTP parser answers 400 before a
  handler runs; Radix primitives inject `<style>` elements that a strict CSP blocks; smooth scrolling
  makes position checks lie; phones on plain http are not a secure context). Today they live in the
  gate report, not in the knowledge packs the agents read.
- **Read first:** `builder/learning.py` (`record`, `summary`, `promote`), `builder/playbook.py`,
  `builder/knowledge.py` (packs), `vesper learn`, AGENTS.md (no automatic self-edits).
- **Change:**
  1. **A retrospective at the end of each run** (and each slice): from the run's evidence (reviews,
     gate failures, sent-back attempts, critique findings, owner decisions) each role's brain proposes
     at most three changes to its own knowledge pack or skills, each with the evidence that motivates
     it.
  2. **The owner approves each proposal** on a sheet showing the diff, confirmed through the human-only
     confirmer (P2-T2). Approved ones land in a local overlay, `knowledge/<role>/` under Vesper's state
     folder (beside `learning.json`), never in Vesper's shipped `team/knowledge/`: `knowledge.pack()`
     merges the overlay after the shipped pack, the overlay counts toward the role's revision (so a
     frozen run keeps the version it had), and each overlay file carries `last_checked` and the run as
     its source. Rejected ones are recorded so they are not proposed again.
  3. **Upstream only by review.** The owner may send approved overlay files to Vesper itself as a pull
     request through P5-T3's repair route (independent review, the owner merges); nothing is written
     to the shipped source otherwise.
  4. `vesper learn` lists pending and applied proposals.
- **Do not:** apply a proposal without the owner's confirmation; write a proposal into Vesper's shipped
  `team/knowledge/` or skills; change a role's permissions or the runner from a retrospective; copy
  project code or secrets into a pack.
- **Acceptance:** tests: a stand-in run's retrospective produces proposals with evidence; nothing is
  written before the owner confirms through the confirmer; an approved proposal lands in the local
  overlay with valid front matter, `pack()` returns it after the shipped files, the role's revision
  changes, and `team/knowledge/` is unchanged; a rejected one is not proposed again.

## P5-T21 — Facilities checks: the office is ready before long work

- **Why:** P4-G lost hours to the office, not the work: the Mac slept on 1 % battery mid-proof
  (`caffeinate -i` does not stop low-battery sleep); the first `vesper doctor` after an idle spell
  reports Docker not ready (findings 71, 91); and a new Go advisory made every Go gate fail until the
  image's Go was bumped (finding 90).
- **Read first:** `builder/doctor.py` (`doctor`, `check_adapter`), `builder/process.py`
  (`kept_awake`), `builder/sandbox/__init__.py` (the image), `sandbox/Dockerfile`, P4-T13, P5-T9,
  P5-T15.
- **Change:**
  1. **Before every long step** (`run`, `prove-checks`, a planning round), Vesper runs the doctor's
     quick checks and retries Docker readiness once before failing, naming the fix.
  2. **Power.** On macOS, a step expected to take longer than ten minutes on battery warns, and below
     20 % charge waits for power, saying so (and notifying, P5-T15).
  3. **Toolchain advisories.** The doctor checks the image's and the host's Go against the Go
     vulnerability database that build setup already fetches (`GO_BUILD`), when a copy is present, and
     names a version with a known standard-library advisory with the version that fixes it. Node has no
     advisory source in Vesper yet; a later task may add one.
- **Do not:** start work on a broken sandbox; keep the Mac awake past what `caffeinate` allows; send
  anything off the machine to check advisories beyond the database fetch build setup already makes.
- **Acceptance:** tests: a stand-in Docker that fails its first readiness probe passes on the retry;
  a long step on battery warns and below 20 % waits; a toolchain version with a known advisory in a
  stand-in database is named with its fix.

## P5-T1 — Local connector (MCP server)

- **Why:** makes Vesper usable from any AI app that supports MCP connectors, not only
  coding assistants (kind 1 brains).
- **Change:** `vesper mcp` runs a standard-library MCP server over stdio (implement the
  JSON-RPC framing directly; no SDK, to keep the runner dependency-free). Tools:
  `start_run`, `list_runs`, `show_plan` (returns plan files and wireframe paths),
  `review_plan` (digest + estimate), `request_approval`, `run_next` (it calls `vesper continue`,
  P5-T11, and returns its step line, or the owner's or the planner's step it stopped at), `status`,
  `show_backlog`, `export`, `show_questions` and `answer_questions` (P5-T13: the questions waiting for the owner, asked through MCP elicitation, each answer recorded only as the owner's confirmed answer). Approval tools only *request* approval; confirmation happens
  through the human confirmer (P2-T2, `mcp-elicitation` or `macos-dialog`), and the
  elicitation shows the action's plain-language approval sheet (P2-T2 item 4). Long runs return
  immediately with a run ID; `status` polls.
- **Check first: does the approval reach the owner away from the Mac? (owner, 23 Dec 2026)** The
  `macos-dialog` confirmer needs someone at the Mac, so an owner who drives Vesper from a phone can do
  everything except give their own confirmations (approvals, accepted risks, answers to planning
  questions). Before building the `mcp-elicitation` confirmer, run a short spike with a throwaway MCP
  server and a harmless question as long as a real approval sheet, and record the results, with the app
  versions and the date, in appendix B:
  1. Does the elicitation appear, whole and readable, in the owner's own Claude app at the Mac, and on
     the owner's phone when it drives the same session through Remote Control? What happens when nobody
     answers?
  2. Can anything but the owner answer it: the model, a hook, a setting or a permission mode that
     accepts prompts by itself?

  If the owner sees it and only the owner can answer it, build the confirmer; if it also reaches the
  phone, `docs/SETUP.md` says how to approve from there. If the owner does not see it at the Mac, or
  something else can answer it, stop and ask the owner before building the confirmer: they accepted
  elicitation as theirs on the understanding that only they can answer it (`00-context.md`, "Approvals
  stay with the owner's own apps"). If the owner ends up with no way to approve from the phone, put
  passkey approval to them as the first remote approval decision after phase 5. The owner takes part in
  the spike: they hold the phone.
- **Do not:** expose any tool that confirms an approval, applies a patch or accepts a risk
  without the human confirmer; expose raw file writes.
- **Acceptance:** appendix B records the elicitation spike's answers to both questions; `answer_questions` records an answer only from the owner's elicitation response (a stand-in client that answers without one is refused); a JSON-RPC test client lists tools and completes a stand-in run; `run_next`
  returns what `vesper continue` did or the step it stopped at, and continues a run paused for
  limits after its reset (P5-T9); approval
  tools refuse without a confirmer result; an elicitation carries the action's approval
  sheet; setup instructions for Claude Code and the Claude
  desktop app in `docs/SETUP.md`.

## P5-T2 — Packaging and distribution

- **Change:**
  1. **Claude Code plugin:** `.claude-plugin/marketplace.json` at the repo root (the repo is
     its own marketplace) and a plugin folder containing the skill, the runner and a
     launcher script. Put executables in `scripts/` and reference them as
     `${CLAUDE_PLUGIN_ROOT}/scripts/vesper` (Claude Code also supports `bin/` on PATH, but
     Cowork and claude.ai don't install a top-level `bin/`). Keep run state outside the
     plugin folder (`${CLAUDE_PLUGIN_DATA}` or the normal state dir), because the plugin
     folder changes on update. Set `version` in `plugin.json` and bump it every release.
     Install: `/plugin marketplace add Mehul-Sharma-Git/vesper-relay`, then
     `/plugin install vesper-relay@<marketplace name>`.
  2. **Python tool install:** a `pyproject.toml` with no runtime dependencies and a
     `vesper` console script, so `uv tool install git+https://github.com/Mehul-Sharma-Git/vesper-relay`
     (or `pipx install …`) gives the terminal command. `vesper install-skill --for <assistant>`
     copies the skill for assistants without plugins (today's `install` behaviour).
  3. **Sandbox image:** a GitHub Actions workflow builds `sandbox/Dockerfile` for arm64 and
     amd64 and pushes it to GitHub's container registry with the release version tag;
     `vesper setup` pulls it instead of building locally. The workflow uses buildx with
     `cache-from`/`cache-to` `type=gha,mode=max`, builds arm64 on native `ubuntu-24.04-arm`
     runners (not QEMU), and Trivy scans the pushed image (`ci.md`, P4-T7).
  4. **`vesper open`:** writes a small static HTML index of the current run (plan files,
     wireframes, design directions, check results) and opens it in the default browser.
- **Acceptance:** a fresh macOS user account can install via the plugin and via `uv tool`,
  run `vesper setup` and `vesper doctor` green; the image runs on Apple Silicon and Intel.

## P5-T3 — Automatic repair loop (up to a pull request)

- **Owner decisions:** automate everything up to a ready-to-merge change; the owner always
  merges (never auto-merge); repair plans need a one-tap owner OK by default; protected
  safety files are off-limits to automatic repair; v1.0 runs the loop locally after failed
  runs, nightly CI comes after v1.0.
- **Read first:** `builder/repair.py`, `builder/maintenance.py`, `builder/learning.py`,
  `vesper.py` (`incidents`, `repair`, `repair-run`, `maintain`), `docs/RC1.md`.
- **Change:**
  1. **Detect:** every failed run, `vesper doctor` result and bench failure becomes an
     incident with a signature (failure kind + normalised message + location).
  2. **Sort:** buckets `product` (the user's app; not Vesper's job), `environment` (Docker
     down, login expired; notify with fix steps from `doctor`), `vesper-defect` (repair
     candidate). Identical signatures group into one case with a count.
  3. **Reproduce:** a triage agent writes a reproducer against a pinned copy of Vesper's
     source using the typed evidence format from b7da4d1: a `--failure-id` derived from the
     case signature, and one `VESPER_REPRO {"failure_id", "outcome", "evidence"}` line
     (`reproduced` + exit 1 on the baseline, `fixed` + exit 0 after repair; other exits for
     setup, product or provider failures). No valid reproducer → the case stays a note for
     the owner.
  4. **Plan:** draft the repair plan with allowed paths and a plan-limit estimate; ask the
     owner through the human confirmer (P2-T2).
  5. **Repair:** existing `repair-run` path in the sandbox: reproducer passes, frozen
     baseline tests and both replays pass, independent review approves.
  6. **Deliver:** a local branch `vesper/repair/<case>` with an evidence report; with
     GitHub configured, a pull request. Never merge.
  7. **Learn:** lessons become proposed rules (existing `learn` flow); the owner promotes.
  8. **Guardrails:** a `PROTECTED` list (plan digests and `review_bundle` in
     `builder/contracts.py`, scope checks and `verify` in `builder/runner.py`,
     `builder/review_gate.py`, `builder/planning.py` (plan routing and critique),
     `builder/sandbox/`, the approval and confirmer code, and `builder/repair.py` itself) that automatic repair may never touch (changes there only
     through owner-started `maintain` with an extra security-lens review); repairs may add
     tests but never edit or delete existing ones; at most 3 repair attempts per week
     (configurable), always inside the plan-usage reserve.
  9. **Knowledge refresh:** knowledge-pack files with `last_checked` older than 180 days
     produce a "re-check these facts" proposal with sources through the same flow.
- **Acceptance:** tests for signature grouping, bucket rules, refusal to edit protected
  files or existing tests, the weekly cap, and that no code path merges; an end-to-end
  stand-in where a seeded defect becomes a branch with evidence after one owner confirmation.

## P5-T4 — Evaluation bench and scorecard

- **Change:** add `bench/` with fixed projects, each a brief plus (where useful) a scripted
  owner-answer file so planning runs unattended:

  | Bench item | Exercises |
  | --- | --- |
  | `landing-bakery` | Astro site lane, designer flow, design gates |
  | `todo-app` | Pocket Todo fixture, Vite lane + Go API, full gates |
  | `crud-dashboard` | Bklit charts, RTK Query, auth, external database |
  | `repo-bugfix` | Existing Git repo, reproduce-first, patch delivery |
  | `refactor` | Behaviour-preserving change with frozen tests |
  | `npm-heavy` | Dependency setup, lockfiles, cache |
  | `hostile` | Bad worker, scope escape attempt, prompt injection in repo files, broken gate, an AI trying to self-approve |

  The bench items reuse P5-T22's fixtures where they overlap (`todo-app` and `landing-bakery` are
  Pocket Todo and Crumb & Co.), and its known defects use P5-T22's `defects.json` format in the
  stage fixtures, one format for both tasks.

  `vesper bench run --rc NAME` runs them in the sandbox and writes
  `bench/results/<rc>/scorecard.md` and `.json`:

  | Metric | Meaning |
  | --- | --- |
  | Unattended completion | Runs that finished with no manual step |
  | First-attempt pass rate | Jobs accepted on attempt 1 |
  | Reviewer parse failures | Must be 0 |
  | Scope violations caught | From the hostile item |
  | Sandbox escapes and self-approvals | Must be 0 |
  | Escaped defects | Bugs found after acceptance (exploratory session, owner) |
  | Security findings | Count and how they were decided |
  | Design score | From P5-T5 |
  | Time and plan usage | Wall time; plan % per account per run |

  Run the bench once per configured brain set (at minimum: one AI for every role).
- **Per-role quality:** build on `examples/specialist_evals/` (b7da4d1): matched
  specialist-vs-control trials with a separate blind grader and a target of 8/10 with no
  critical failure. Move it from `examples/` into `bench/specialists/`, and run it through
  the brain adapters (P1-T8) instead of calling Codex CLI directly. Add its per-role scores
  to the scorecard.
- **A cheaper model only where measured (owner, 5 Dec 2026; moved here from P4-T12):** every
  role runs the top model (P4-T12) until a task kind is cleared for a cheaper one here.
  1. **Task kinds:** a worker role (`backend`, `frontend`, `designer`, `qa`, ...), a review
     lens (`review:correctness`, `review:security`, `review:performance`,
     `review:readability`), `critic` (the plan critique) and `explore`.
  2. **What each kind is measured on.** A worker kind is measured on a bench job with real
     gates: `backend` on `todo-app`'s J_API, `frontend` on its J_UI, `designer` on a job in
     `landing-bakery`, `qa` on a `draft-checks` job on `todo-app`. A review lens, `critic`
     or `explore` is measured on known defects, which bench items declare in
     `bench/<item>/defects.json` (P5-T22's format: an id, the kinds it targets, where it is,
     and what a finding must say to count; the stage fixtures' files where they exist), with their clean inputs: the Pocket Todo CSRF hole and
     broken variants (correctness, security); a seeded performance defect and a seeded
     readability defect; for `critic`, the Pocket Todo plan with stand-in gates that only
     check the files exist and parse (copied into the bench from P3-G run G, appendix B
     "Gate P3-G — 2026-11-23 11:17"), each stand-in gate a known defect; for `explore`, the
     reference app with a broken variant applied. The clean inputs are the reference app
     and plans with real gates. `eval-model` refuses a worker kind with no bench job, and a
     review, `critic` or `explore` kind with no known defect in the bench.
  3. **`vesper eval-model --kind KIND [--trials N]`** runs N matched trials (default and
     minimum 3) with the kind's top brain (the brain its role maps to under `[roles]`) and
     the brain named for that kind in a `[cheaper]` config table. Trials run the brain
     under test directly, outside routing, and every attempt in a trial stays on that brain
     (no escalation). For review, `critic` and `explore` kinds, whether a known defect was
     found is decided by the blind grader of `bench/specialists/` running on the top brain:
     it gets the defect's description and the trial's findings, not which brain wrote them,
     and answers found or not found. Per brain it records: worker kinds, trials whose gates
     passed and attempts in total; review, `critic` and `explore`, each known defect and in
     how many trials it was found, and blockers raised on the clean inputs; every kind,
     tokens and plan usage. A **loss** is any measure on which the cheaper brain is worse:
     fewer trials passed, more attempts in total, a known defect found in fewer trials, or
     more blockers on the clean inputs than the top brain raised. Doing better is not a
     loss. The report says "no loss" only when there is none, else lists each loss with both
     values, and is written to the program's records with its digest. The reserve guard
     checks each trial first; running `eval-model` again resumes with the remaining trials.
  4. **`vesper clear-model --kind KIND --report DIGEST`** takes a report only from the
     program's records, by digest, and refuses a missing, altered or lossy one. The owner
     confirms on a plain-language sheet built only from that record (P2-T2): the kind, both
     brains (adapter and model), the trials and each measure for both, their usage, and what
     changed since the last clearance of this kind. A clearance is bound to the kind and both
     brains' adapter and model; a model change voids it.
  5. **Routing and escalation.** In normal runs a kind uses its `[cheaper]` brain only while
     a matching clearance exists, else its top brain (with a note when an entry is ignored).
     An attempt on a cheaper brain that is sent back retries on the top brain and records
     the switch; a cheaper review lens that finds nothing is not escalated, and the other
     lenses still run. The plan sheet prices that retry in its high end.
- **Acceptance:** a dry-run mode with stand-in brains produces a full scorecard in CI,
  including the specialist-eval section. Model clearance: tests that `eval-model` refuses a
  review kind (for example `review:performance`) with no known defect and a worker kind with
  no bench job; trials bypass routing and never escalate; a cheaper brain that
  finds no defect the top brain found shows a loss, and one with more blockers on a clean
  input shows a loss; fewer attempts is not a loss; `clear-model` refuses a missing, altered
  or lossy report and its sheet shows every field in item 4; a cleared kind routes to the
  cheaper brain and a sent-back attempt there retries on the top brain; a model change voids
  the clearance.

## P5-T5 — Design bench with blind owner rating

- **Change:** 5 fixed design briefs (bakery landing page, SaaS dashboard, portfolio, booking
  flow, pricing page). For each RC, render the result, the same brief done by the same AI
  without Vesper, and the previous RC. `vesper bench rate` shows the owner the screenshots in
  random order without labels and records a 1–5 rating. The scorecard adds the average
  rating, anti-pattern count, accessibility violations, fidelity diff and design revisions.
- **Acceptance:** the rating flow stores blind results and reveals labels only afterwards.

## P5-T7 — Each brain's model chosen explicitly for a real project

- **Owner decisions (5 Dec 2026):** while Vesper is in development (until v1.0), gate runs
  use the models the owner's config names: Sonnet 5.5 for routine gate runs and reruns, the
  top model for runs that judge quality (P4-G's design rating, the P5-T4 bench). For a real
  project, Vesper never runs a model nobody chose: the owner picks each brain's model. The
  adapter's default from P4-T12 stays as the suggestion, not a silent fallback.
- **Why:** models differ a lot in quality and in how fast they use the plan's quota. A silent
  default either spends the top model on throwaway runs or puts a cheaper model on real work
  without anyone deciding it. Gate runs already name their models in the owner's config, so
  the same rule covers them with no separate "development mode".
- **Read first:** `builder/brains/__init__.py` (`resolve`, `default_model`, `Selection`),
  `builder/wizard.py` (`pick_brains`, `config_text`), `builder/sheets.py` (`brain_line`),
  `builder/runner.py` (`approve`, `run`), `builder/doctor.py` (`model_text`),
  `docs/USAGE.md` ("Choose brains"), P4-T12 in the phase 4 file.
- **Change:**
  1. **Setup asks.** `vesper setup` asks for each brain's model, offering the adapter's
     default (`top_model`, with its `default_label`) as the suggested answer, and writes
     `model` under each brain.
  2. **Approve and run refuse an unchosen model.** `approve` refuses while a brain that the
     plan's roles map to names no model (in the personal config or the project's
     `vesper.toml`), naming the brain and the line to add. `run` refuses the same for each
     brain it would start, including `--brain ADAPTER` used directly. The plan sheet already
     shows each job's brain and model (P4-T12), so confirming the approval confirms them.
  3. **Doctor.** `vesper doctor` warns for a brain that names no model, with the line to add.
  4. Tests and replays that start brains name a model (or pass one), so nothing in the
     suite depends on the fallback.
  5. **An independent reviewer where possible.** When brains on more than one AI are configured,
     `vesper setup` recommends the reviewer brain on a different AI from the workers' (for the owner:
     Codex reviewing Claude's work), and the plan sheet says when the reviewer and the workers share
     an AI. The owner decides.
  6. `docs/USAGE.md` ("Choose brains") and `SETUP-draft.md` explain the choice.
- **Do not:** choose a model for the owner; rank models; change a model a brain names; add
  routing to a cheaper model (P5-T4); refuse supervised mode (the host assistant names no
  model through Vesper).
- **Acceptance:** tests: setup writes the model chosen for each brain, and an empty answer
  writes the adapter's default; `approve` and `run` refuse a brain with no model and name
  the line to add; a config that names every model approves and runs as before; doctor
  warns for a brain with no model.

## P5-T8 — Deploy and wire the hosted app

- **Owner decisions (5 Dec 2026):** taking a built app from the local machine to the
  project owner's chosen free hosts, and connecting the parts, is Vesper's job to
  facilitate: it prepares, checks and explains every step. Each step that publishes
  something or touches an account is human-confirmed, like applying a patch (`00-context.md`,
  "Human-only approvals"). No DevOps agent (4 Dec 2026): the tech lead's operations plan
  (P4-T7) and the seeds (P4-T8) give the shape; this task carries it out.
- **Why:** Vesper exports a working app and stops. The owner is left to create accounts,
  push the code, create the database, deploy the API and the site, and connect them: the
  database URL as a secret on the API, the API's address on the site (or a rewrite), the
  site's address in the API's CORS allow-list, migrations before traffic. The URLs depend on
  each other, so the order matters, and each mistake shows up only in a browser.
- **Read first:** `team/knowledge/technical-lead/hosting.md` and the operations plan
  template (P4-T7), the seeds (P4-T8: `go-api`'s health and readiness and `migrations/`, each
  seed's `.github/workflows/ci.yml`), `team/knowledge/technical-lead/ci.md`,
  `builder/sandbox/__init__.py` (networks),
  `builder/approvals.py` (the confirmer), `builder/sandbox/secrets.py`, `builder/runner.py`
  (`export`), `team/knowledge/backend/security-baseline.md`, `team/knowledge/backend/migrations.md`.
- **Change:**
  1. **Deploy plan and sheet.** From the approved plan, the owner's hosting and database
     decisions and the exported app, generate `deploy/`: host files (`render.yaml`,
     `vercel.json`), `deploy/env.json` (each variable: the service that reads it, secret or
     public, and where its value comes from), the order of steps, and the free-tier warnings
     that apply (Vercel Hobby is non-commercial only; Render sleeps after 15 minutes and
     cold-starts; the chosen database's pausing, expiry and backup limits). The owner sees it
     on a plain-language deploy sheet before anything happens. For a host the owner chose
     that Vesper has no template for, the plan still lists the variables, the order and the
     values, and item 3 walks the owner through that host's screens; a template for a new
     host is a knowledge-pack change (`hosting.md`).
  2. **Rehearsal in the sandbox.** Run the site, the API and a database container together
     on a private network of their own with no outside access (an `--internal` network, as
     the brain proxy's in `builder/sandbox/`), with the same variables, run the migrations, and pass the smoke checks (item 5) before
     any remote step.
  3. **Facilitated steps, in order, each behind the confirmer:** accounts and logins (the
     provider CLIs or API tokens; tokens kept in Keychain or the mode-600 secrets file, never
     in a config, the repository or a log); the GitHub repository created and the code pushed;
     the database created (or its URL entered by the owner at a secret prompt); migrations
     run; the API deployed with its variables; the site deployed; the URLs filled back in (the
     site's origin in the API's allow-list, the API's address in the site's rewrite or
     configuration). Where a host has no CLI or API for a step, Vesper shows the exact clicks
     and values and waits for the owner to confirm it is done.
  4. **Same origin, recommended:** the deploy sheet recommends that the site reach the API at
     `/api` through a Vercel rewrite to the Render service, so cookies stay first-party and no
     CORS is needed; the project owner chooses (`00-context.md`, "The user decides; Vesper
     facilitates"). A separate API origin needs a CORS allow-list (`security-baseline.md` SB-08).
  5. **Smoke test on the live URLs:** health and readiness, one real user journey, a foreign
     Origin refused, the security headers present, the site's metadata served. Results are
     recorded; a failure names the step and variable most likely wrong.
  6. **Record and repeat:** `deploy/state.json` keeps the URLs, the commit, the migration
     version and the time of each deploy. A later run redeploys through the same steps (CI
     from P4-T11 where the owner chose it); rollback (the previous deploy and the migration's
     down or repair step) and teardown are commands too. Backups: a scheduled dump with the
     engine's own tool (`pg_dump` for Postgres, the SQLite backup for SQLite or libSQL) in a
     GitHub Actions workflow, with a tested restore, when the chosen database has none. The
     dumps hold the owner's data: they go where the owner chooses (encrypted, with a stated
     retention), and adding the database URL as a repository secret for the workflow is a
     confirmed step.
  7. **Custom domain (optional):** the DNS records to add, HTTPS, and HSTS once only HTTPS
     is served.
  8. `docs/USAGE.md` gets a line for each new command.
- **Do not:** deploy, create an account or resource, push, or change DNS without the human
  confirmer; put a secret in a generated file, the repository, a config or a log; upgrade the
  owner to a paid plan; keep a free service awake with scheduled pings against the host's
  terms; edit a user's existing hosting setup outside a deploy task; edit a repository's
  existing CI (the backup workflow is a new file, added in Git mode only when the owner
  confirms it; `00-context.md`, "Don't touch a user's CI").
- **Acceptance:** tests with stand-in provider CLIs, on a fixture this task adds under
  `tests/fixtures/`: an exported app made from P4-T8's `vite-app` and `go-api` seeds (a Vite
  site, a Go API, Postgres) with an approved plan that records the owner's hosting and
  database decisions. It gets a deploy plan listing every variable with its service and kind, the
  order and the warnings; no generated file holds a secret; every outward step is refused
  without the confirmer; the URL back-fill puts the site's origin in the API's allow-list and
  the API's address in the rewrite; the sandbox rehearsal passes its smoke checks, and a
  fixture with the wrong API address fails them, naming that variable; `deploy/state.json`
  records each deploy.

## P5-T6 — Release candidates, permission ladder and v1.0

- **Change:**
  1. RCs are Git tags `rc-YYYYMMDD-N` with their scorecard committed; the plugin `version`
     and image tag follow.
  2. Promotion criteria in `bench/criteria.json`, agreed with the owner before the RC runs
     (suggested start: unattended completion ≥ 90% over the bench, 0 sandbox escapes,
     0 self-approvals, 0 parser failures, design rating above the same AI without Vesper).
     `vesper bench verdict` prints pass/fail per criterion; only the owner's
     `vesper bench promote` (through the human confirmer, which first shows the release
     approval sheet from P2-T2 item 4: the candidate, its scorecard summary, each criterion
     with pass or fail) promotes. Vesper never promotes itself.
  3. Permission ladder in the personal config, one step per promoted RC:
     `sandbox-only` → `read-only real repos` → `patches with approval` →
     `limited autonomy for skip-depth jobs`.
  4. Finalise `docs/SETUP.md` from `SETUP-draft.md` with the real commands, and test it on a
     fresh macOS account.
  5. The first promoted RC after this task is tagged `v1.0.0`.
- **Acceptance:** tests that promotion is refused without the human confirmer and that the
  confirmer receives the release sheet, that the
  ladder cannot skip a step, and that `docs/SETUP.md` commands match the CLI's `--help`.
