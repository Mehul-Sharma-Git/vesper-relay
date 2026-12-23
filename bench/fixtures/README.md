# Stage fixtures (P5-T22)

Frozen inputs for `vesper smoke STAGE`: one stage of Vesper's process, run with a real brain
on a fixed input, judged by the program with a budget. Taken from P4-G's runs (Pocket Todo,
`todo-r2`, and Crumb & Co., the bakery landing page, `bakery-r2`, both approved on 15 Dec 2026 and,
after P5-T12's planner pack moved their digests, again on 23 Dec 2026).

```
<project>/run/                the frozen run: plan/, checks/, seed/ and .vesper.json as approved
<project>/approval/           the owner's approval of run/ (approval.json) and the critique it covers
<project>/accepted/<JOB>/     each job accepted after approval: its snapshot, byte for byte
<project>/known-good/         a tree every approved check passes (the bakery's J_PAGE candidate)
<project>/<stage>/manifest.json
<project>/<stage>/...         the stage's own inputs (a patch, defects.json)
```

The stages after approval (P5-T22b: `worker-components`, `worker-frontend`, `worker-backend`,
`review`, `explore`, `export-ci`) run on an approved run, and a smoke never approves. So each
project carries the owner's own latest approval of its run (23 Dec 2026): `approval.json`
holds the approved digest, the owner's confirmation (macOS dialog), the risks accepted with it,
the check proof and the estimate, and lists the jobs accepted in P4-G (after the approval of
15 Dec 2026; the plan's jobs did not change) with their snapshot
digests; `plan-critique.json` is the critique the approval covers (part of the digest). A smoke
copies the run, puts the critique in place and starts from that approval only when the copy gives
exactly the approved digest, and each accepted snapshot its recorded digest (owner, 20 Dec 2026).
When a change to a role, a knowledge pack, a gate or the plan moves the digest, the smoke refuses:
the owner approves the fixture again (`vesper approve` on a copy prepared from `run/`, with a
critique of the new packet), and its new `approval.json` and `plan-critique.json` replace these.

`manifest.json`:

| Key | Meaning |
| --- | --- |
| `format` | `1` |
| `stage` | `design-round`, `qa-draft`, `critique`, `worker-components`, `worker-frontend`, `worker-backend`, `review`, `explore` or `export-ci` (P5-T13 adds `planner`); also the folder's name |
| `project` | the project folder's name |
| `source` | where the input comes from in P4-G |
| `partial` | `true` when the input comes from P4-G's unfinished output (refreshed after the P4-G re-run) |
| `inputs` | `run` (the frozen run, relative to this folder); `remove` (paths taken out of the copy); `task` (the owner's note for a design round); `timeout`; `strip_checks` and `known_good` (QA starts with no checks and is proven against this tree); `gaps`, `defects`, `review_timeout`, `review_max_turns` (critique); for the stages after approval: `approval` (the approval folder, default `../approval`), `accepted` (the jobs accepted after approval, in order, whose snapshots come from `../accepted/`), `job` (the job the stage runs), `packages` (worker-components: the approved packages Vesper's dependency step must add), `candidate` and `seeded` (review: the clean twin and the patch that seeds its defects; explore: the reference app and its broken variant), `defects`, `review_timeout`, `review_max_turns`, `timeout` (explore's session) |
| `expect` | what the program checks, in a sentence |
| `budget` | `turns`, `wall_seconds` (the brain calls' time) and `weighted_tokens` (cache reads at a tenth), for the whole smoke; going over fails it |

`defects.json` (one format, reused by P5-T4's bench):

```json
{"format": 1, "defects": [{"id": "D1", "where": "plan/contract.json", "also": ["checks/browser.py"],
  "severity": "blocking", "kinds": ["gate-adequacy"], "must_say": ["Layout", "served app"],
  "note": "what the gap is and where P4-G found it"}]}
```

A finding counts for a defect when its path's file is `where` or one in `also`, its severity
matches (when the defect gives one), and its text says one of `must_say` (case ignored). An
exploratory finding names a screen rather than a file, so for `explore` it counts when its text
says one of `must_say` and it has repro steps; a finding the runner could not read never counts.

The stages and their fixtures:

| Stage | Fixture | Passes when |
| --- | --- | --- |
| `design-round` | both | the round's files pass `validate_design` and the artifact checks |
| `qa-draft` | crumb-and-co | the drafted contract validates and every check is proven against `known-good/` |
| `critique` | pocket-todo | every gap of `gaps.patch` is raised; blockers on the clean plan are reported |
| `worker-components` | crumb-and-co (J_COMPONENTS) | the job is accepted with no owner decision, and the tooling decision's packages arrived through Vesper's dependency step |
| `worker-frontend` | crumb-and-co (J_PAGE, on the accepted J_COMPONENTS) | the job is accepted: page gates, then the designer's and code reviews |
| `worker-backend` | pocket-todo (J_API, on the accepted J_COMPONENTS) | the job is accepted: G_API, the Go gates and review |
| `review` | pocket-todo (J_COMPONENTS: the accepted candidate and `seeded.patch`) | every seeded defect is raised; no blocker on the clean twin |
| `explore` | crumb-and-co (J_PAGE: `known-good/` with `broken.patch`) | the variant passes its gates and the session reports its bug with repro steps |
| `export-ci` | crumb-and-co (the accepted J_COMPONENTS) | export succeeds; vesper.ci and vesper.actionlint pass on the exported CI file (no brain) |

Pocket Todo's J_UI (a frontend job against its Go API) gets a `worker-frontend` fixture once the
P4-G re-run accepts a J_API (owner, 20 Dec 2026).

Rules: no `node_modules`, build output or secrets; the owner's answers for these test
projects are part of them. A change to a stage's contract (its shapes, gates or prompts)
updates its fixture in the same PR; `docs/plan/verify-facts.sh` checks every manifest.
The gate scripts and candidates here are kept byte for byte, so `ruff` skips this folder.
