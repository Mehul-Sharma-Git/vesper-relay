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

---

## P5-T1 — Local connector (MCP server)

- **Why:** makes Vesper usable from any AI app that supports MCP connectors, not only
  coding assistants (kind 1 brains).
- **Change:** `vesper mcp` runs a standard-library MCP server over stdio (implement the
  JSON-RPC framing directly; no SDK, to keep the runner dependency-free). Tools:
  `start_run`, `list_runs`, `show_plan` (returns plan files and wireframe paths),
  `review_plan` (digest + estimate), `request_approval`, `run_next`, `status`,
  `show_backlog`, `export`. Approval tools only *request* approval; confirmation happens
  through the human confirmer (P2-T2, `mcp-elicitation` or `macos-dialog`), and the
  elicitation shows the action's plain-language approval sheet (P2-T2 item 4). Long runs return
  immediately with a run ID; `status` polls.
- **Do not:** expose any tool that confirms an approval, applies a patch or accepts a risk
  without the human confirmer; expose raw file writes.
- **Acceptance:** a JSON-RPC test client lists tools and completes a stand-in run; approval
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
     `bench/<item>/defects.json` (an id, the kinds it targets, where it is, and what a
     finding must say to count), with their clean inputs: the Pocket Todo CSRF hole and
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
  5. `docs/USAGE.md` ("Choose brains") and `SETUP-draft.md` explain the choice.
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
