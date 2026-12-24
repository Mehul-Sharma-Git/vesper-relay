# Using Vesper Relay

Vesper Relay is a separate Git repository you install once. It runs locally
alongside your website, and your website stays in its own repository. Each run
has its own directory for the plan, approved checks, work copies, and evidence.

## For a person

1. Clone the Vesper Relay repository and keep the checkout on your machine.
   Run the installer from that checkout.

   ```sh
   python3 -B vesper.py install --for both
   ```

   This requires Python 3.11 or later on macOS or Linux. Existing-project
   workflows also need Git. Use `--for codex` or `--for claude` to install
   only one entry point. If you move the checkout, rerun the installer.

2. Open your **website's** checkout in VS Code. Start a local Codex or Claude
   Code session from that workspace. Use `$vesper-relay` in Codex or
   `/vesper-relay` in Claude Code and describe the outcome you want.

   > Fix the orders page. After a failed save the button keeps spinning.
   > Reproduce the failure, show me the proposed scope, then verify the fix.

   For a new site, start from the folder you want to work from and describe
   the site. Vesper keeps that build separate until you export it.

3. Review what the assistant proposes. For a bug, expect the observed failure,
   expected behavior, file scope, and a regression check. For a new site,
   expect a wider planning conversation and the product and design decisions
   needed to approve the build.
4. Approve the plan digest once the scope and checks look right. A specialist
   implements each job in a disposable copy. An independent reviewer inspects
   the tested candidate before the runner accepts it. Review the delivered Git
   diff and its digest before approving application to your checkout. New sites
   can be exported to a new directory.

Vesper uses committed HEAD as the baseline for an existing repository. It can
preserve unrelated local edits, but those edits are absent from the baseline
used to run the checks. If an uncommitted edit is required for the work,
include it in the baseline first. Commit and push from the website repo after
reviewing the applied change, using your normal Git workflow.

## For an AI client

### What is included

| Component | Where it comes from | What it does |
|---|---|---|
| Vesper entry skill | `integrations/vesper-relay/SKILL.md` | Selects the workflow, guides approvals, and calls the CLI |
| Workflow and planner guides | [WORKFLOWS.md](WORKFLOWS.md) and [PLANNER.md](PLANNER.md) | Describe the planning packet, role responsibilities, and evidence |
| Runner and Git bridge | `vesper.py`, `build_local.py`, and `builder/` | Execute scoped jobs, run checks, recover, and produce the reviewable patch |
| Specialist roles and skills | `team/roles/` and `team/skills/` | Supplies domain playbooks, role boundaries, handoffs, and review criteria |

The installer copies the **same included skill** to Codex's
`~/.agents/skills/vesper-relay/` and Claude Code's personal skills directory
(`~/.claude/skills/vesper-relay/` by default). It also creates
`~/.local/bin/vesper`. People do not need to write or download extra skills
to start. Open a new assistant session if the installed entry point is absent.

The installer gives you one entry skill. The CLI supplies specialized role and
skill context as each job needs it. Provider mode starts separate processes for
writers and reviewers. Supervised mode can use the editor assistant for writing
and a separate session for review. See [the RC1 guide](RC1.md) for the role map,
the visual planning gate, and the source repair workflow.

Clients that can use a terminal can follow the same workflow by reading the
bundled skill and invoking the CLI, even if they use a different skill format.
Use `~/.local/bin/vesper` if `vesper` is not on PATH.

### Run the workflow

- **Intake.** Run `vesper start --mode bug --idea "Describe the problem"` from the
  target checkout, or select `build`, `feature`, `design`, `frontend`, or
  `backend` as appropriate. Read the returned guide and keep the returned
  project path. Use `vesper runs --repo .` to find an earlier run.
- **Starter seeds.** `vesper start --mode build --seed NAME --idea "..."` starts a new project
  from a working starter in `seeds/`: `vite-app` (Vite, React, TypeScript strict, Tailwind v4,
  shadcn/ui themed from `tokens.json`, Redux Toolkit and RTK Query, React Router, React Hook
  Form and Zod, Vitest, Playwright, Storybook), `astro-site` (Astro with React islands,
  Tailwind v4, shadcn/ui and Motion) or `go-api` (`net/http`, `slog`, health and readiness,
  `api/openapi.yaml`, `migrations/`, the six Go quality gates as Make targets). The seed's
  files land in the run's `seed/`, and the draft `plan/contract.json` gets the seed's `build`
  step and its command gates, which pass on the seed as shipped, in the sandbox; assign them to
  jobs. Each seed's `.github/workflows/ci.yml` runs the same gate commands, plus Trivy on its
  lockfiles. `--seed` is for build runs only. The seed's choices (framework, state, styling and
  so on, each with its packages; `"decisions"` in `seeds/<name>.json`) are proposals: `start`
  drafts them as open decisions in `plan/planning.json`, and the owner accepts or changes each.
- **Plan.** Read the committed seed when applicable. Fill in the planning
  packet and independent checks. Run `vesper --project PATH review` to print the
  plain-language approval sheet (`review --json` gives the raw bundle for tools). Run
  `vesper --project PATH approve --digest DIGEST` only after authorization; the owner
  then confirms it (see Approvals).
- **Every material choice is the owner's (P4-T14).** The planner puts the stack (Go first), the
  framework, the Go API style and the library for each capability the project needs
  (`team/knowledge/technical-lead/capabilities.md`) to the owner as one recommended set, which the
  owner accepts in one answer or changes line by line; the plan sheet shows each line with its
  alternatives. A library decision lists the packages it approves (`"packages"` in its
  `plan/planning.json` `decisions` entry). Before build setup and the gates, every candidate's
  `package.json`, `pnpm-workspace.yaml`, `.npmrc`, `.yarnrc.yml`, `go.mod` and `go.work` are read,
  and a direct dependency, alias, override, catalog entry, `replace` or registry no accepted
  decision approves sends the candidate back (failure kind `dependencies`); in Git mode only what
  the candidate adds counts. Gates and setup run with `GOTOOLCHAIN=local`. Workers have no
  network, so before each worker attempt in a sandbox Vesper (no AI) prepares its dependencies in
  the worker's copy with `dependencies` jobs that reach only the package registries (the public npm
  registry and any a decision names, the Go module proxy and checksum database): for a pnpm build
  whose copy has `pnpm-lock.yaml` and ignores `node_modules`, a job that owns `package.json` and the
  lockfile has what the dependency check refuses as a plain direct dependency removed and the
  approved packages of the decisions it depends on added, then installs; any other job installs
  from the lockfile; the copy's Go modules and the approved Go modules of its decisions are fetched
  into the run's module cache, which the worker reads offline as its module proxy. A copy the check
  refuses for anything more than a direct package is not read with network. A failed step is a
  warning, never the end of the attempt: the worker starts and is told what failed, and the gates'
  build setup decides as before. The attempt's `dependencies` lists each command and its log. The
  worker's pnpm runs offline and never re-checks the lockfile before `pnpm run` (P4-G finding 95: once a
  worker edited `package.json`, every `pnpm run` waited minutes on a registry it cannot reach), so an
  install fails at once (for every worker, even one whose install Vesper skipped), and the worker's
  prompt says so, naming a skipped install (npm's own settings stay as they were, so npx
  still fetches a worker's MCP server).
- **QA owns the checks.** Before approval, `vesper --project PATH draft-checks --brain NAME`
  runs QA as a writer over a copy of `plan/` and `checks/` (the seed is read-only): it writes
  every acceptance check, `checks/test-strategy.md` and a broken variant per check. What it
  changed reaches the run like any plan change, so `review` shows it and the critique and
  proof run again. With `--known-good PATH` (a known-good solution outside the run) QA sees that
  tree read-only and writes its variants against it, for `prove-checks --against PATH`. QA is told
  the plan's depth as `review` derives it (every new build is `full`), and `--task "..."` gives it
  your note for the round (the planner's notes to QA, say). A change QA makes to `seed/`, to the
  known-good tree or beside `plan/` and `checks/` is refused: it is not copied, the result's
  `refused` names it, and what QA wrote there is kept in `.builder/rounds/refused/` for you; the
  rest of the round is copied as usual. Each
  check may have `checks/_broken/<CHECK_ID>/` (`change.patch` in Git's diff format, or `files/`
  replacements, plus `note.md`). `vesper --project PATH prove-checks
  [--against DIR]` runs each such check on a copy of the seed (or of a known-good tree such as
  a fixture solution) and on the same copy broken: `proven` passes then fails;
  `passes_broken` and `unusable` refuse approval; `fails_on_base` and `missing` are reported
  per check. It exits 1 when the proof does not pass. At `focused` and `full` depth `approve`
  needs a passing proof of the exact plan and stores it in the approval. A check with
  `"blocking": false` (a mutation score) records its result and never rejects a job; no
  requirement may rest on one.
- **Tech lead: templates, decision records, spikes.** At `full` depth the architecture artifact
  named in `plan/planning.json` holds `## Options memo` (back-of-envelope numbers for users,
  requests, storage and hosting fit, then the approaches) and `## Components` (cache, queue, CDN,
  realtime, search, storage: now, later with its trigger, or no); `review` refuses it otherwise.
  The templates are in `team/knowledge/technical-lead/`. Decision records go in
  `plan/adr/NNNN-short-title.md` (`# ADR-NNNN: title`, a `Status:` line, `## Context`,
  `## Options`, `## Decision`, `## Consequences`); a number already in `seed/docs/adr/` is
  refused, and `Supersedes: ADR-NNNN` must name a record that exists. `export` writes them to
  `docs/adr/` of the app, and a Git run's reviewed patch adds them under `docs/adr/`. When the
  plan's storage component or stack keeps data on local disk, `review` and the plan sheet show
  the hosting pack's warning (free hosts lose it on restart; `hosting.md`).
  `vesper --project PATH spike --question "..." [--brain NAME] [--timeout SECONDS]` runs a
  time-boxed throwaway prototype as the tech lead, in a copy of `plan/` and `seed/`: you confirm
  its plan-limit estimate on a sheet first (see Approvals; the reserve guard does not run for a
  spike, so weigh the estimate against your reserve before you confirm), only `report/spike.md` is
  kept (under `.builder/spikes/<id>/`), and the prototype is never promoted.
- **Execute.** Run `vesper --project PATH prepare`, read the returned job brief,
  and edit only its work copy within the assigned scope. Run
  `vesper --project PATH submit ATTEMPT_ID` to run the approved checks, then
  `review-candidate` with a reviewer brain (`--brain NAME`) or an attested independent report.
  Repeat for ready jobs. Resume with `status` and the existing run.
- **Exploratory QA session.** Once a frontend job's candidate passes its gates, at `focused`
  and `full` depth, `vesper --project PATH explore --brain NAME` (or `run --explore`, which
  does it before each such review) runs QA over a throwaway copy of the candidate and the
  approved plan. With a sandbox Vesper first installs the candidate's packages in that copy, from
  its lockfiles only (a package registry is all it reaches; QA itself has no network; an install
  that fails is a warning, and QA is told), so QA builds and runs the app with Playwright and tries empty input, very
  long text, emoji, double clicks, the back button, a slow network, two tabs and keyboard
  only. It writes `exploratory.md` (each bug's repro steps) and `exploratory.json`, kept
  under `.builder/attempts/<attempt>/exploratory/<session>/`. Its findings enter the backlog
  with category, severity and probe: an advisory is `noted`; a blocker, or a security or data
  finding, waits for you once the candidate's review finishes (`decide` it as any job finding;
  QA's findings never send the job back without you). The session runs before the review,
  never after it. A bug that matters may come with a proposed gate script and the
  `add-check` command for it, which only the owner runs and confirms. A session that fails
  under `run --explore` is a warning on the attempt, and the review goes on; one that hits its
  time limit after writing a complete report has its findings recorded, with a warning; `run --explore`
  counts each session's QA call against your reserve.
- **Add a check after approval.** `vesper --project PATH add-check --id G_X --script x.py
  --jobs J_X[,J_Y] --reason "..."` (or `--command "go test ./..."` in place of `--script`)
  adds a new gate without a full re-approval. It may only add: a new check ID, a new script
  name, and jobs that are not accepted yet and whose candidate is not awaiting review;
  approved checks are never removed, edited or reassigned. The amendment is kept under
  `.builder/amendments/` with a digest chained to the approval, the owner confirms it on its
  sheet (see Approvals), and the next verification of each assigned job runs the new check
  (the last job to finish runs every gate). `status` lists every amendment.
- **Deliver.** For a Git run, use `review-change` and `patch` to show the final
  diff and digest. Use `apply --digest DIGEST` only after approval. For a new
  site, use `export NEW_DIRECTORY`. Report evidence that passed and any
  behaviors still needing verification.
- **Findings and decisions.** Every finding of a plan critique or a job review has a
  category (correctness, security, data, performance, maintainability, design, other)
  and is kept in `.builder/backlog.json` with an ID (`F1`, `F2`, …); `status` lists the
  backlog and `awaiting_decision`. Reviewers find and explain; you decide. A plan-critique
  blocker, a security or data advisory on a job, and the review blockers of a job whose
  attempts are used up all wait for you (status `awaiting_decision`): run
  `vesper --project PATH decide F3 --fix` to send the plan back, return the job for
  correction (it counts as a retry) or grant one more attempt, or
  `decide F3 --accept-risk --reason "..."` to accept it as a risk, which you confirm on a
  risk sheet (see Approvals). Once every plan blocker is accepted, `approve` can proceed and
  the plan sheet lists each acceptance; security and data advisories from the critique are
  listed under the risks you accept by approving. A run never reaches `complete` while a
  finding still waits for you. `decide F3 --dismiss --reason "..."` dismisses a job-review
  finding as not a defect (you confirm it on the same kind of sheet); the candidate goes on as
  with an accepted risk, and the reviewer's calibration counts it as a false alarm.
- **Job reviews.** A review blocker needs a `repro` (the input or steps and the observed
  result); a blocker without one becomes a suspected advisory that waits for your decision.
  Each finding has a `confidence` (high, medium, low). With a sandbox the reviewer may run
  commands in its read-only copy and write a failing test under `/tmp` to prove a finding. At
  `full` depth a launched review is four lens reviews (correctness, security, performance,
  readability), each with its passages from the reviewer knowledge pack, merged into one:
  every finding once (same path, category and recommendation), the strongest severity kept,
  `request_changes` while a blocker remains. The correctness review (the whole review below
  `full` depth) goes through each changed source file and quotes the code that keeps each promise
  its comments, its types or the plan make; a warning on the attempt names each file it did not
  account for, and changes no verdict. A job whose diff passes 400 changed lines gets a
  note in its review packet and in `status` (`size_notes`) suggesting smaller jobs; it is
  never refused. Each finding's outcome goes to `.builder/calibration.jsonl`: `unknown`,
  `confirmed` (the job came back and the fix changed that path) or `dismissed`.
- **Approvals.** Approving a plan, applying a patch, committing a repair,
  attesting that a report came from an independent reviewer, adding a check after
  approval, accepting a risk and running a spike are human-only. Each
  shows a plain-language sheet (what is delivered or changed, each promise and its
  gate, what each job may change, the critique or review verdict, what changed since
  the last confirmation, and the short digest) and runs only after a person confirms.
  `[approvals] confirmer` in the personal config chooses how: `tty` (default) prints
  the sheet in a terminal and asks you to type back a short code, and refuses when
  standard input is not a terminal, so an assistant's tool call cannot confirm;
  `macos-dialog` shows a short form in a native dialog with a "Show full sheet"
  button. An assistant runs the command and asks you to confirm. Both make approval
  a deliberate human act; neither is authentication against software that controls
  your machine. `VESPER_TEST_CONFIRMER` names a test-only stand-in for automated
  tests; `vesper doctor` warns whenever it is set.
- **Plan usage.** Every AI call Vesper starts is logged in
  `~/.local/state/vesper-relay/usage.jsonl` (run, job, role, brain, model, start, end,
  and tokens when the AI reports them). The model is the one the brain names, else the
  one the AI reports (Claude Code does; for a call that used a helper model too, the one
  with more tokens). Estimates count tokens weighted: a cache read counts a tenth, every
  other token in full; the ledger keeps the raw counts. Estimates are in % of your plan's session and
  weekly limits and wall time, never dollars. Vendors don't publish exact plan numbers,
  so Vesper learns from your runs. Log what your plan shows with
  `vesper usage record --account claude --session 42 --week 13` (accounts:
  `claude`, `chatgpt`, `gemini`), and mark the readings that bracket Vesper's own
  work: `--before PATH` right before each `review-plan` or `run` on that run, and
  `--after PATH` right after it, with your assistant otherwise idle, so the readings
  count only Vesper's calls. A run that pauses (for your decision or for limits) gets
  a pair around each part. Take a pair for every account the run uses:
  - Claude: type `/usage` in Claude Code and read the current session and weekly %;
  - ChatGPT (Codex workers or reviewer): type `/status` in Codex and read the 5-hour
    and weekly % used, then `vesper usage record --account chatgpt ...`.

  Only marked pairs calibrate; an unmarked reading, which may include the assistant's
  own use of the same account, never does. `vesper --project PATH estimate` (and the
  plan sheet from `review`) then shows jobs, AI calls, tokens, wall time, session and
  weekly % per account as a low–high band, sessions needed with your reserve
  (`[limits] reserve_percent`), and a confidence level, low until 5 calibrated runs.
  Rates are kept per account and model: a model with fewer than 5 calibrated runs of its
  own is estimated from all the account's runs, with a note that marked readings around
  its runs will calibrate it.
  An account with no marked pair says "uncalibrated" and shows tokens and time only.
  A `schedule` line says the whole plan as five-hour windows and days at your reserve, for
  example "about 6 five-hour windows over 2 to 3 days": the fewer days with windows around the
  clock, the more with two windows a day, and longer when the plan needs more than one week's
  allowance.
  `approve` keeps the estimate the plan was approved on, and
  `vesper --project PATH usage check` compares it, per account and limit, with the
  run's observed rise after approval (the sum of its marked pairs since `approve`;
  pairs around `review-plan` calibrate but are not compared): `inside`, `below` or
  `above` the band, where a rise within one point of the band counts as inside
  because plan readings are whole points. A run approved without a band, or with a
  part of its work not bracketed by marked readings, is `unchecked`. `status` of a
  complete run shows the check once its marked readings exist. Before every attempt of
  a job, a retry included, `run` checks the last reading, the usage since it and one
  attempt (its worker call, its reviews, and its QA session with `--explore`) against
  your reserve. This check sizes each call and rate at the 80th percentile of your
  logged ones (the highest, with fewer than 5; for a model not yet calibrated, the
  account's highest rate); the plan sheet's band stays lowest to highest. If the attempt
  could cross the reserve, `run` stops before it (never during one) with status
  `paused_for_limits` and exit code 3, says when the window should reset, and continues
  with that attempt, from the accepted work, when you run it again. An attempt projected
  above all your reserve leaves on its own, which no wait could bring under, starts while
  the usage so far is below the reserve, with a note that it may reach the limit.
  `run --start-after HH:MM` waits for that local time first. `run --ignore-limits` is your
  override for that run only: the check still runs, but an attempt it would pause starts,
  and the result's `limit_notes` names each limit it would cross, with its projection. It
  may reach the limit partway through; the next `run` without the flag pauses as usual.
  The planning commands are checked the same way before they start: `draft-design`,
  `draft-checks`, `review-plan` (a launched critique), `explore` and `spike` each project their
  one AI call and, past the reserve, start nothing (a critique spends none of its three, a
  spike asks you nothing): the command prints `paused_for_limits` with the guard's numbers and
  exits 3. Run it again after the reset, add `--wait` to sleep until then (all but `spike`, which
  you confirm each time), or pass
  `--ignore-limits` to start it anyway, with the limits it would cross in `limit_notes`.
- **A limit is a pause.** When an AI call reaches the plan's 5-hour or weekly limit itself
  (Claude Code says "You've hit your session limit · resets 3:45pm"), nothing is lost and
  nothing counts against the job. The attempt is not counted, not failed and not reviewed;
  `run` returns `paused_for_limits` with exit code 3, and its `pause` says which limit and
  when it resets. The reset is the time the AI gave, with no zone meaning your local time;
  otherwise it is the time your readings predict, or unknown. The worker's files, its log
  and, in the sandbox, its session folder are kept with the attempt. The hit goes in the
  usage ledger as a reading of 100 % for that limit, so the reserve check counts the window
  as full until that reset. The next `run` resumes the kept call; before the reset it starts
  nothing. In the sandbox it resumes the same session (`--resume`, the same tool flags, a
  short "the limit has reset; continue" prompt) while its transcript is small. Otherwise a
  fresh session gets the kept files, their diff against the attempt's start and the stopped
  session's last words. The gates, scope check, dependency check and independent review then
  run on what it hands off, as for any attempt. A review that reaches the limit gives no
  verdict: the candidate stays pending and the next `run` reviews it. A kept session is
  never resumed if the plan's digest changed: that attempt ends as interrupted and the job
  starts afresh. `run --wait` sleeps until the reset plus two minutes, keeping the Mac awake,
  and continues. With no reset time, it waits for a fresh reading
  (`vesper usage record`, or the status-line hook below). It stops at the first step that needs you (a decision, a blocked
  job, a finished run), names it in `waiting_for_owner` and, on macOS, posts a notification.
  Before approval, `draft-design` and `draft-checks` work the same way: a round that reaches
  a limit or its `--timeout` keeps its workspace in `.builder/rounds/ROLE/`, and the same
  command run again resumes it, unless `plan/` (or `checks/`, `seed/`) changed since; then it
  starts afresh. A `review-plan` stopped on a limit spends none of its three critiques. An
  `explore` or `spike` stopped on one keeps the report written so far. Each of `draft-design`,
  `draft-checks`, `review-plan` and `explore` takes `--wait`. Only Claude Code's limit message
  is recorded so far: a brain on Codex or Gemini CLI fails at a limit as before, and
  `vesper doctor` says so for each brain on it.
- **Usage readings by themselves.** `vesper setup` offers a status-line hook for your Claude
  Code, so the reserve check knows your plan usage without you pasting `/usage`. After each
  answer in an interactive session, Claude Code gives its status line the session and weekly
  percentages and their reset times; the hook adds them to the usage ledger, at most once a
  minute, and reads nothing else. The reserve check then uses the newest reading, the hook's or
  yours from `vesper usage record` (an idle session that redraws old figures adds none), and
  `--wait` wakes at the reset time it gives. A status line you already have is shown to you
  first and kept: the hook runs it and passes its output through. Setup installs the hook only when you say yes, in the settings file of the Claude
  Code config folder in use (`CLAUDE_CONFIG_DIR`, else `~/.claude`), and keeps the file as it was
  beside it as `settings.json.before-vesper`. Install it for the Claude login whose plan Vesper's workers
  use: readings of another login would describe another plan. Its readings never calibrate
  estimates; only marked pairs do. The status line does not run under `claude -p`, so Vesper's
  own calls add no reading; between two readings Vesper counts them from its ledger. To remove
  the hook, delete `statusLine` from that settings file, or put your own command (the last
  argument of the hook's) back. If you move the Vesper checkout, run `vesper setup` again.
- **Continue.** `vesper --project PATH continue` reads the run and does its next safe step, one
  each time: a design or QA round, `review`, `prove-checks`, `review-plan`, `run` (resuming a
  call a limit stopped, with an exploratory session for each frontend candidate at focused and
  full depth), `explore`, `review-candidate` or `export`. It prints one `Did:` line per step, and
  then the next step and whose it is. When the next step is yours (answer the recommended set,
  pick a design direction, approve, decide a finding, grant a retry, apply a patch, say where to
  export) or the planner's, which your assistant does (write the plan after `start`, revise it,
  write the note for a design round), it does nothing, prints the commands and stops. It never
  approves, decides or picks for you. When a critique blocks the plan it names both ways on: the
  planner revises the plan, or you decide a blocker with `decide F_ID --fix` or `--accept-risk`.
  Its `run` always adds the exploratory sessions, which the plan's estimate leaves out, and after a
  job you built by hand it gives the next one to your configured brain.
  Run it as often as you like: a step is not done twice for the same plan or candidate, and a round
  whose files Vesper's checks refuse is resumed once before it is the planner's. A new site is exported only to the folder you give with `--to DIR`. `--wait` sleeps out a plan limit and
  finishes the step, then posts a notification when the next step is yours; without it a limit
  ends the command with exit code 3. `--ignore-limits`, the brain, sandbox and review-limit options
  work as on the commands it runs, a `Limit:` line names each plan limit a step may cross, and
  `--json` prints the result for tools.
- **Learn.** Verified Vesper runs record typed local signals automatically.
  Use `vesper learn` to see proposals and each review lens's precision
  (`reviewer_precision`: confirmed ÷ (confirmed + dismissed) over your runs), and
  `vesper --project PATH incidents` to
  triage failures. Use `vesper repair` for a confirmed Vesper source defect and
  `vesper maintain` for other planned changes to Vesper.

- **Set up and check.** `vesper setup` walks a new machine through everything
  automatic runs need: it lists the AI CLIs it finds, asks which one works and which
  reviews (one is enough), checks Docker, Colima or Podman and offers to install or
  start it, builds the sandbox image, stores each brain's sandbox login in the macOS
  Keychain or `~/.config/vesper/secrets.env` (mode 600), asks for the plan-usage
  reserve, writes `~/.config/vesper/config.toml` (keeping any old one as
  `config.toml.bak`) and runs `vesper doctor`. `vesper doctor` checks Python, the
  config, the sandbox engine, the image and its architecture, whether the engine can
  see the run folder, and for each configured brain its CLI, whether `--help` still
  lists every flag Vesper uses, its sandbox login and a tiny dry call (`--no-call`
  skips it; `--json` for scripts). Every failure prints its fix. The installed `vesper`
  command finds a Python 3.11+ on its own (`bin/vesper`), so no virtual environment is
  needed; if there is none, `vesper setup` offers to install one with Homebrew or uv.
- **Configure.** Personal settings (brains, roles, sandbox, limits) live in
  `~/.config/vesper/config.toml` (or `--config PATH` / `VESPER_CONFIG`); project
  settings (stack, hosting, checks) live in a committed `vesper.toml` in the
  target repository. Run `vesper config show` to print every effective value and
  where it came from (`flag`, `project`, `personal` or `default`); add
  `--repo PATH` for another repository and `--set KEY=VALUE` to preview an
  override. Neither file may hold secrets: keys named like `api_key`, `token`,
  `secret`, `password` or `credential` are refused; use the macOS Keychain or
  `~/.config/vesper/secrets.env` (mode 600).
- **Sandbox.** Brains, gates and reviewers run in a container: `sandbox.backend` in the
  personal config (`docker` by default) or `--sandbox docker|podman|none` on `run`,
  `submit`, `review-candidate`, `consult`, `review-plan`, `explore`, `spike`, `repair-reproduce` and `repair-run`. `vesper sandbox build`
  builds the image from `sandbox/Dockerfile`; `vesper sandbox selftest` (or
  `sh sandbox/selftest.sh`) tries to escape from every operation and passes only when every
  attempt fails. `none` and `--trust-host` run on the host and warn every time; `--launcher
  PATH` keeps a custom launcher. Sandboxed brains log in from the macOS Keychain (service
  `vesper-relay`) or `~/.config/vesper/secrets.env` (mode 600); see START-HERE.md.
- **The designer drafts the design.** A build or design run with a frontend job needs the
  designer's artifacts under `plan/design/` (`brief.json`, `references/`, one
  `directions/<name>/` per direction in `plan/design.json` with `wireframe.html` and rendered
  PNGs, and `mock.html` for the chosen direction (only folders there count as directions), W3C `tokens.json`, `components.json`, `motion.json` and
  `screens/<screen>.html` with `data-region` ids); `review` refuses the plan without them.
  `vesper --project PATH draft-design --brain NAME [--task "the owner picked B"]` runs the
  designer as a writer over a copy of `plan/` (the seed and Vesper's design kit read-only); what
  it changed in `plan/design/` and `plan/design.json` reaches the run as a plan change. A change
  anywhere else (`plan/design.md`, the contract, the seed, the kit) is refused: it is not copied,
  the result's `refused` names it, and what the designer wrote there is kept in
  `.builder/rounds/refused/` for you; the rest of the round is copied. Round 1 (no direction
  drawn yet) is sketches only: each direction's `wireframe.html` from the sketch kit, rendered
  light at 375 and 1280 px, and an `interaction` (its interaction model) in `plan/design.json`,
  a different one for each direction; a hi-fi mock, a dark render or a screen is refused until
  you pick. The round after the pick draws the chosen direction only (its `mock.html`, the
  design system and the screens, light and dark); the other directions keep their sketches. A round
  whose `plan/design.json` names no `chosen` direction is checked as sketches, so you can ask for
  revised sketches before you pick.
  At the end of every round `draft-design` runs the checks `review` runs on these files (round
  1: the sketch round's) and, when they fail, sends the designer the problems to fix in the same
  round (resuming its session in the sandbox), up to two times, before anything is copied. A
  round that still fails copies nothing and is kept in `.builder/rounds/designer/`; the same
  command run again resumes it with the problems.
  `vesper render PATH_OR_URL --out DIR [--widths 375,1280] [--themes light,dark]` writes one
  full-page PNG per width and theme with Playwright inside the sandbox (`--trust-host` uses this
  machine's `python3` and Playwright). The designer renders its mocks with it and, when it
  reviews a build, the frontend candidate, to compare them with `plan/design/screens/`.
- **Components first.** A build or design run with frontend jobs starts with `J_COMPONENTS`, a
  frontend job that builds every component and state in `plan/design/components.json` as
  Storybook stories; every other frontend job must depend on it, directly or through another job,
  and `review` refuses the plan otherwise. The designer reviews its stories before any page job
  starts.
- **Design gates.** For a build or design run with a frontend job, `draft-checks` copies Vesper's design gates
  (`gates/design/`, Playwright and TypeScript) into `checks/design-gates/` with the approved
  screens, motion spec and component inventory, and adds the command gates. Every page job gets
  `DESIGN_TOKENS` (no raw colour or px outside the generated token files), `DESIGN_ANTIPATTERNS`
  (the machine rules in the designer's `anti-patterns.md`, the stock shadcn theme included),
  `DESIGN_A11Y` (axe-core at each width, light and dark), `DESIGN_MOTION` (under reduced motion
  only `motion.json`'s fallbacks run) and `DESIGN_FIDELITY` (each screen within its threshold of
  its mock; it saves the two side by side). `J_COMPONENTS` gets `DESIGN_TOKENS` and
  `DESIGN_STORIES` (Storybook built statically; every component and state has a story, each story
  renders with no axe-core violation, and its screenshots are saved for the designer). QA finishes `checks/design-gates/config.json` and
  writes their broken variants; `gates/design/README.md` describes each gate. A screen whose
  content depends on the time names the instant its mock shows (`clock`), and the browser gates
  fix the page's clock there. Before approval, `prove-checks` runs the anti-pattern rules on the
  approved screens themselves: a screen that fails them blocks approval until the designer
  changes it or the rule is corrected. After the gates
  pass, `run` and `review-candidate --brain` launch the designer, on the brain mapped to
  `roles.designer` (the one `draft-design` uses; the reviewer brain when none is mapped, and
  `--brain`/`--reviewer-brain` choose only the code reviewer once one is), as a
  blocking reviewer with lens `design`: a design blocker returns the job before the code
  reviewer runs, and its advisories join the code review. An attested `--report` covers the
  design area itself.
- **Design deviations.** A frontend worker that departs from the approved design on purpose lists
  it in its final message under `## Design deviations`, one item each. Each becomes a backlog item
  with category `design` (source `design-deviation`), and the designer's review of the candidate
  accepts or blocks it.
- **MCP servers per role.** Every brain call starts with no MCP servers. Inside a sandbox the
  designer gets the shadcn server (shadcn, Kokonut UI, Bklit and React Aria registries) and
  Motion's hosted server; set `[mcp.roles] ROLE = ["name", ...]` in the personal config to
  change a role's list and define others under `[mcp.servers.NAME]` with `command = [...]` or
  `url = "https://..."` and the `hosts` they reach. Reviewers never get servers; on the host and
  through `--launcher` no server starts; Gemini CLI takes none. Start a worker's stdio server with
  `npx`, not `pnpm dlx`: a worker's pnpm runs offline (P4-G finding 95), so `pnpm dlx` cannot fetch.
- **Knowledge packs.** Each role can have a pack of checklists, failure catalogues and
  guides in `team/knowledge/<role>/*.md` (QA, reviewer, designer, backend and technical lead). Every file starts with
  front matter: `title`, `tags`, `last_checked` (a date), `sources` (URLs) and `licence`.
  `vesper kb search --role ROLE "query"` prints the best-matching paragraphs (BM25), each
  with its file and heading (`--limit N`, default 5). A pack is part of its role's revision,
  and approval freezes the whole `team/knowledge/` tree, so a run keeps the exact packs it
  was approved with. A launched worker's brief carries the top 5 passages of its role's pack
  for its job goal; the sandbox mounts the frozen tree read-only at `/knowledge` for workers
  and reviewers, and their prompts say so. The tests warn about any pack file not rechecked
  in 180 days.
- **The approved plan for workers.** Each worker attempt gets its own copy of the approved `plan/`,
  checked against the plan digest and removed when the worker is done, and a sandbox mounts it
  read-only at `/plan`: the worker reads the
  design's screens and renders there and copies what the plan names (fonts, images) into the app
  (P4-G finding 96: the design's fonts were in `plan/design/fonts/`, which only the reviewer saw).
- **Gate evidence.** A gate can save evidence (screenshots, traces) in the folder named
  by `VESPER_ARTIFACTS`. The independent reviewer's copy holds the approved gate scripts
  (`checks/`), each gate's log (`logs/<ID>.log`, the last 256 KB when longer) and what
  each gate saved (`artifacts/<ID>/`, up to 20 MB in all). Any change to that copy is
  refused before the verdict counts. `review.json` lists the code the change touches
  (`touched`: each enclosing function, method or class, or the whole file for top-level
  code and languages Vesper does not parse), and `diff.patch` shows it in full; the
  reviewer sweeps it and reports reachable defects there even when the change did not
  introduce them.
- **Choose brains.** Any supported AI can do every role; one is enough. The
  adapters are `claude-code`, `codex` and `gemini-cli`. Name brains by purpose
  in the personal config (`[brains.strong] use = "claude-code"`, optional `model`
  and `effort` when the adapter accepts them) and map roles to them under
  `[roles]` (`frontend = "strong"`, `reviewer = "reviewer"`). `--brain NAME` on
  `run`, `review-candidate`, `consult`, `review-plan` and `repair-run` names a
  configured brain or an adapter and overrides the roles; `run` and `repair-run`
  also take `--reviewer-brain NAME`. The reviewer defaults to `[roles] reviewer`,
  then to the worker's brain. `--provider claude|codex` and
  `--reviewer-provider` are deprecated aliases kept for one release.
  A brain that names no `model` runs the top model of its AI: `claude-opus-5-5`
  for `claude-code` and `pro` for `gemini-cli`. Quality comes first; quota is
  recoverable, because `run` pauses for limits and resumes after the reset. Codex
  is the exception: it runs `gpt-6.2-sol`, its fast everyday model; name
  `model = "gpt-6.2-astra"` under a Codex brain for its top model. A brain that names a model keeps it. Each attempt records the
  adapter and model that ran, the plan sheet shows each job's brain and model,
  `vesper setup` shows the default, and `vesper doctor`'s dry call checks that the
  CLI accepts the model and says which model each brain runs. Nothing moves to a
  cheaper model on its own.
- **Stage smokes.** `vesper smoke STAGE [--fixture NAME]` runs one stage (`design-round`,
  `qa-draft`, `critique`, or one of the six below) with the configured brain on a throwaway copy of a fixture frozen
  from P4-G (`bench/fixtures/`), and the program says pass or fail with the reason, the calls,
  turns, brain wall time, weighted tokens and plan usage, written to
  `~/.local/state/vesper-relay/smoke/<stage>-<time>.json`. Going over the fixture's budget fails
  it with the numbers; the reserve guard checks first (`--ignore-limits` overrides it for that
  smoke). It asks for your `/usage` readings at its start and end (`--no-readings` skips them),
  so its calls calibrate their model. `vesper smoke --all` prints the estimate, then runs each
  stage once. A smoke never approves, decides or accepts a risk, and it never runs in CI. The
  critique smoke judges quality, so run it on the top model (`--brain` naming an Opus brain).
  The stages after approval, `worker-components`, `worker-frontend`, `worker-backend`, `review`,
  `explore` and `export-ci`, run one job (or one review, exploratory session or export) through
  the runner with the brains your `[roles]` map, as `run` does. Their throwaway run starts from
  your own recorded approval of the fixture (latest: 23 Dec 2026), and only while the fixture's plan,
  checks, seed and frozen roles still give that digest; otherwise the smoke refuses, and the
  fixture needs your fresh approval (`bench/fixtures/README.md`). `export-ci` runs no brain.

Supervised mode uses the current assistant and the local runner. Unattended
mode uses a separately authenticated agent CLI (a brain) and the operator's approved
execution boundary. See [START-HERE.md](../START-HERE.md) for launcher details.
A local checkout can still send context to a hosted model if the operator
chooses one. Follow the user's data-sharing rules.

## Verify an installation

From the Vesper Relay checkout:

```sh
python3 -B -m unittest discover -s tests -v
python3 -B examples/replay_repo_fix.py /tmp/vesper-repo-pilot
python3 -B examples/replay_stockroom.py /tmp/vesper-build-pilot
```

Use a fresh destination for each replay. Both demos use supervised job outputs.
The existing-repo demo also launches a deterministic reviewer fixture.
See [PILOT.md](PILOT.md) for the remaining browser, provider, and planning gaps.
