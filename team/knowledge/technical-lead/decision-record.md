---
title: Decision record (ADR) template
tags: [adr, decision record, decisions, supersede, owner, options, template]
last_checked: 2026-12-06
sources: [https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions, https://github.com/joelparkerhenderson/architecture-decision-record, https://adr.github.io/]
licence: Our own words; the format follows Michael Nygard's ADR (idea, not text)
---
# Decision record (ADR) template

One file per decision that later runs must follow: the stack, the framework, the libraries,
the database and its provider, hosting, auth, deployment, and any architecture choice that is
costly to reverse. The owner's decisions are recorded here with the options they were shown.
When the owner accepts the recommended set in one answer, one record may hold the whole set:
one line per decision, each with its options and the owner's answer.

## Where records live

- In the plan: `plan/adr/NNNN-short-title.md` (four digits, lowercase words joined by `-`).
  They are part of the approved plan and its digest.
- In the delivered product: Vesper writes the approved plan's records to `docs/adr/` of the
  exported app (new builds) and adds them to the reviewed patch for the target repository
  (Git runs), so the next run finds them in `seed/docs/adr/`.
- Numbers continue after the highest record already in `seed/docs/adr/`; `vesper review`
  refuses a plan record that reuses one. Never edit an accepted record: write a new one with
  `Supersedes: ADR-NNNN`, which must name a record in `seed/docs/adr/` or `plan/adr/`.
- Later runs follow the records in `seed/docs/adr/` or explicitly supersede them; the plan
  critique checks that.

## Template

`vesper review` checks the title line, the `Status:` line, and the four headings.

```markdown
# ADR-0002: Database: Neon Postgres

Status: accepted
Date: 2026-12-06
Decided by: the owner (owner decision) | the technical lead (architecture)
Supersedes: none

## Context
What forces the decision: the numbers from the options memo, the constraints, and what the
owner said matters (cost, commercial use, backups, how long the free tier must last).

## Options
| Option | Limits (checked 2026-12-06, hosting.md) | For | Against |
| --- | --- | --- | --- |
| Neon Free | 1 GB, scales to zero after 5 min, 6 h restore | Postgres, never deleted | Cold first query |
| Supabase Free | 500 MB, paused after 1 week idle, no backups | Auth included | Weekly pause |
| Turso Free | 5 GB SQLite, 1 day restore | Generous storage | SQLite dialect |

Recommendation: Neon Free, because ... (shown to the owner before they answered).

## Decision
The answer, in one or two sentences, and who gave it: "The owner chose Neon Free on
2026-12-06." Silence is never a choice: an unanswered owner decision stays `Status: proposed`
and the plan says it is open.

## Consequences
What becomes easier and harder, the follow-ups (a migration, a backup job, a variable to set
at deploy), and the trigger that would reopen the decision.
```

`Status` is one of `proposed`, `accepted`, `superseded by ADR-NNNN`.
