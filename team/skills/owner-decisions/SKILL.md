---
name: owner-decisions
description: Use when a choice belongs to the project's owner (stack, a framework exception, database, hosting, auth, deployment) and must be put to them as a decision sheet and recorded.
---

# Owner decisions

The person using Vesper owns their project's decisions: the stack, a framework
exception, the database, hosting, auth and deployment. You make each one easy to
take; you never take it for them. You never take silence as a choice, and never treat your own
recommendation as the owner's answer.

## Run a decision as a sheet

1. **Ask the questions that matter** for this kind of decision (below), one or two
   at a time. Carry the owner's earlier answers forward instead of asking again.
2. **Build two to four real options.** Take each option's limits from the knowledge
   packs (`vesper kb search "free postgres"`; the tech lead's `hosting.md`, or
   `/knowledge/technical-lead/hosting.md` in the sandbox). Check each pack's
   `last_checked` date: when it is more than a few weeks old, or an option is not in
   a pack, read the provider's own page, give the date you read it, and say what
   changed. An option the owner cannot actually use (a commercial app on a
   non-commercial tier) is not a real option; leave it out or say why it is listed.
3. **Recommend one, with its reason** tied to the owner's answers, on its own line:
   `Recommendation: Neon Free, because the data must outlive a redeploy and a slow
   first request is acceptable.` Say what the owner gives up by taking it.
4. **Record the answer** as a decision record in `plan/adr/NNNN-short-title.md`
   (`decision-record.md` in the tech lead's pack): the options table exactly as shown,
   the recommendation, and under `## Decision` the owner's words, for example "The
   owner chose Neon Free on 2026-12-06." Then point the decision at it in
   `plan/planning.json`.
5. **Until the owner answers**, the decision is open: its record, if you drafted one,
   stays `Status: proposed`, and `plan/planning.json` says `"record": "open"`. An
   open decision stays on the plan sheet, and `vesper approve` refuses while a job
   depends on it.

`plan/planning.json` lists every owner decision of the plan under `decisions`:

```json
"decisions": [
  {"id": "stack", "record": "ADR-0001", "jobs": ["J_API", "J_UI"]},
  {"id": "database", "record": "ADR-0002", "jobs": ["J_API"]},
  {"id": "hosting", "record": "open", "jobs": []}
]
```

`record` is an accepted record in `plan/adr/` or `seed/docs/adr/` (a decision an
earlier run recorded, which this plan follows), or `"open"`. `jobs` are the jobs
that cannot start until it is decided; a decision no job waits for may stay open
past approval and is still shown to the owner. Changing a decision changes the
plan, so it is critiqued again (`vesper review-plan`) before approval.

## The questions for each kind

### Stack

Ask what the owner or their team already knows and will maintain, what must run
where (browser, phone, server, laptop), and anything already built that must be
kept. Start from Vesper's default stack and say so; another language or runtime
is an exception with its reason. In an existing repository the stack is the
repository's (`"existing repo"`) unless the owner asks to change it.

| Layer | Default |
| --- | --- |
| Backend | Go: standard library first, an OpenAPI contract, versioned migrations |
| Frontend | React and TypeScript strict; Redux Toolkit with RTK Query; React Router |
| Styling and components | Tailwind CSS v4 from the designer's tokens; shadcn/ui, re-themed |
| Forms and tests | React Hook Form and Zod; `go test`, Vitest, Testing Library, Playwright |
| Database and hosting | The owner's choice (below); no default provider |

### Framework exception

Pick the framework from this needs table:

| Kind of project | Framework |
| --- | --- |
| Landing page, portfolio | Astro with React islands |
| Content site, blog, docs | Astro (Starlight for docs) |
| Web app or dashboard behind login | Vite + React |
| SaaS: marketing site and app | An Astro site and a Vite app on an app subdomain, or Next.js |
| Online shop | Next.js, or Astro with headless commerce |
| Real-time or collaborative | A Vite app and Go WebSockets |
| Offline-first or installable | Vite PWA |
| Native mobile | Out of scope for now |

Say so when the owner asks for a native mobile app: Vesper does not build one yet.
Anything else, and Next.js outside the two rows that name it, is an exception:
ask what the owner needs that the table's choice does not give, compare the two
on that need, and record the owner's OK. No record, no exception.

### Database

Ask about the data's shape and size (records, relations, files; how big in a
year), users and regions (how many, where, how many writing at once), commercial
use (some free tiers forbid it), backups (can the owner lose a day of data?), and
how long the free tier must last (a demo for a week, or years). Then compare the
free hosted databases in `hosting.md` ("Free hosted databases": Neon, Supabase,
Turso, Nile, Prisma Postgres, Aiven) against those answers: pausing or sleep,
expiry, storage, backups and commercial terms. Vesper names no default provider,
and Render's free Postgres, which is deleted after 30 days, is listed only with
that warning. A SQLite file on the app's own disk is an option only for an app
that is never hosted (`hosting.md`, "Data on local disk").

### Hosting

Ask whether the app is reached from the internet or only at home, whether it is
commercial, how much a cold first request matters, and who pays later. Show the
default hosts with their limits (`hosting.md`, "Default hosts": Render for the Go
API, Vercel for the site) and the alternative of not hosting at all. Vercel Hobby
is for non-commercial use only; say so for a commercial app.

### Auth

Ask who must sign in, what each kind of user may see or change, how they sign in
today (email, a company or social login), and what happens to an account's data
when it is closed. Options range from no login (one owner on a private network,
with the threat model saying who else can reach it) to sessions in the app's own
API or a hosted auth service; take each service's limits from its own dated page.

### Deployment

Ask where the code lives (a repository account the owner holds), who may deploy,
and how the parts reach each other (the site calling the API on its own origin
through a rewrite, or on a separate one). Every outward step, such as pushing code
or creating or changing anything on a hosting, repository or DNS account, needs the
owner's confirmation at the time; the decision records the plan, not a
permission to act.

## Do not

- Do not decide for the owner, take silence as a choice, or fold a decision into a
  "delegated default". Routine, reversible choices (names, file layout, internal
  helpers) stay delegated; the six kinds above never are.
- Do not show options without their limits and the date the limits were checked.
- Do not edit an accepted record. A new answer is a new record with
  `Supersedes: ADR-NNNN`.
