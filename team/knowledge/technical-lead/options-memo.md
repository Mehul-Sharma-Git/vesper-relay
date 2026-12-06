---
title: Options memo template (with back-of-envelope numbers)
tags: [architecture, options, tradeoffs, estimate, capacity, users, requests, storage, hosting, template]
last_checked: 2026-12-06
sources: [https://github.com/joelparkerhenderson/architecture-decision-record, https://sre.google/sre-book/software-engineering-in-sre/]
licence: Our own words
---
# Options memo template

At `full` depth the architecture artifact named in `plan/planning.json` (usually
`architecture.md`) holds an options memo under the heading `## Options memo`, with the numbers
first. `vesper review` refuses a full-depth plan whose artifact lacks it or leaves out one of
the four numbers (users, requests, storage, hosting). Its approaches and recommendation are the
same ones `planning.json` records under `options`.

## Template

```markdown
## Options memo

### Numbers
- Users: how many people, how many at once, where (for example "1 owner, 2 devices, one home").
- Requests: a busy minute and a normal day (for example "about 20 a minute at peak, 500 a day").
- Storage: rows or bytes after one year and how fast it grows (for example "5,000 todos, under 2 MB").
- Hosting fit: where it runs and which free-tier limit it meets first (hosting.md), or "not hosted".

### Approaches
| Approach | How it works | Tradeoffs | Fits the numbers? |
| --- | --- | --- | --- |
| A | ... | ... | ... |
| B | ... | ... | ... |

### Recommendation
A, because ... (one or two sentences tied to the numbers and the owner's decisions).
What would make us switch to B: ... (a named trigger, not "if it grows").
```

## Working the numbers

Round hard: one significant figure is enough to tell "fits on a laptop" from "needs a
queue". Derive each number from the product, not from habit:

- Requests from people: users at once × actions a minute. Ten people clicking once every
  ten seconds is one request a second.
- Storage: rows a day × bytes a row × 365. A todo of 200 characters is under 1 KB with its
  row overhead; a million of them is about 1 GB, the size of most free database tiers.
- Hosting fit: compare with `hosting.md` (storage cap, monthly compute hours, spin-down,
  commercial use). Name the limit that bites first and when.

Two or three real approaches, never a straw man. Include the boring one (one process, one
database) and say why it is or is not enough. Recommend; the owner decides when the choice is
theirs (stack, database, hosting), the planner otherwise.
