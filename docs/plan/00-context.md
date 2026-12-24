# 00 — Context

Read this file before every task. It replaces the conversations that produced the plan.

## 1. What Vesper Relay is

Vesper Relay is a local workshop for AI software work. It has two parts.

| Part | What it is | Files |
| --- | --- | --- |
| Instructions | Markdown that AI agents read: the entry skill, roles, skills | `integrations/vesper-relay/SKILL.md`, `team/roles/*.md`, `team/skills/*/SKILL.md` |
| The program (runner) | Python that enforces what instructions cannot: locked plans, work on copies, scope checks, running gates, launching an independent reviewer, records, recovery, Git patches | `vesper.py`, `build_local.py`, `builder/*.py` |

The instructions say how agents should work. The program makes sure they actually did.
That split is Vesper's core value and must be preserved.

`vesper.py install` copies the entry skill into `~/.claude/skills/vesper-relay/` and
`~/.agents/skills/vesper-relay/` and creates `~/.local/bin/vesper`. Nothing runs in the
background: the assistant calls `vesper …` commands, each starts, works and exits.
Run state lives under `~/.local/state/vesper-relay/runs/`.

### Where things live in the code

| File | Responsibility |
| --- | --- |
| `vesper.py` | CLI entry: install, start, roles, consult, learn, Git delivery, repair; forwards core commands to `build_local.py` |
| `build_local.py` | Core CLI: init, brief, review, approve, prepare, submit, review-candidate, run, status, export, retry, abandon |
| `builder/contracts.py` | Contract validation, file inventories, `safe_path`, `review_bundle` (what `review` checks) |
| `builder/runner.py` | Attempts, workspaces, `execute_check` (gates), `verify`, `stage_review`, `review_candidate`, `run`, `export` |
| `builder/providers.py` | Builds Claude/Codex commands (`provider_command`), provider env, worker prompt. Replaced by brain adapters in P1-T8 |
| `builder/review_gate.py` | Review packet, reviewer prompt, `decode_provider_report`, `validate_report` |
| `builder/team.py` | Role catalogue (`PROFILES`), freezing roles into a run, `validate_design` |
| `builder/process.py` | Bounded subprocess with process-group cleanup |
| `builder/git_bridge.py` | Git baseline intake, reviewed patch, apply |
| `builder/learning.py`, `builder/playbook.py` | Local signals and promotable rules |
| `builder/planning.py` | Impact-based planning depth, architecture handoff checks, independent plan critique (`review-plan`) — added in b7da4d1 |
| `builder/repair.py`, `builder/maintenance.py` | Self-repair of Vesper's own source; typed `VESPER_REPRO` evidence with a `--failure-id` |
| `tests/` | 41 tests (all passing at `b7da4d1`, 2026-11-17) |
| `examples/` | Stockroom, repo-fix and repair replays used as end-to-end checks; `specialist_evals/` (specialist-vs-control trials with a blind grader) |

The plan was first written against commit `9d3b223` (2026-11-09) and updated for `b7da4d1`
(2026-11-17), which added impact-based planning depth, the architecture handoff, independent
plan critique, typed repair evidence and specialist evaluations. See `appendix-b`, section 4.

## 2. What the live test showed (2026-11-09)

A todo app ("Pocket Todo") was planned and built with real Claude workers. Full detail is
in `appendix-b-test-run-evidence.md`. In short:

- **Worked:** plan digests, scope checks, gates, final full-gate rerun, export. The
  Claude adapter flags work on Claude Code 2.1.321. Both jobs passed first attempt.
- **Broke:** the reviewer returned a valid approving verdict with one sentence of prose
  before a fenced JSON block, and `decode_provider_report` rejected it. This happened 2 of 3
  times and stopped automatic runs.
- **Weak:** workers can't run code ("none of it has been run"); the reviewer can't see
  gate logs; gate env is stripped and the timeout is fixed at 45 s; advisories are dropped
  (a real CSRF hole shipped as "advisory"); the UI matched the wireframe's layout but had
  a generic default look; nothing asked the owner about the tech stack.

## 3. Owner decisions (all binding)

Dates are 2026. "Owner" is the repository owner.

### Direction

| Decision | Detail |
| --- | --- |
| Keep instructions + enforcing program | Carry the split into every future feature |
| Sandbox-first releases | Vesper runs in a sandbox until it passes repeated test runs; release candidates are scored; the owner promotes, Vesper never certifies itself |
| Process proportional to risk | Planning depth from `plan/planning.json` (b7da4d1): `full` for builds and material data, security, integration or deployment impact; `focused` for cross-layer-only changes; `skip` for a justified narrow fix. These names are used everywhere in this plan. From P5-T16 a build's depth follows the owner's ceremony level (`prototype` = skip, `product` = focused, `production` = full), and material data, security, integration or deployment impact always means `production` (owner, 12 Dec 2026) |
| Plan critique | At `full` and `focused` depth an independent reviewer critiques the exact plan packet (`review-plan`) before the owner can approve; the author can't review their own plan; at most 3 critiques per packet. A `prototype` (P5-T16) has no plan critique; every job's candidate is still independently reviewed at every level. The critique traces each promise (each checkable clause of a requirement, each promised state or failure path, each recorded decision a gate should check) to the gate line that asserts it, read from the gate code; Vesper refuses a new critique whose trace leaves out a requirement or cites a check, line or quote the packet lacks; a promise no line asserts is a blocking finding (owner, 21 Dec 2026, during P5-T9; P5-T25, before P5-T13) |
| Reuse before building | Prefer existing pieces (MCP, containers, schedulers) over hand-written equivalents, except the core: plan locking, independent checks and review, approvals, audit |
| Long-term assistant direction | Recorded in `appendix-c-future-assistant.md`; not part of this plan |
| The user decides; Vesper facilitates (owner, 5 Dec 2026) | In a project Vesper builds, the decisions about that project (stack, a framework exception, database, hosting, auth, deployment) belong to the person using Vesper, the project's owner. Vesper never decides for them and never takes silence as a choice, but makes each decision easy: it asks the questions that matter, shows two to four real options with today's limits (free tiers checked and dated), recommends one with its reason, and records the answer as a decision record later runs follow (P4-T6, P4-T7) |
| Every material choice is facilitated (owner, 6 Dec 2026) | Beyond the six kinds above, Vesper puts to the project's owner every framework choice (always, not only an exception), the Go API style, and the libraries for each capability the project needs, with two to four rubric-scored options and a recommendation. There is always a recommended set when one exists: the owner accepts it in one answer or changes any line, and each line is recorded as the owner's answer. Routine, reversible choices (names, layout, helpers) stay delegated. A build adds only packages an accepted decision approves; a seed's choices are proposals. Go first: another backend language is offered only as an exception Vesper has no tooling for yet (P4-T14) |
| v1.0 | The first release candidate the owner promotes after phase 5. Until then, Vesper's own code is changed by an AI coding assistant following this plan; after v1.0, Vesper repairs and maintains itself through its own process (P5-T3), and the owner merges |

### Any AI as the brain

| Decision | Detail |
| --- | --- |
| Vendor-neutral core | The runner talks to brain adapters, never to a vendor. Adapters declare capabilities (edit files, run shell, strict output, model/effort choice, usage report, sandbox login) and the core adapts |
| One AI is enough | Every role can use the same AI. Reviewer independence comes from a fresh process, a read-only copy, no access to the worker's reasoning and its own checklist. A different AI for the reviewer is optional |
| v1.0 brains | Kind 1: the host assistant the user is talking to (supervised, through commands or the connector; no extra login). Kind 2: agent CLIs started in the sandbox: Claude Code, Codex CLI, Gemini CLI. Kind 3 (raw APIs and local models through a built-in agent loop) comes after v1.0 |
| Brains named by purpose | The config defines `[brains.strong]`, `[brains.fast]`, `[brains.reviewer]` etc. with `use = "<adapter>"`; roles point at those names |
| Sandbox logins | Only for automatic mode. Claude Code: token from `claude setup-token` (the Mac keeps the normal login in Keychain, which the sandbox can't reach). Others per adapter |
| The owner's own setup | Claude Pro + a ChatGPT plan; the owner will set the reviewer brain to Codex. This is the owner's config, not a requirement |
| Quality first: top model by default | Every role runs on the top model of its brain's AI by default (for the owner: Opus 5.5). Quota is recoverable: a run pauses for limits and resumes after the reset. A task kind moves to a cheaper model only after an evaluation on the bench shows no loss and the owner confirms it; an attempt on a cheaper model that is sent back retries on the top model. Until then nothing runs on a cheaper model (owner, 5 Dec 2026; P4-T12, P5-T4). Exception, Codex: it runs `gpt-6.2-sol`, a step below its top model `gpt-6.2-astra`, by default; a brain that names a model still keeps it (owner, 5 Dec 2026, after P4-T12) |
| Models while developing, models for real projects | Until v1.0, gate runs use the models the owner's config names: Sonnet 5.5 for routine gate runs and reruns, the top model for runs that judge quality (P4-G's design rating, the P5-T4 bench, and the critique smoke: on Sonnet it approved the plan with both known gaps that P4-G's Opus critiques raised; owner, 19 Dec 2026). Which model a dummy project ran on changes only the gate's results, never Vesper's code. For a real project, no brain runs a model nobody chose: `vesper setup` asks for each brain's model, and `approve` and `run` refuse a brain that names none (owner, 5 Dec 2026; P5-T7) |

### Cost and limits

| Decision | Detail |
| --- | --- |
| No dollar estimates | Users on subscription plans (the owner: Claude Pro, ChatGPT) pay a fixed fee and have session and weekly limits. Estimates are in % of session and week per account, plus wall time |
| Reserve | Vesper must leave a user-set reserve of plan usage (suggested 25%) |
| Guard between attempts | The reserve guard checks before every attempt of a job and may pause between attempts; it never stops during an attempt (owner, 4 Dec 2026, after P3-G finding 74; P4-T0). An attempt projected above what a window allows over the reserve, which no wait could bring under, starts while the usage so far is below the reserve, with a warning that it may reach the limit (owner, 12 Dec 2026, P4-G finding 93) |
| Owner's limit override | `run --ignore-limits` starts an attempt the reserve guard would pause; the guard still projects it, and the result notes each limit it would cross. Off unless the owner passes it, for one run only (owner, 15 Dec 2026, during P4-G) |
| Runs across plan limits | A real project crosses the 5-hour and weekly limits many times. A limit hit is a pause, never a failed attempt; the work done before it is kept and the run resumes where it stopped, waiting for the reset on request; the owner is needed only for owner steps; one `vesper continue` does the next step (owner, 11 Dec 2026, during P4-G; P5-T9 to P5-T11, early in phase 5, after P5-T22 and P5-T23). Codex's session resume comes with its recorded limit sample; until then a kept Codex round continues as a fresh session given the kept work (owner, 21 Dec 2026, during P5-T9) |
| Planning inside Vesper | The planner is a product-manager agent inside Vesper, like the tech lead, designer, QA and engineers: Vesper runs each planning-stage role as a writer, carries every question to the owner and every answer back (the host assistant never answers for the owner), ends the critique loop after two fix rounds by putting the rest to the owner, and starts no job before approval. Supervised planning by the host assistant stays possible (owner, 12 Dec 2026, during P4-G; P5-T12, P5-T13) |
| Working like a company | Vesper's agents work like employees of a real company: the care a project gets is the owner's choice (prototype, product, production); delivery goes in slices, a walking skeleton first; small changes after approval are amendments, with diff-only critiques and incremental proofs; a delivery manager's rules set budgets, triage findings against the chosen level and route colleagues' questions to each other, with the owner's questions held and asked together, at most once per step that needs the owner; each run ends with a retrospective whose pack updates the owner approves; facilities checks run before long work (owner, 12 Dec 2026; P5-T16 to P5-T21) |
| Testing stages separately | Each stage (design round, QA draft, critique, each worker job, review, explore, export, and the planner from P5-T13) is tested on its own with a real brain on frozen fixtures from P4-G, with a budget and a pass or fail (P5-T22, then P5-T23, first in phase 5). A phase gate runs the smokes of the stages its phase changed, one smallest end-to-end run and the owner's judgements; a new P5-G gate before the release follows these rules, as does every later phase's gate; the full multi-app run belongs to the release bench. A task that changes a stage (how its brain is launched, its prompt, its gates or what it writes) runs that stage's smoke before it merges, a fourth merge condition in README and CLAUDE.md (owner, 13 Dec 2026; P5-T23). The smokes test Vesper, not the dummy plans and builds in their fixtures: a fixture's plan is never fixed through review loops, and a blocker the critique raises on the clean plan is reported, not failed (owner, 19 Dec 2026). The stages after approval start from a copy of the owner's own recorded approval of the fixture's run (P4-G, 15 Dec 2026; given again on 23 Dec 2026 after P5-T12 moved the digests), only while the copy gives exactly that digest; a smoke never creates an approval, and a fixture whose digest moved needs the owner's fresh approval. `worker-frontend` runs the bakery's J_PAGE until the P4-G re-run accepts Pocket Todo's J_API (owner, 20 Dec 2026, P5-T22b) |

### Sandbox, config, doors, approvals, self-repair

| Decision | Detail |
| --- | --- |
| Pluggable sandbox | Backends `docker` (default), `podman`, later cloud sandboxes; `none` only as explicit opt-in for disposable machines. The sandbox runs wherever the runner runs: the user's machine for local doors; a server that can run containers for service mode (free PaaS tiers can't) |
| Dependencies for workers | Workers stay offline. Before each worker attempt in a sandbox Vesper (no AI) installs the job's dependencies in its copy through the egress proxy to the package registries only: it removes what the dependency check refuses as a plain direct dependency, adds the approved packages of the decisions the job depends on, installs, and fetches Go modules into a cache the worker reads offline; a copy the check refuses for anything more is not read with network; a failed step is a warning the worker is told about, never the end of the attempt; the worker's pnpm runs offline, with no lockfile re-check before `pnpm run` (finding 95) (owner, 12 Dec 2026, P4-G finding 94) |
| Design gates and the approved screens | The approved screens are the spec, so the design gates must pass them: before approval `prove-checks` runs the anti-pattern `dom` rules on the screens themselves and a failure blocks approval; a control (link, button, form field, label) is never a card for AP-05, nor is anything inside a label, button or other control (a link's contents are still checked); a screen whose content depends on the time names the instant its mock shows (`clock`) and every browser gate fixes the page's clock there. Approved checks stay locked by the digest; a run whose gates were wrong is re-staged and approved again (owner, 15 Dec 2026; P4-G findings 97, 98) |
| The approved plan for workers | Each worker attempt gets its own copy of the approved plan, checked against the plan digest, mounted read-only at `/plan` in the sandbox; the worker copies what the plan names (fonts, images) into the app. Workers stay offline (the row above), so a file the plan names is handed over by Vesper (14 Dec 2026; P4-G finding 96) |
| Platforms | Mac first (Docker Desktop or Colima), then Linux, then Windows (WSL2). Images for arm64 and amd64 |
| Supervised-mode nuance | The host assistant works under its own app's permissions; Vesper's gates and reviewers still run sandboxed |
| Config | Personal `~/.config/vesper/config.toml` + project `vesper.toml`; no secrets in either (Keychain or a mode-600 secrets file); `vesper setup` writes it; `vesper config show` explains it |
| Doors (one engine, shared runs) | v1.0: command line, skill, Claude Code plugin/marketplace, local MCP connector, uv/pipx install, sandbox image on GHCR, `vesper open`. Later: dashboard, remote connector + service, GitHub integration, Homebrew |
| Human-only approvals | The AI can never approve on the user's behalf. Plan approval, applying patches, accepting risks, adding checks after approval, merging repairs, promoting releases, and each outward step of deploying a built project (pushing its code; creating or changing anything on a hosting, repository or DNS account; P5-T8) need a human confirmation the AI can't produce, enforced by the program in every door. Before confirming, the human sees a plain-language approval sheet (what is delivered, each promise and its proof, what each job may change, the critique verdict, what changed), never raw JSON (2026-11-19) |
| Script gates and build setup | A Python gate gets what a command gate gets: build setup runs before the first gate of either kind, and each gate works in its own throwaway copy of the candidate, which it may write, with setup's ignored folders and the shared cache read-only; the verified candidate and the checks stay unchanged (owner, 16 Dec 2026, P4-G finding 107) |
| Phase 5 starts with P4-G blocked | P4-G closed FAILED (appendix B, `## Gate P4-G — 2026-12-07 18:16`): criterion 1 partial, criteria 3 and 4 not measured. The order is fixed (owner, 16 Dec 2026): (1) P5-T22 (split by the owner on 16 Dec 2026 into P5-T22a and P5-T22b), P5-T23, P5-T9, P5-T10, P5-T12, P5-T11, P5-T13, the tasks that make a run cheaper and let Vesper write the plan; for these eight only, a `blocked` P4-G counts as done; (2) the P4-G re-run (both briefs, Vesper writing the plans), which depends on P5-T13; (3) every other phase 5 task, P5-G and P5-T6, which need P4-G `done`. P4-G stays `blocked` until the re-run passes; if the re-run fails, the owner decides the next step before any task in (3) starts (another `/phase-gate` picks P4-G again); the phase gates are not combined (owner, 16 Dec 2026). P5-T24 (the regression gate in shards, finding 112) comes between P5-T22a and P5-T22b, because T22b's tests would take the repair replay's gate past its 1800 s limit (added 20 Dec 2026 at the owner's go-ahead; the owner may move it). P5-T25 (the critique traces each promise to its gate, finding 111) comes before P5-T13 and needs no P4-G (owner, 21 Dec 2026). P5-T26 (a review with no usable report is launched once more, finding 118) comes before P5-T13 and needs no P4-G (owner, 22 Dec 2026). P5-T27 (QA can build the page in an exploratory session, finding 114) and P5-T28 (the code review accounts for every changed source file, findings 117 and 121) come before P5-T25, so before P5-T13, and need no P4-G (owner, 24 Dec 2026) |
| Approvals stay with the owner's own apps | An owner confirmation (the protected actions in `builder/approvals.py`, among them approving a plan and accepting a risk, and P5-T13's answers to planning questions) comes only from the `tty` or `macos-dialog` confirmer on the owner's Mac, or from P5-T1's `mcp-elicitation` in the owner's own Claude app (the account and the app are the owner's alone, so the owner accepts an elicitation answer as theirs; elicitation from any other MCP client does not count). When the owner is away, Vesper waits. Until that later decision, a browser page or a notification never counts as a confirmation: P5-T14's page stays read-only, and P5-T15's messages only say that something is waiting. Remote approval beyond these (a passkey on the owner's page, the `dashboard` confirmer, or a hosted service) is a later decision, not before phase 5 ends (owner, 16 Dec 2026) |
| Workers see the gates | Each worker workspace holds a read-only copy of the job's approved gate scripts (`.vesper-gates/`, files without write permission), and the brief says how to run each, so a worker can run them before finishing. Vesper ignores the copy, never ships it, and always decides with its own approved gates; the independent reviewer catches a build aimed narrowly at them. A retry starts from the job's last checked candidate and its brief carries every earlier failure of the job (2026-11-19, after P1-G finding 48) |
| The owner decides on findings | Reviewers find and explain; the owner decides. Every plan-critique blocker, and every job-review blocker still open when a job's attempts run out, ends in the owner's decision: fix it (the plan goes back, or the job gets another attempt) or accept it as a risk with a reason, on a plain-language sheet. Acceptance is human-only (P2-T2) and recorded; the independent review still runs and its findings are kept. Built in P2-T7 (2026-11-19) |
| Phase 1 gate scope | P1-G passes with one brain (Claude) for every role. The repeat with Codex as reviewer moved to P2-G, after P2-T5 and P2-T7 (2026-11-19) |
| Automatic repair | Detect → sort → reproduce → plan (one-tap owner OK) → repair in the sandbox → branch or PR with evidence → owner merges. Never auto-merge. Protected safety files are off-limits. Tests may be added, never edited or removed. Weekly cap. Local after failed runs in v1.0; nightly CI after v1.0 |

### CI (owner, 4 Dec 2026)

| Decision | Detail |
| --- | --- |
| One CI rule set | Vesper's own CI and the CI of the projects it builds follow one rule set, `team/knowledge/technical-lead/ci.md` (P4-T7, P4-T10) |
| macOS off pull requests | `verify (macos-latest)` runs on pushes to `dev` and `main`, not on pull requests; the owner's local step-6 run covers macOS for PRs (P4-T10) |
| Lint in Vesper's CI | A `ruff` lint job in CI, and locally from `.venv` in step 6 (development only, installed by `scripts/dev-setup.sh` at CI's pin; owner, 5 Dec 2026); ruff is never a runner dependency and the runner stays standard-library Python (P4-T10) |
| Step 6 once per task (owner, 5 Dec 2026) | Every check stays. While building: targeted tests and lint. The PR opens; CI and the independent review run at the same time. After the review's fixes, README step 6 runs once on the final commit through `scripts/step6.sh` (unit tests in 2 shards, the owner's choice after 4 starved the repair replay's regression gate, and the three replays in parallel, then lint and the plan facts); any later code change reruns it and goes back through the review. The first three merge conditions are unchanged; from P5-T23 a task that changes a stage also runs that stage's smoke on the final commit, beside step 6, its result in the PR (the fourth condition, README "Each task's own smoke") |
| Don't touch a user's CI | In Git mode Vesper never edits a repository's existing CI unless the task is about CI; gaps go to the advisory backlog (P2-T7, P4-T11) |
| GitHub Actions only | Generated projects get CI on GitHub Actions only for v1.0 (P4-T8, P4-T11) |
| Trivy | Trivy scans lockfiles, and also the image when the project has a Dockerfile (P4-T8, P5-T2) |
| No DevOps agent | The tech lead decides the CI shape (operations plan), the starter seeds carry it, QA's command gates are its single source, and the reviewer's security lens covers workflow edits (P4-T7, P4-T8, P4-T11) |

### Default stack (the recommended set; per project the owner accepts or changes each line, P4-T14)

| Layer | Choice |
| --- | --- |
| Backend | Go (standard library first, OpenAPI contract, versioned migrations) |
| Frontend | React + TypeScript strict |
| Framework | Recommended from the project's needs (table below), and always the owner's choice (P4-T14); Next.js is recommended only where the table names it |
| State and server data | Redux Toolkit + RTK Query (recommended for every frontend); endpoints generated from the OpenAPI spec |
| Routing | React Router (data router) |
| Styling | Tailwind CSS v4, generated from designer tokens |
| Components | shadcn/ui always re-themed; Kokonut UI and Bklit UI via the shadcn registry; React Aria for complex widgets |
| Animation | Motion (React transitions), Anime.js (timelines, SVG, scroll) |
| Forms | React Hook Form + Zod |
| Tests | Go `go test`; Vitest + Testing Library + Playwright |
| Tooling | pnpm; ESLint and Prettier (or Biome) |
| Database | The project owner's choice of engine and free hosted provider, facilitated by Vesper (P4-T7 researches the options); no default provider. Render's free Postgres expires after 30 days, so it is never the default (owner, 5 Dec 2026) |
| Hosting | Free tiers: Go API on Render, React site on Vercel, the chosen hosted database. Whether the site reaches the API on its own origin (a Vercel rewrite, which P5-T8's deploy sheet recommends) or on a separate one is the project owner's choice |

| Kind of project | Framework |
| --- | --- |
| Landing page, portfolio | Astro + React islands |
| Content site, blog, docs | Astro (Starlight for docs) |
| Web app or dashboard behind login | Vite + React |
| SaaS: marketing + app | Astro site + Vite app on an app subdomain, or Next.js |
| Online shop | Next.js, or Astro + headless commerce |
| Real-time / collaborative | Vite app + Go WebSockets |
| Offline-first / installable | Vite PWA |
| Native mobile | Out of scope for now |

### Agents (detail in phases 3 and 4)

| Agent | Key decisions |
| --- | --- |
| All | Claim labels, self-critique, knowledge packs, tools inside the sandbox, top model by default for every role (Codex: `gpt-6.2-sol`, see "Any AI as the brain"; a cheaper one only where measured; owner, 5 Dec 2026, replacing "top model only for judgement roles"), postmortems feed checklists, per-role evaluation. No worker reasoning note: the design rationale lives in the plan (`options` and the architecture handoff), and a worker hands off labelled claims (owner, 23 Nov 2026, after P3-G; P3-T1b). A typed hand-off over MCP comes in P4-T9 |
| Planner | Depth scales with job size; push back once; options memo; pre-mortem; assumption list; phases; independent plan critique (`review-plan`, done); plan-limit estimate before every approval; asks about stack and system design |
| Tech lead (System Design Engineer) | Owns the architecture handoff at `full`/`focused` depth (done in b7da4d1); simple now, scale later; component decision table (cache, queue, CDN, realtime, search, storage); decision records; library rubric; prototypes only after asking the owner; ops plan; free-hosting knowledge pack |
| Designer | Top priority. Direction brief, 3 real directions, locked design system, knowledge base, render-and-see tools, blocking design gate. Its blocking review of a frontend candidate runs on the designer brain (`roles.designer`, the brain that drafts the design), else the reviewer brain (owner, 5 Dec 2026, after P4-T3) |
| Frontend | Builds strictly from the design system; components first in Storybook; sees its own work; writes component tests and runs browser journeys; Core Web Vitals "good" by default |
| Backend (Go) | Writes and runs its own unit tests; security baseline on every job; OpenAPI; Go quality gates; built for the host |
| Database | No separate agent (owner, 5 Dec 2026): the tech lead helps the project owner choose the engine and provider and owns the data model; the backend owns schema, migrations and queries; QA tests against the real engine |
| Deployment | No DevOps agent (4 Dec 2026). Vesper facilitates deploying and wiring the hosted parts (repository, accounts, database, API, site, the URLs and variables that connect them, a smoke test on the live URLs); every outward step is human-confirmed (owner, 5 Dec 2026; P5-T8) |
| QA | Owns and writes all checks; test pyramid; contract tests; prove every check can fail; mutation testing on full builds; non-functional checks; exploratory session; additive checks after approval |
| Reviewer | Schema verdicts; evidence-backed blockers; multi-lens on full builds; full inputs; security and data advisories must be decided; about 400 changed lines per job; a different AI optional; calibration |

## 4. Glossary

| Word | Meaning |
| --- | --- |
| Run / project | One Vesper job folder with plan, checks, seed, state |
| Contract | `plan/contract.json`: requirements, checks, jobs |
| Gate / check | An approved test the candidate must pass |
| Digest | Fingerprint of the exact approved plan, checks and seed |
| Candidate | A worker's proposed result, before review |
| Snapshot | An accepted version of the product |
| Launcher | The executable that runs workers, gates and reviewers inside a sandbox |
| Depth | `full`, `focused` or `skip`: how much planning process a job gets, derived from declared impacts in `plan/planning.json` |
| Plan limits | Subscription session and weekly usage caps (e.g. Claude Pro, ChatGPT) |
| Brain | An AI Vesper uses for a role, named by purpose in the config |
| Adapter | The plug that drives one kind of brain (Claude Code, Codex CLI, Gemini CLI) |
| Sandbox backend | The locked room implementation (Docker, Podman, none) |
| Door | A way of using Vesper: command line, skill, plugin, connector, dashboard, service |
| Confirmer | The mechanism that proves a human approved a protected action |
