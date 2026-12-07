# Phase 4 — Agents that build (designer first)

**Goal:** the designer produces distinctive, owner-directed design that the frontend
builds faithfully; the Go backend, planner and tech lead work at a senior level with the
default stack.

**Owner's priority:** the designer is the most important agent. AI code works after
testing; design stays generic. Tasks P4-T1 to P4-T4 come first in this phase, after
P4-T10 (Vesper's own CI, size S), which comes first of all, P4-T0 (estimates the reserve
guard can trust), which comes second (owner, 4 Dec 2026), and P4-T12 (top model by
default), which comes third (owner, 5 Dec 2026).

**Phase gate (P4-G):** two briefs (Pocket Todo again, and a bakery landing page) run
through the new flow. All design gates pass, the components-first step happens, and the
owner rates both designs above the same brief done by the same AI without Vesper. The
exported Pocket Todo includes a CI file that passes `actionlint` and runs the same commands
as its gates (P4-T11). Before approval the owner sees the recommended set, with the
framework and each needed library as a line they can change, and answers it (P4-T14).

Background for every task here: `appendix-a-research.md` sections 1 and 2.

---

## P4-T1 — Designer knowledge pack (content)

- **Why it stays generic today:** no direction from the owner; taste, exploration and
  build fused into one step; no concrete design knowledge; the designer never sees a
  render; the frontend rounds designs off; no component supply chain; no design gate.
- **Change:** write `team/knowledge/designer/` (format from P3-T2). Research at
  implementation time from the sources named; write in our own words; record
  `last_checked` and `licence`.

  | File | Contents |
  | --- | --- |
  | `typography.md` | Pairings by mood (display + body + utility), type scales, measure, which faces to avoid as defaults (Inter, Roboto, Arial as display) and when they are fine |
  | `color.md` | Palette construction (hue-biased neutrals, one accent, semantic colours), contrast rules, dark-mode pairs, palettes by product type and mood |
  | `layout-patterns.md` | Landing, pricing, feature sections, dashboards, forms, settings, onboarding, empty states; narrow and wide variants of each |
  | `motion.md` | Durations and easings by purpose, enter/exit/layout/scroll patterns, when not to animate, reduced motion, performance (transform/opacity only) |
  | `motion-library-notes.md` | Motion for React patterns (from Motion docs and its AI Kit free guidance) and Anime.js v4 API notes (models mostly know v3; use the v4 docs and migration guide) |
  | `data-viz.md` | Chart by question; dashboard density; Bklit's chart types and when each fits (14 when planned, 19 on 5 Dec 2026) |
  | `component-map.md` | "What fits where": UI job → source (shadcn component, Kokonut item, Bklit chart, React Aria widget, or custom), install command, licence, accessibility notes. Built from shadcn, Kokonut and Bklit `llms.txt` |
  | `anti-patterns.md` | The generic AI look, each with a detection rule for P4-T3: indigo/purple gradients, centred hero + three identical cards, stock shadcn theme, emoji icons, nested cards, grey text on colour, default fonts, `rounded-lg` everywhere |
  | `directions-<type>.md` | Short playbooks by product type (local business, SaaS, portfolio, dashboard, content site): audiences, typical jobs, directions that work, traps. One flat file each: a pack is one folder of `*.md` files (P3-T2), so a `directions/` subfolder would not be read |
  | `references.md` | How to turn owner references into a brief; Mobbin MCP use when configured; never copy a real brand |

- **Licences:** check UI/UX Pro Max and Impeccable licences before reusing their text;
  until confirmed, use them only as inspiration. Kokonut (MIT), Bklit charts (MIT),
  shadcn, Motion core (MIT), Anime.js (MIT) are fine with attribution. Bklit Studio,
  Kokonut Pro and Motion+ material is excluded.
- **Acceptance:** front matter valid; `vesper kb search --role designer "pricing page"`
  returns layout guidance; every `anti-patterns.md` entry has a machine-checkable rule or
  is marked "review only".

## P4-T2 — Designer tools and design artifacts

- **Read first:** `team/roles/designer.md`, `team/skills/interaction-design/SKILL.md`,
  `builder/team.py` (`validate_design`), `builder/contracts.py` (`review_bundle`),
  `builder/brains/` (MCP flags; the adapters replaced `builder/providers.py` in P1-T8),
  `docs/plan/assets/wireframes/`.
- **Change:**
  1. **Designer becomes a planning-stage writer:** `vesper --project RUN draft-design
     --brain strong` runs the designer over a copy of `plan/design/`; the owner reviews
     the result before approval (same pattern as P3-T3 `draft-checks`).
  2. **MCP per role:** today every provider call uses `--strict-mcp-config` with an
     empty server list. Allow a per-role server list from the personal config (P1-T7). The
     designer gets the shadcn MCP (`npx shadcn mcp`, pinned, which also reaches Kokonut and
     Bklit registries) and Motion's AI Kit MCP (the hosted server `https://mcp.motion.dev`
     that `npx motion-ai` installs; the package itself is an installer, finding 76); Mobbin
     MCP only if the owner configures it. Servers run inside the sandbox.
  3. **See the work:** `vesper render PATH_OR_URL --widths 375,1280 --themes light,dark
     --out DIR` (Playwright inside the sandbox) writes PNGs. The designer uses it on its
     mocks and on candidates.
  4. **Sketch style:** turn `docs/plan/assets/wireframes/build.py` into a template the designer can
     use for first-round directions. Bundle an OFL handwriting font (Caveat or Patrick
     Hand from the Google Fonts repository) with its licence file; the test-run sandbox
     could not download fonts.
  5. **Required artifacts** under `plan/design/` (validated by an extended
     `validate_design` whenever a build/design run has a frontend job):

     | File | Holds |
     | --- | --- |
     | `brief.json` | 3 adjectives, sites loved (2–3) and disliked (1), audience, must-avoid, brand assets |
     | `references/` | Owner screenshots and links |
     | `directions/<name>/` | `wireframe.html`, `mock.html`, rendered PNGs; 2–4 truly different directions |
     | `tokens.json` | W3C design-token format: colour, type scale, spacing, radius, shadow, motion |
     | `components.json` | Inventory: component → variants, sizes, states, source (`shadcn`, `kokonut`, `bklit`, `react-aria`, `custom`) |
     | `motion.json` | Interaction → duration, easing, reduced-motion fallback |
     | `screens/<screen>.html` | Hi-fi mocks with `data-region` ids for the chosen direction |

     The chosen direction must exist; directions must differ in composition, not just colour
     (keep today's rule).
  6. **Process** in `team/roles/designer.md`: direction brief with the owner → 3 directions
     (sketch, then hi-fi) rendered and self-critiqued → owner picks or mixes → design
     system (tokens, components, motion, screens) locked by the approval digest.
- **Acceptance:** tests that `review` refuses a frontend build without the artifacts, a
  `tokens.json` that breaks the token format, and a component with an unknown source;
  `vesper render` writes four PNGs for a sample page (skip if Playwright is missing).

## P4-T3 — Design gates

- **Change:** ship a reusable gate package `gates/design/` (Playwright + TypeScript,
  run as command gates from P1-T5). `draft-checks` copies it in for frontend jobs.
  1. **Token compliance:** no raw colour values (hex, rgb, hsl, oklch) or raw px sizes in
     source outside the generated token/theme files.
  2. **Anti-pattern lint:** the machine-checkable rules from `anti-patterns.md`, including
     the stock shadcn theme values (the default look counts as a failure). Each entry
     (`## AP-NN`) holds one `json` rule (`source` or `share` regexes, run with the `u` flag,
     or a `dom` check) or a `Review only:` line, which goes to the designer as reviewer (P4-T1).
  3. **Accessibility:** axe-core at 375 and 1280 px, light and dark.
  4. **Reduced motion:** with `prefers-reduced-motion: reduce`, no running animations
     beyond the allowed fallbacks in `motion.json`.
  5. **Visual fidelity:** screenshot each screen at the approved widths and compare with
     the approved mock (perceptual diff with a per-screen threshold).
  6. **Designer as blocking reviewer:** for frontend jobs, after gates pass, the runner
     launches the designer with the mock and candidate screenshots side by side, using the
     same schema verdict (P1-T2) with lens `design`. A design blocker returns the job.
     Order: gates → designer → code reviewer.
- **Acceptance:** fixtures that fail each gate on purpose (raw hex colour, stock shadcn
  theme, missing label, animation ignoring reduced motion, mock mismatch) and pass when fixed.

## P4-T4 — Frontend role, skills and the designer contract

- **Read first:** `team/roles/frontend.md`, `team/skills/frontend-delivery/SKILL.md`,
  `team/skills/react/SKILL.md`.
- **Change:**
  1. `frontend.md`: build strictly from tokens, the component map and the motion spec;
     replace "Do not add a new dependency" with "only dependencies listed in the approved
     spec"; components first; run the app and render it (P4-T2) before finishing; write
     component tests (Vitest + Testing Library) and Playwright journeys; Core Web Vitals
     "good" (LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1) plus an initial bundle budget; title,
     description, social cards, favicon, sitemap; no raw HTML injection, safe token storage,
     CSP; typecheck, lint, format.
  2. Rewrite `team/skills/react/SKILL.md` for the default stack: Redux Toolkit + RTK Query
     (endpoints generated with `@rtk-query/codegen-openapi` from the Go spec), React Router
     data router (loaders, error elements), React Hook Form + Zod, error boundaries; local
     state in `useState`, URL state in the router, everything shared in the store.
  3. New skills: `vite-app`, `astro-site` (React islands; islands needing shared state each
     wrap the same store module in a Provider), `storybook-components`, `web-performance`.
  4. **Components first:** for frontend builds the planner creates a `J_COMPONENTS` job
     before page jobs. Its gate builds Storybook statically; the designer reviews every
     component and state from screenshots (P4-T3 step 6) before any page job starts.
  5. **Deviation requests:** a worker's final message may include `## Design deviations`;
     each becomes a backlog item (P2-T7) with category `design` for the designer to decide.
- **Acceptance:** role and skill text reviewed against `00-context.md`; a planner fixture
  for a frontend build contains `J_COMPONENTS` first; a deviation section lands in the backlog.

## P4-T5 — Backend (Go) role and skills

- **Change:**
  1. `team/roles/backend.md`: Go by default; writes and runs table-driven unit tests with
     `-race`; security baseline on every job (lighter at `skip` depth); spec-first API in
     `api/openapi.yaml` shared with frontend and QA; built for the host (stateless, fast
     start, timeouts, graceful shutdown, health and readiness); `log/slog` with request IDs.
  2. New skill `team/skills/go-delivery/SKILL.md` and pack `team/knowledge/backend/`:
     `security-baseline.md` (`http.Server` timeouts, `http.MaxBytesReader`, Origin and
     `Sec-Fetch-Site` CSRF checks, cookie flags, bcrypt or argon2, rate limiting, security
     headers, CORS allow-list, secrets from env only, no detailed errors), `go-readability.md`
     (own words, linking the Google Go Style Guide), `api-standards.md` (error shape,
     pagination, naming, versioning), `observability.md`, `migrations.md` (versioned,
     reversible or forward-repairable; backup and restore tested), `dependencies.md`
     (standard library first, pinned `go.sum`, `govulncheck`, licence check, only approved modules).
  3. Quality gates offered to QA as command gates: `gofmt -l .` must print nothing,
     `go vet ./...`, `staticcheck ./...`, `golangci-lint run`, `govulncheck ./...`, `go test -race ./...`.
- **Acceptance:** a Go fixture service passes all quality gates; a seeded fixture with a
  missing request-size limit is caught by the security checklist review.

## P4-T6 — Planner role, templates and estimates

Runs after P4-T7 (5 Dec 2026): its decision sheet uses P4-T7's decision-record template and
`hosting.md`.

- **Change** `team/roles/planner.md`, `team/skills/discovery/SKILL.md`, `docs/PLANNER.md`,
  `team/skills/owner-decisions/SKILL.md` (new), `team/roles/technical-lead.md` and
  `builder/team.py` for item 8, and `builder/planning.py` and `builder/runner.py` (`approve`)
  for item 7's refusal, and `builder/sheets.py` for item 7's plan sheet (added while building:
  the sheet lists each decision and what waits for it):
  1. Problem framing: why, success measure, non-goals; challenge the request once (build,
     buy, don't build) with a reason; the owner decides.
  2. Discovery depth follows the planning depth: `skip` 2–3 questions; `full` new app 10–15
     over rounds. Always ask about language and stack (default from `00-context.md`) and, at
     `full` depth, system
     design (users and auth, data, cache, queue, CDN, realtime, search, storage), speed,
     security, privacy, accessibility, hosting and running cost.
  3. Pick the framework from the needs table in `00-context.md`; exceptions need owner OK
     and a decision record.
  4. Options memo with the tech lead; pre-mortem → risks; assumption log; phases for big
     work; jobs sized to about 400 changed lines.
  5. Plan critique already exists (`vesper review-plan`, commit b7da4d1): keep using it, and
     add to its prompt the discovery checklist items above so the critic checks them.
     The tech lead's architecture handoff and the engineers' and QA's acknowledgement of
     the canonical contract are already enforced in `builder/planning.py`.
  6. Show the plan-limit estimate (P2-T3) with every `review`.
  7. **The user decides; Vesper facilitates** (owner, 5 Dec 2026). Every decision that is the
     project owner's (stack, a framework exception, database, hosting, auth, deployment) goes
     through a decision sheet: the questions that matter for it, two to four real options
     with their current limits from the knowledge packs, a recommendation with its reason,
     and the answer recorded as a decision record (P4-T7's template). The planner never
     decides for the owner and never takes silence as a choice; an open decision stays open
     on the plan sheet, and `approve` is refused while a decision a job depends on is open.
     The decisions are recorded in `plan/planning.json` as `decisions`: each with an ID, its
     decision record (or `open`), and the IDs of the jobs that depend on it.
  8. **The skill:** `team/skills/owner-decisions/SKILL.md`, a core skill of the planner and the
     tech lead (in both roles' entries in `PROFILES` in `builder/team.py`, so it is always
     loaded) and named in both role files. Each `PROFILES` entry holds one core skill today:
     make every entry's core slot a tuple of core skills (one-skill roles keep theirs, so
     their revisions do not change), the first staying `default_skill` in `catalog()`. Then
     `owner-decisions` joins `discovery` for the planner and `interface-coordination` for the
     tech lead, and both roles' revisions change: update the fixture's `planning.json`
     `architecture.revision` (the tech lead's) in the same PR (`verify-facts.sh` checks it, as
     P4-T7 item 6 says). The skill says how to run such a decision: which questions to ask
     for each kind (stack, framework exception, database, hosting, auth, deployment), how to build the options from the knowledge packs and check
     their dates, how to state the recommendation and its reason, and how to record the
     answer. Its database section asks about the data's shape and size, users and regions,
     commercial use, backups and how long the free tier must last, then compares the free
     hosted databases in P4-T7's `hosting.md`.
- **Acceptance:** a `full`-depth fixture plan passes P2-T5 validation and `review-plan`;
  `review` output contains the estimate block; the fixture records each owner decision
  (stack, database, hosting) with the options shown and the owner's answer; `owner-decisions`
  exists, loads for the planner and the tech lead, and both role files name it; `approve`
  refuses a plan whose `decisions` has an open one a job depends on, naming it, and approves
  the plan once that decision is recorded and the changed plan has been reviewed again.

## P4-T7 — Tech lead (System Design Engineer): templates and hosting pack

- **Already done in b7da4d1:** the role is renamed "Technical lead · System Design
  Engineer"; it owns the architecture handoff at `full` and `focused` depth, recorded in
  `plan/planning.json` (`architecture`: owner, author, role revision, artifact, inputs,
  consumers; `handoff`: canonical contract acknowledged by engineers and QA), and an
  independent `review-plan` critique gates approval. Don't rebuild any of that.
- **Change** `team/roles/technical-lead.md`, `team/skills/interface-coordination/SKILL.md`
  (and, for the runner's part, `builder/planning.py` for the template check, decision records
  and the hosting warning, `builder/spike.py`, `builder/approvals.py` and `vesper.py` for
  `spike`, `builder/runner.py` and `builder/git_bridge.py` for delivering the records,
  `builder/sheets.py` for the warning on the plan sheet; done 6 Dec 2026):
  1. Templates in `team/knowledge/technical-lead/`: options memo with back-of-envelope
     numbers (users, requests, storage, hosting fit); component decision table (cache,
     queue, CDN, realtime, search, storage → now / later + trigger / no); decision record
     (ADR) template; library rubric (maturity, maintenance, licence, size, security
     history, lock-in); light threat model; operations plan (logs, alerts, backups,
     migrations, recovery, and a CI/CD section: which jobs run, on which triggers, what
     they cache, and which gates they run). The architecture artifact named in
     `planning.json` must follow the options-memo and component-table templates at `full`
     depth.
  2. Decision records persist: in Git runs under `docs/adr/` of the target repo; in new
     builds inside the exported app. Later runs must follow or explicitly supersede them.
     Built as: the tech lead writes them in `plan/adr/NNNN-title.md` (bound by the plan
     digest); `export` and the reviewed Git patch add them under `docs/adr/`; `review` checks
     their shape, refuses a number already in `seed/docs/adr/` and a `Supersedes:` that names
     no record; the plan critique checks the plan follows or supersedes earlier ones.
  3. Default stance "simple now, scale later when a named trigger is hit"; boring tech.
  4. `vesper --project RUN spike --question "..."`: a time-boxed throwaway prototype in the
     sandbox, started only after the owner approves its plan-limit estimate; never promoted.
  5. `hosting.md` with `last_checked`: Render free and Vercel Hobby limits from
     `appendix-a-research.md` section 3, plus the free hosted databases the project owner
     chooses from (owner, 5 Dec 2026): research Neon, Supabase, Turso and any other current
     free hosted Postgres or SQLite service, and for each record storage, compute or row
     limits, pausing or expiry, connection limits, backups, regions and whether commercial
     use is allowed, with sources. Render's free Postgres expires after 30 days with no
     backups: list it with that warning, never as a default. The tech lead uses it to help
     the owner choose; Vesper names no default provider. P4-T6, which runs after this task,
     adds the `owner-decisions` skill that uses this list (P4-T6 items 7 and 8); this task
     does not write it.
  5b. `data-modelling.md` in the same pack. The backend reads it at `/knowledge/technical-lead/`
     (every role's pack is mounted for every worker, P3-T2), and `team/roles/backend.md` names it: entities and keys,
     constraints that hold invariants, indexes from the queries, tenancy and ownership
     columns, time zones and money, soft delete and retention, and how each choice
     migrates later (`team/knowledge/backend/migrations.md`).
  6. Changing the role file changes its revision: update the fixture's
     `planning.json` `architecture.revision` in the same PR (`verify-facts.sh` checks it).
  7. `team/knowledge/technical-lead/ci.md` with `last_checked`: the one CI rule set for
     Vesper's own CI (P4-T10) and the projects it builds (owner, 4 Dec 2026). It covers
     fresh runners; caches keyed on lockfile hashes; buildx `type=gha,mode=max`; parallel
     lint, test and scan jobs; sharding slow tests; shallow checkout; narrow path filters
     and the required-checks catch (a filtered-out run reports no checks); concurrency with
     `cancel-in-progress` on pull requests; one trigger per event; timeouts; least
     permissions; actions pinned to commit SHAs.
- **Acceptance:** a `full`-depth fixture includes an options memo, component table and ADR;
  `spike` refuses to run without owner confirmation; the hosting pack warns when a design
  stores data on local disk; `hosting.md` lists at least three free hosted databases, each
  with its limits and a `last_checked` source, and a full-depth fixture's decision records
  include the database choice with the options shown.

## P4-T8 — Starter seeds

- **Change:** add `seeds/` used by `vesper start --mode build --seed NAME`:
  - `vite-app`: Vite + React + TypeScript strict + Tailwind v4 + shadcn (re-theme hook to
    `tokens.json`) + Redux Toolkit/RTK Query + React Router + React Hook Form/Zod + Vitest +
    Testing Library + Playwright + Storybook + ESLint/Prettier, pnpm.
  - `astro-site`: Astro + React islands + Tailwind v4 + shadcn + Motion.
  - `go-api`: `net/http`, `slog`, health and readiness, `api/openapi.yaml`, `migrations/`,
    Makefile targets for every P4-T5 quality gate.
  Pin exact versions checked at implementation time; commit lockfiles; each seed's own
  command gates pass out of the box inside the sandbox. For `go-api` that means P4-T5's six
  Go gates (`GO_GATES` in `builder/qa.py`), which the image cannot run yet (finding 77): add
  pinned `staticcheck`, `golangci-lint` and `govulncheck` and a C compiler (for `-race`) to
  `sandbox/Dockerfile`, and let build setup fetch the Go vulnerability database for offline
  `govulncheck -db file://...`. Then remove the finding-77 note from `GO_GATES_TASK` in
  `builder/qa.py` and its assertion in `tests/test_backend_role.py`, so QA offers all six. Each seed ships
  `.github/workflows/ci.yml` following `team/knowledge/technical-lead/ci.md` (P4-T7) and
  running its command gates; Trivy scans its lockfiles, and its image when it has a
  Dockerfile (owner, 4 Dec 2026).
- **Acceptance:** `vesper start --mode build --seed vite-app` produces a seed that passes its
  gates; the same for the other two seeds.

## P4-T9 — Typed worker hand-off over MCP (`submit_handoff`)

- **Why:** a worker's hand-off is free text in its final message, and the runner finds the
  labelled claims with regular expressions (`handoff_claims`, `builder/providers.py`).
  Each brain also has its own output mode (Claude `--output-format json`, Codex `--json`,
  Gemini `-o json`). All three CLIs can call MCP tools, so one local tool gives every brain
  the same typed hand-off. The owner's decision (23 Nov 2026, after P3-G); `00-context.md`,
  "Reuse before building", names MCP.
- **Read first:** `builder/providers.py` (`handoff_claims`, `worker_prompt`),
  `builder/brains/*.py` (today's MCP flags: Claude `--strict-mcp-config`, Gemini
  `NO_MCP`), `builder/runner.py` (where `claims` are collected for `review.json`),
  `builder/review_gate.py`, P3-T1b, P4-T2 step 2 (MCP per role), P5-T1 (the connector,
  which may reuse this JSON-RPC code; its scope does not change here).
- **Change:**
  1. `builder/handoff_mcp.py`: a standard-library MCP server over stdio (JSON-RPC 2.0:
     `initialize`, `tools/list`, `tools/call`) with one tool, `submit_handoff`. Input
     schema: `summary` (string, bounded), `claims` (array of `{text, label, evidence}`,
     `label` one of `verified`, `inferred`, `assumed`; bounded count and length), optional
     `changed` (paths) and `blocked` (a reason). It validates the input and writes
     `handoff.json` to the one output path it was started with. It has no other tool, reads
     no files, and opens no network connection.
  2. Each adapter whose CLI supports MCP declares a `typed_handoff` capability and starts
     this server for workers only, inside the sandbox; reviewer, QA and plan-critique calls
     keep today's empty MCP config. Check every flag against each CLI's `--help` at
     implementation time, and add them to `vesper doctor`'s flag check.
  3. The brief asks the worker to call `submit_handoff` once, at the end. The runner reads
     `handoff.json`; its claims fill `claims` in `review.json` in the same shape as today.
     A missing or invalid hand-off falls back to `handoff_claims` on the final message,
     with a warning on the attempt.
  4. Adapters without the capability keep the text path unchanged.
- **Do not:** give the tool any power beyond writing that one file; add a reasoning,
  thinking or notes field to the schema (P3-T1b, finding 65); let the reviewer see anything
  but the claims; add a third-party MCP library to the runner (standard library only);
  widen the MCP servers a worker gets beyond this one (P4-T2 owns per-role servers).
- **Acceptance:** unit tests for the server (`initialize`, `tools/list`, a valid call
  writing `handoff.json`, each invalid input refused with a JSON-RPC error, nothing written
  outside the output path); per-adapter command tests for the worker's MCP config, and
  that reviewer calls stay MCP-free; a stand-in worker that calls the tool end to end, its
  claims in `review.json`; the fallback with its warning. Live: one launched Claude Code
  worker in the Docker sandbox hands off through the tool, and Codex too when its sandbox
  login is set up.

## P4-T10 — Vesper's own CI

- **Owner decisions (4 Dec 2026):** Vesper's own CI and the CI of the projects it builds
  follow one rule set, `team/knowledge/technical-lead/ci.md` (written in P4-T7).
  `verify (macos-latest)` leaves pull requests and runs on pushes to `dev` and `main`; the
  owner's local step-6 run covers macOS for PRs. CI gets a `ruff` lint job (CI only: the
  runner stays standard-library). This is the first task of phase 4.
- **Why:** `.github/workflows/checks.yml` is triggered `on: [push, pull_request]`, so every
  PR commit runs twice (push and pull_request pairs on every plan branch); it has no
  `concurrency` and no `timeout-minutes` on `verify`. The critical path is one unittest
  process: 186 s on Ubuntu and 266 s on macOS (430 tests then; 491 on 4 Dec). The macOS job
  often waits for a runner and is cancelled at about 900 s (4 of 15 recent runs).
  `playwright install --with-deps` takes 23–49 s with no cache. There is no lint, the
  actions are pinned to `@v6` tags rather than commit SHAs, there is no Dependabot, and the
  stockroom job installs Playwright 1.62.1 with `--no-package-lock` while
  `sandbox/Dockerfile` pins 1.65.1. The repo is public.
- **Read first:** `.github/workflows/checks.yml`, `docs/plan/README.md` ("CI and macOS",
  "Branches, PRs and merging"), `CLAUDE.md` (merge rule), `examples/stockroom-browser/`
  (`package.json`), `sandbox/Dockerfile` (the Playwright pin), `tests/` (which test files
  read `docs/` or `team/` paths: 16 do, including `docs/plan/fixtures/`).
- **Change:**
  1. Triggers: `push` on branches `dev` and `main`, plus `pull_request`. One workflow run per
     PR commit.
  2. `concurrency` group `${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}`,
     `cancel-in-progress` true only for `pull_request` events.
  3. `timeout-minutes` on every job.
  4. Shards: a standard-library `scripts/ci_shard.py` sorts `tests/test_*.py` and assigns
     them to about 4 shards deterministically; a guard fails when a test file is in no shard
     or in two. Ubuntu runs the shards on Python 3.11, 3.12, 3.13 and 3.14 in parallel.
  5. The macOS job runs only on push events.
  6. `actions/cache` for `~/.cache/ms-playwright`, keyed on the Playwright version. Pin the
     stockroom's Playwright version and commit its lockfile.
  7. Pin every action to a commit SHA, and add `.github/dependabot.yml` for
     `github-actions`.
  8. `persist-credentials: false` on every checkout; keep `permissions: contents: read`.
  9. `paths-ignore` only for files that no test and no runner code reads, each confirmed by
     grep. Candidates: `README.md`, `START-HERE.md`, the top-level `docs/plan/*.md`. Never
     `docs/plan/fixtures/`, `team/` or `docs/` files a test reads.
  10. Lint: a parallel `lint` job installs a pinned `ruff` in CI and runs `ruff check` with
      its default rules, configured in `ruff.toml`. Fix what it reports in the same PR
      without changing behaviour (the tests prove it), or ignore a rule per file with a
      reason in `ruff.toml`.
  11. Update the README's "CI and macOS" rule and `CLAUDE.md`'s merge rule: macOS is no
      longer a PR check; a PR that changes only ignored paths has no checks, which counts as
      green and is stated in the PR.
- **Do not:** weaken any existing check (every test and the replay still run on Ubuntu for
  every PR that changes a path that is not ignored); add a third-party import to the runner;
  use `pull_request_target`.
- **Acceptance:** one workflow run per PR commit; a second push to a PR cancels the first
  run; a unit test proves the shard guard fails on a missing test file (and on one in two
  shards); the shard counts add up to every test file, and every test still runs; `ruff
  check` passes in CI; the PR records PR wall-clock time before and after (today about
  200 s on Ubuntu, plus the macOS wait).

## P4-T11 — CI runs the gates, not a second list

- **Owner decisions (4 Dec 2026):** generated projects get CI on GitHub Actions only for
  v1.0. Trivy scans the lockfiles, and also the image when the project has a Dockerfile.
  In Git mode Vesper never edits a user's existing CI unless the task is about CI; gaps go
  to the advisory backlog (P2-T7). No DevOps agent: the tech lead decides the CI shape (the
  operations plan, P4-T7), the starter seeds carry it (P4-T8), QA's command gates are its
  single source, and the reviewer's security lens covers workflow edits
  (`builder/review_gate.py`, `SECURITY_PATH` already treats `workflows` paths as
  security-sensitive).
- **Why:** Vesper writes no CI for the projects it builds. Its local equivalents are the
  command gates in a throwaway sandbox copy, the dependency caches under
  `<run>/.builder/cache/` (`builder/runner.py`) and the sandbox image tagged by a hash of
  its Dockerfile. A project's CI that lists its own commands drifts from the gates that
  approved it.
- **Read first:** `builder/contracts.py` (the contract's command gates), `builder/runner.py`
  (gates, the dependency cache), `builder/review_gate.py` (`SECURITY_PATH`),
  `builder/git_bridge.py`, `builder/decisions.py` (the advisory backlog),
  `team/knowledge/technical-lead/ci.md` (P4-T7), the seeds' `ci.yml` (P4-T8),
  `sandbox/Dockerfile`.
- **Change:**
  1. A check that a project's `.github/workflows/ci.yml` runs exactly the contract's command
     gates: none missing, none added that the contract lacks.
  2. `actionlint` in the sandbox image (pinned), run as a gate for any project with a
     workflow file.
  3. Git mode: read the repository's existing CI and record each gap against `ci.md` as an
     advisory (P2-T7). Never edit it unless the task is about CI.
- **Do not:** edit a user's existing CI outside a CI task; add a CI provider other than
  GitHub Actions; add a DevOps role.
- **Acceptance:** a fixture whose workflow drops a gate fails the check; a broken workflow
  fails `actionlint`; a Git-mode fixture with weak CI produces advisories and no edit.

## P4-T0 — Estimates the reserve guard can trust (P3-G finding 74)

- **Owner decisions (4 Dec 2026):** the reserve guard may pause between a job's attempts
  (after one attempt is sent back, before the next starts); it never stops during an
  attempt. This refines P2-T4's "never stop in the middle of a job". P4-T0 comes second in
  phase 4, after P4-T10.
- **Why:** at the P3-G third rerun (run G4) the reserve guard paused a run twice that had room.
  It projected J_UI at 50.3 session points; J_UI used at most 27, with both its attempts.
  `estimate`'s high end multiplies three worst cases: every attempt (`max_attempts`, 2), the
  largest call ever logged for each kind (worker 556,546 tokens against a median of 167,746),
  and the highest calibrated rate. Its unit is noisy: `total_tokens` adds cache reads at full
  weight (247,914 of one 284,439-token call), and every call is logged with `model: None`.
  `used_since` counts calls already made at the highest rate, so a real 48 % was projected
  as 105.1 %. Phase 4's runs are longer, so a false pause costs more there (appendix B,
  finding 74, and "Gate P3-G — 2026-12-04 21:55").
- **Read first:** `builder/usage.py` (`record_call`, `total_tokens`, `calibrate`,
  `samples_for`, `percent_band`, `estimate`, `limit_check`), `builder/runner.py` (`run`, the
  `limit_check` call before a job's first attempt), `builder/brains/claude_code.py` and
  `builder/brains/codex.py` (what each reports: token detail, model), `builder/brains/__init__.py`
  (`note_call`, which passes an adapter's counts to `record_call`), `tests/test_usage.py`,
  P2-T3, P2-T4 and P2-T9 in the phase 2 file, `docs/USAGE.md`.
- **Change:**
  1. **Weighted tokens.** Calibration, estimates and the guard count a call's tokens with
     cache reads at 0.1 (input, cache writes and output at 1), from `token_detail`. A call
     with no detail counts its `tokens` as now. The ledger keeps the raw counts.
  2. **The model that ran.** When the brain names no model, `record_call` stores the model
     the adapter reports. Claude Code's `modelUsage` can list several models for one call
     (a helper model beside the main one): the call's model is the key with the most
     weighted tokens, and the whole call counts at that model's rate. Rates are kept per
     account and model. Before a call, the model projected is the one its brain names; a
     brain that names none is projected under the `None` key, which also holds every call
     logged without a model (all calls before this task), as today. A model with fewer
     than `CONFIDENT` (5) samples of its own is uncalibrated, in every projection (the plan
     sheet's band, `usage check`'s band and the guard): its band uses the rates of all the
     account's samples, of any model, and the guard projects it at their maximum, with a
     note that marked readings around its runs will calibrate it (owner, 5 Dec 2026: every
     sample so far is Sonnet, and Opus uses quota faster, so the Sonnet rate alone would
     under-estimate an Opus job).
  3. **Typical-bad for the guard.** `limit_check` sizes each call at the 80th percentile of
     its kind's logged calls and uses the 80th percentile of the calibrated rates. The 80th
     percentile is `statistics.quantiles(values, n=10, method="inclusive")[7]` (linear
     interpolation between the closest ranks, standard library); with fewer than
     `CONFIDENT` (5) values the guard keeps the maximum. Calls since the last reading
     count at that rate too. The plan sheet's band and `usage check` keep min–max (P2-T9).
  4. **Before each attempt.** The guard checks before every attempt of a
     job, a retry included, and projects one attempt (its worker call, its reviews, its QA
     session with `--explore`). It may pause between attempts; it never stops during one.
     A pause between attempts resumes with the next attempt on the next `run`.
- **Do not:** add dollar figures (the logged `total_cost_usd` is not used); change the reserve
  rule; stop a running attempt; change what `usage check` compares; apply the percentile to
  the approval band (weighting moves the band, which stays min–max); drop the fallback to
  the maximum when samples are few.
- **Acceptance:** tests with synthetic ledgers: a call that is mostly cache reads weighs
  less than one of fresh output with the same total; a Claude call with no brain model is
  logged with the reported model and calibrates that model's rate; a model with 4 samples
  of its own gets a band from all the account's samples and is projected by the guard at
  their maximum, with the note; a call whose `modelUsage` lists two models is logged with the one holding more weighted
  tokens; with
  5 or more samples the guard uses that 80th percentile (a test checks its exact value on 5
  and on 8 samples), with 4 the maximum; a job's second attempt is checked and can pause
  (status `paused_for_limits`, the next `run` starts attempt 2), and a running attempt is
  never interrupted; for the same ledger the plan sheet's band and `usage
  check` still use the minimum and maximum (the 80th percentile is the guard's only).
  Replaying the usage ledger as it stood before run G4 (a fixture of its rows up to
  2026-12-04 16:25 UTC, run paths anonymised) with readings 45 % (J_API) and 48 % (J_UI)
  and a 25 % reserve: neither job pauses, and each projected attempt is below 15 session
  points.


## P4-T12 — Top model by default

- **Owner decisions (5 Dec 2026):** quality first. Every role runs on the top model of its
  brain's AI by default (for the owner: Opus 5.5); quota is recoverable, because a run
  pauses for limits and resumes after the reset (P2-T4, P4-T0). A cheaper model comes only
  later, for a task kind that an evaluation shows no loss on and the owner clears; that
  evaluation needs fixtures with known defects for each kind, so it is part of P5-T4 (the
  evaluation bench). Until then nothing runs on a cheaper model. This replaces "top model
  only for judgement roles" in `00-context.md`.
- **Owner decision after P4-T12 (5 Dec 2026):** Codex is the exception: its default is
  `gpt-6.2-sol` ("Fast, go-to model for coding and everyday work"), a step below its top
  model `gpt-6.2-astra`. The adapter's `default_label` says so in setup, doctor and the plan
  sheet; a brain names `gpt-6.2-astra` to run the top model.
- **Why:** at P3-G every worker and reviewer ran Sonnet 5.5, because the owner's brains name
  no model and the CLI's own default ran; nothing recorded which model ran (`model: None`
  in the usage ledger), and nothing told the owner.
- **Read first:** `builder/brains/__init__.py` (`resolve`, `Brain`, `note_call`),
  `builder/brains/base.py` (`Capabilities`), `builder/brains/claude_code.py`,
  `builder/brains/codex.py` and `builder/brains/gemini_cli.py` (model selection),
  `builder/runner.py` (attempt records), `builder/usage.py` (`estimate`, `limit_check` with
  P4-T0's per-model rates), `builder/sheets.py` (the plan sheet), `builder/wizard.py`
  (`setup`), `builder/doctor.py`, `docs/USAGE.md` ("Choose brains"), P4-T0 above.
- **Change:**
  1. **The default is the top model.** Each adapter that accepts a model declares its
     `top_model` (the vendor's name lives in the adapter, never in the core). A brain that
     names no `model` runs its adapter's `top_model`. A brain that names a model keeps it.
  2. **Projected and logged under the same model.** Estimates and the guard (P4-T0)
     project such a brain under its `top_model`, not under the `None` key; the adapter maps
     `top_model` to the model id its CLI reports, so the projected key and the logged key
     are the same, and marked readings around its runs calibrate it (until then P4-T0's
     uncalibrated rule applies).
  3. **Records.** Every attempt records the adapter and model that ran, and the plan sheet
     shows each job's brain and model.
  4. **Setup and doctor.** `vesper setup` shows the top model as each brain's default;
     `vesper doctor`'s dry call checks that the CLI accepts it and says which model each
     brain will run.
  5. `docs/USAGE.md` ("Choose brains") explains the default.
- **Do not:** put a vendor's model name in the core (adapters only); rank models by name;
  add any routing to a cheaper model (P5-T4); change a model a brain names.
- **Acceptance:** tests: a brain with no model runs its adapter's `top_model` and the call
  and the attempt record it; the plan sheet shows each job's model; a brain with no model
  is projected under its adapter's `top_model` key, and with only Sonnet or `None`-key
  samples on the account the guard projects it at their maximum, with P4-T0's note; a brain
  that names a model runs that model; `doctor` reports each brain's model and fails when
  the CLI refuses the `top_model`; a one-brain config runs the top model and otherwise
  behaves as before.

## P4-T13 — Runs survive a sleeping Mac; a timed-out review is retried (finding 71)

- **Why:** at the P3-G second rerun (finding 71) a Mac on battery slept during a run. Sleep
  stretched one attempt to about 98 minutes of wall time, and the correctness review hit
  its 180 s limit (exit 124) with an empty log. The tested candidate stayed `pending` until
  someone ran `run` again. The fix that worked by hand was `caffeinate -i -s` on AC power.
  This was an "Open" finding with no board row until 5 Dec 2026, when the owner asked for
  one.
- **Read first:** `builder/runner.py` (`run`, the candidate review that says "Tested
  candidate remains pending"), `builder/process.py` (exit 124 on timeout),
  `appendix-b-test-run-evidence.md` finding 71.
- **Change:**
  1. **Keep the Mac awake.** On macOS, while `run` works, Vesper holds a power assertion:
     it starts `caffeinate -i -s -w <its own pid>` (part of macOS) and stops it when `run`
     ends. Nowhere else, and never when `caffeinate` is missing (a warning says so once).
  2. **Retry a review that timed out.** When a candidate review exits 124 with no reply,
     `run` retries that review once in the same run, with the same limits, and records
     both calls. If it times out again, the candidate stays `pending` as today, and the
     reason names both timeouts. A timed-out review is never a verdict and never counts as
     one of the job's attempts.
- **Do not:** change the review limits or their defaults; retry a review that ran and
  returned (any exit other than 124), or one that wrote a reply; keep the Mac awake outside
  `run`.
- **Acceptance:** tests:
  - With a stub `caffeinate` on PATH and the platform set to darwin, `run` starts it with
    `-w` and the run's pid, and it is gone after `run` returns. It is not started on Linux,
    or when `caffeinate` is missing.
  - A reviewer stub that times out once and then approves completes the job in one `run`,
    and the ledger holds both calls. One that times out twice leaves the candidate
    `pending`, with a reason that names both timeouts.

## P4-T14 — Every framework and library choice put to the owner

- **Owner decisions (6 Dec 2026, during P4-T8):** Vesper facilitates every material choice in
  a project it builds, not only the six kinds P4-T6 named (stack, framework exception,
  database, hosting, auth, deployment). The user may not know a decision exists, so Vesper
  asks; doing it or not is the user's decision. **There is always a recommended set when one
  exists:** the owner accepts it in one answer or changes any line, and each line is still
  recorded as the owner's answer, never silence. **Go first:** Vesper has no pack, skill,
  seed or gates for another backend language today, so another language is offered only as
  an honest exception ("possible, but Vesper has no tooling for it yet").
- **Why:** today the framework is asked about only for an exception, the Go API style is
  fixed by the backend pack ("no web framework ... unless the plan's architecture names it"),
  libraries beyond the default stack go through the tech lead's rubric without the owner, and
  `vesper start --seed` (P4-T8) quietly presumes the whole default stack. A user learns of
  these choices only by knowing to ask.
- **Read first:** `team/skills/owner-decisions/SKILL.md`, `team/skills/discovery/SKILL.md`,
  `team/roles/planner.md`, `team/roles/technical-lead.md`, `team/roles/frontend.md`,
  `team/roles/backend.md`, `team/knowledge/technical-lead/library-rubric.md`,
  `team/knowledge/backend/dependencies.md`, `docs/PLANNER.md`, `builder/planning.py`
  (`decisions_section`, `waiting_decisions`, `decision_lines`, which `builder/sheets.py` calls),
  `builder/team.py` (what counts toward a role's revision),
  `builder/runner.py` (`verify`, which both `submit` and `run` call), `builder/seeds.py`, `seeds/*.json`.
- **Change** `team/skills/owner-decisions/SKILL.md`, `team/skills/discovery/SKILL.md`,
  `team/roles/planner.md`, `team/roles/technical-lead.md`, the frontend skills
  (`team/skills/vite-app/`, `astro-site/`, `storybook-components/`, `frontend-delivery/`),
  `team/knowledge/technical-lead/capabilities.md` (new), `team/knowledge/backend/dependencies.md`,
  `docs/PLANNER.md`, `docs/USAGE.md`, `builder/planning.py`, `builder/sheets.py`,
  `builder/runner.py` (`verify`, and its `gate_environment`), `builder/contracts.py`,
  `builder/sandbox/__init__.py` (its own `gate_environment`, for `GOTOOLCHAIN=local`), a new `builder/dependencies.py` for
  item 4's check, `builder/seeds.py`, `vesper.py` (`start`), `seeds/*.json`, the fixture's
  `plan/planning.json` (`architecture.revision` and `decisions`), `verify-facts.sh` and tests:
  1. **Three levels, all the owner's.** The `owner-decisions` skill puts to the owner, besides
     database, hosting, auth and deployment: the **stack** (language per part, Go first as
     above); the **framework**, always (the needs table gives the recommendation, not the
     choice), and the Go **API style** (standard library, chi, Gin, Echo); and the
     **libraries, per capability the project needs** (state and server data, forms and
     validation, routing, styling, components, animation, charts, tables, dates, i18n, tests
     and tooling (test runners, linters, formatters, Storybook), data access such as
     `database/sql`, sqlc or an ORM, migrations, payments, email, file uploads, maps,
     realtime). Discovery finds which capabilities apply from the kind of project and its
     features; only those are asked. Routine, reversible choices (names, file layout,
     internal helpers) stay delegated.
  2. **A capability catalogue** for the tech lead: `team/knowledge/technical-lead/capabilities.md`
     (front matter with `last_checked` and sources, like the other packs): for each capability,
     when it applies, two to four real options with their limits (licence, maintenance, size,
     lock-in, scored with `library-rubric.md`) and the recommended one with its reason. The
     default stack's choices are the recommendations where they apply.
  3. **The recommended set.** The decision sheet opens with one recommended set (every
     decision of the plan with its recommended option), which the owner accepts in one answer
     or changes line by line; the sheet lists the alternatives under each line. Each decision
     is recorded (a decision record per decision, or one record for the accepted set that lists
     every line) with the owner's words, and `plan/planning.json` `decisions` points at it.
  4. **Approved packages.** A library decision lists the packages it approves
     (`"packages": ["zod", "github.com/go-chi/chi/v5"]` in its `decisions` entry), including
     its companion packages (`@types/*`, plugins, codegen), so those are not asked about
     separately; the components decision's `packages` covers the registry dependencies of
     every entry in the designer's `components.json` (shadcn's `@radix-ui/react-*`,
     `lucide-react`, Kokonut's and Bklit's, and `react-aria-components` for
     `source: "react-aria"` entries): every entry's packages, so `J_COMPONENTS` is not sent back for a routine
     component. **For every candidate Vesper checks** (in `Runner.verify`, which both
     `submit` and automatic `run` call), whether or not the contract has a `build` step, and
     before build setup and the gates (so an unapproved package is never installed), Vesper
     reads every file in the candidate that a package manager reads to decide which packages
     to fetch: each `package.json` (including `pnpm.overrides` and `pnpm.packageExtensions`),
     `pnpm-workspace.yaml` (`overrides`, `catalog` and `catalogs`), `.pnpmfile.cjs` (a
     candidate that adds or changes one is sent back, since its hooks can rewrite any
     dependency, and so is an `.npmrc` that names another hook file with `pnpmfile` or
     `global-pnpmfile`), `.npmrc` and `.yarnrc.yml` (a `yarnPath` or `plugins` entry is sent
     back too), each `go.mod` and `go.work`. A `packageManager` field must name a plain
     `name@version` (no URL), like the seeds'. Files inside the contract's ignored build
     directories (such as `node_modules/`) are never read; outside them, every such file
     counts wherever it sits. A direct dependency no accepted decision approves (a seed's
     packages count as approved only while the seed decision that brings them is accepted)
     sends the candidate back, naming each package and telling the worker to ask the planner;
     the refusal is recorded as its own kind (`dependencies`), not as an integrity failure.
     In a build run every direct dependency the candidate has is checked, the seed's
     included; in Git mode only those the candidate adds over the repository's baseline.
     - **Direct** means: in `package.json`, any of `dependencies`, `devDependencies`,
       `peerDependencies` and `optionalDependencies`; in `go.mod`, a `require` without the
       `// indirect` comment, and a `tool` directive (its package path matches an approved
       module when the path is that module or inside it). Transitive dependencies (lockfile
       entries, `// indirect` requires that `go get` and `go mod tidy` write) are never
       checked, so choosing Gin or pgx brings their own dependencies with it.
     - **What a name points at counts, not the name.** An npm version spec that names another
       package or source (an `npm:` alias, a git or URL spec, `file:`, `link:`), a `catalog:`
       spec (resolved through the catalog it names), an `overrides`, `pnpm.overrides` or
       `resolutions` entry, and a `replace` in `go.mod` or `go.work` each add the package
       they point at, and are sent back unless that package is approved. Pointers inside the
       candidate itself are fine: a `workspace:` spec, a `file:` or `link:` path, or a Go
       `replace` or `use` to a directory within the candidate (a multi-module layout).
     - **Registries.** A registry setting in those files (`registry`, a scoped
       `@scope:registry`, yarn's `npmRegistryServer`) other than the public npm registry is
       sent back unless an accepted decision names it. Go's proxy and checksum settings are
       environment variables the runner controls (it builds the gate and setup environment
       from scratch), so a candidate cannot set them through these files; `gate_env` may pass
       a host value of `GOPROXY` only because the project owner approved the contract that
       names it. Setup and gates run with `GOTOOLCHAIN=local`, which joins `GATE_FIXED_ENV` in
       `builder/contracts.py` so `gate_env` cannot replace it: a `toolchain` or newer `go` line
       in `go.mod` fails against the image's Go instead of downloading another toolchain.

     The backend pack's "no web framework ..." becomes "the standard library is the
     recommended API style; another is the owner's choice", and its "no `replace` directives
     pointing at local paths" allows a path inside the project (a multi-module layout), so
     the pack and the check agree. The frontend role already allows
     only the approved spec's dependencies (`team/roles/frontend.md`); its skills say the same
     and tie it to the decisions' `packages`.
  5. **Seeds propose, the owner decides.** Each seed manifest (`seeds/<name>.json`) lists the
     decisions it presumes (`"decisions"`: ID, choice, packages). `vesper start --seed` drafts
     them as open decisions marked `"seed": true` in `plan/planning.json`, which the planner
     puts on the recommended set. Every direct dependency a seed has belongs to one of its
     decisions (a test checks each seed's `package.json` and `go.mod` against its manifest),
     so a fresh seeded candidate passes item 4's check once those decisions are accepted. When the planner adds the
     jobs, every job that builds on the seed is listed in each seed decision's `jobs` (so
     P4-T6's `approve` waits for them, as for any decision a job depends on), and `review`
     refuses a plan whose seed decision lists no job while the plan has one. A different
     answer is recorded as usual, and the decision's `packages` become the owner's choice's
     (item 4 reads `packages`, never the seed's original list). The plan's first job then
     adapts the seed and removes the declined choice's packages: `J_COMPONENTS` for a
     frontend seed (`review` takes `J_COMPONENTS` when the plan has it, which P4-T4's
     components-first rule requires of a plan with frontend jobs), otherwise the first job in
     the contract, the job every other job depends on. Every other job, frontend or not,
     depends on that job, directly or through another job, and `review` refuses a plan where
     one does not, since a job that ran first would be sent back over the declined packages
     still in the tree. `review` recognises a declined seed choice by the accepted decision's
     `packages` differing from the seed manifest's. To drop the seed
     altogether the owner starts a new run without `--seed`.
  6. **Revisions.** The new pack file and the changed `owner-decisions` skill change the tech
     lead's revision (its knowledge pack and core skills count toward it): update the
     fixture's `planning.json` `architecture.revision` in the same PR, as P4-T6 and P4-T7
     did.
- **Do not:** decide for the owner, take silence or a delegated default as an answer, or show
  options without their limits and the date they were checked; ask about routine choices;
  weaken `approve`'s refusal while a decision a job depends on is open; present another
  backend language as supported.
- **Acceptance:** tests: the skill names the three levels and the recommended set; every
  capability in `capabilities.md` has two to four options and a recommendation, and the pack
  has valid front matter; a `decisions` entry's `packages` is validated; `submit` sends back a
  candidate that adds an unapproved npm package (in any of the four dependency fields) or a
  direct Go module (naming it), and one that smuggles a package in under an approved name (an
  `npm:` alias, an override or catalog in `pnpm-workspace.yaml`, a `replace` in `go.mod` or
  `go.work` to another module, a changed registry, an added `.pnpmfile.cjs`), through
  `submit` and through `run` (a stand-in worker), in a run with and in one without a contract
  `build` step, before build setup runs, and accepts one whose packages an accepted decision approves (and a
  `workspace:` spec or a Go `replace` to a directory inside the candidate)
  even when `go.mod` gains `// indirect` requires for them (a fixture with a module that has
  dependencies of its own); each seed manifest lists its decisions and covers every direct dependency of its seed, `start --seed` drafts them
  as open, `review` refuses a seed decision with no job once the plan has jobs, and a plan with a declined seed choice where some other job does not depend on the adapting job (review refuses that plan), and `approve`
  refuses until they are recorded; a
  full-depth fixture plan's sheet shows the recommended set and each decision's alternatives.
