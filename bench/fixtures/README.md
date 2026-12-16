# Stage fixtures (P5-T22)

Frozen inputs for `vesper smoke STAGE`: one stage of Vesper's process, run with a real brain
on a fixed input, judged by the program with a budget. Taken from P4-G's runs (Pocket Todo,
`todo-r2`, and Crumb & Co., the bakery landing page, `bakery-r2`, both approved on 15 Dec 2026).

```
<project>/run/                the frozen run: plan/, checks/, seed/ and .vesper.json as approved
<project>/known-good/         a tree every approved check passes (the bakery's J_PAGE candidate)
<project>/<stage>/manifest.json
<project>/<stage>/...         the stage's own inputs (a patch, defects.json)
```

`manifest.json`:

| Key | Meaning |
| --- | --- |
| `format` | `1` |
| `stage` | `design-round`, `qa-draft` or `critique` (P5-T22b adds the worker stages, `review`, `explore`, `export-ci`; P5-T13 adds `planner`); also the folder's name |
| `project` | the project folder's name |
| `source` | where the input comes from in P4-G |
| `partial` | `true` when the input comes from P4-G's unfinished output (refreshed after the P4-G re-run) |
| `inputs` | `run` (the frozen run, relative to this folder); `remove` (paths taken out of the copy); `task` (the owner's note for a design round); `timeout`; `strip_checks` and `known_good` (QA starts with no checks and is proven against this tree); `gaps`, `defects`, `review_timeout`, `review_max_turns` (critique) |
| `expect` | what the program checks, in a sentence |
| `budget` | `turns`, `wall_seconds` (the brain calls' time) and `weighted_tokens` (cache reads at a tenth), for the whole smoke; going over fails it |

`defects.json` (one format, reused by P5-T4's bench):

```json
{"format": 1, "defects": [{"id": "D1", "where": "plan/contract.json", "also": ["checks/browser.py"],
  "severity": "blocking", "kinds": ["gate-adequacy"], "must_say": ["Layout", "served app"],
  "note": "what the gap is and where P4-G found it"}]}
```

A finding counts for a defect when its path's file is `where` or one in `also`, its severity
matches (when the defect gives one), and its text says one of `must_say` (case ignored).

Rules: no `node_modules`, build output or secrets; the owner's answers for these test
projects are part of them. A change to a stage's contract (its shapes, gates or prompts)
updates its fixture in the same PR; `docs/plan/verify-facts.sh` checks every manifest.
The gate scripts and candidates here are kept byte for byte, so `ruff` skips this folder.
