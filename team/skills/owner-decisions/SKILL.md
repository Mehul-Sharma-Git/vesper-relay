---
name: owner-decisions
description: Use when a choice belongs to the project's owner (stack, framework, Go API style, the libraries for each capability, database, hosting, auth, deployment) and must be put to them as a recommended set on a decision sheet and recorded.
---

# Owner decisions

The person using Vesper owns every material choice in their project: the stack, the
framework, the Go API style, the libraries for each capability the project needs, the
database, hosting, auth and deployment. They may not know a choice exists, so you ask;
doing it or not is their decision. You make each one easy to take; you never take it for
them. You never take silence as a choice, and never treat your own recommendation as the
owner's answer.

## Three levels, all the owner's

1. **The stack**: the language of each part. Go first: Vesper has packs, skills, a seed and
   gates for a Go API and a React frontend. Another backend language is offered only as an
   honest exception: "possible, but Vesper has no tooling for it yet".
2. **The framework**, always, not only for an exception: the needs table below gives the
   recommendation, never the choice. For a Go API, also the **API style**: the standard
   library (recommended), chi, Gin or Echo.
3. **The libraries, per capability the project needs**: state and server data, forms and
   validation, routing, styling, components, animation, charts, tables, dates, i18n, tests
   and tooling (test runners, linters, formatters, Storybook), data access (`database/sql`,
   sqlc or an ORM), migrations, payments, email, file uploads, maps, realtime. Discovery finds
   which capabilities apply from the kind of project and its features; ask only those. The
   options, their limits and the recommendation for each are in the tech lead's capability
   catalogue (`capabilities.md`, `/knowledge/technical-lead/capabilities.md` in the sandbox).

Routine, reversible choices (names, file layout, internal helpers) stay delegated.

## The recommended set

Open the decision sheet with one recommended set: every decision of the plan, each with its
recommended option. Under each line list the alternatives and their limits. The owner accepts
the whole set in one answer or can change any line. Either way each line is the owner's answer:
record it with the owner's words, as one decision record per decision, or one record for the
accepted set that lists every line. When there is no sensible recommendation for a line (the
database provider, which Vesper never defaults), the line says so and asks.

## Run a decision as a sheet

1. **Ask the questions that matter** for this kind of decision (below), at most three in a
   round. Word each one as the planner's `question-design.md` says: plain words, why it
   matters, the recommendation first, the consequence of each option, no leading wording.
   Carry the owner's earlier answers forward instead of asking again.
2. **Build two to four real options.** Take each option's limits from the knowledge
   packs (`vesper kb search "free postgres"`; the tech lead's `hosting.md` and
   `capabilities.md`, or `/knowledge/technical-lead/` in the sandbox). Check each pack's
   `last_checked` date: when it is more than a few weeks old, or an option is not in
   a pack, read the provider's own page, give the date you read it, and say what
   changed. Score a library the catalogue lacks with `library-rubric.md`. An option the
   owner cannot actually use (a commercial app on a non-commercial tier) is not a real
   option; leave it out or say why it is listed.
3. **Recommend one, with its reason** tied to the owner's answers, on its own line:
   `Recommendation: Neon Free, because the data must outlive a redeploy and a slow
   first request is acceptable.` Say what the owner gives up by taking it. "You decide" is the
   owner accepting the recommendation they were shown: record it in their words. A line with no
   recommendation stays open.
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
  {"id": "stack", "record": "ADR-0001", "jobs": ["J_API", "J_UI"],
   "recommended": "Go API and React with TypeScript strict", "alternatives": ["Go API and static pages"]},
  {"id": "forms", "record": "ADR-0001", "jobs": ["J_UI"],
   "recommended": "React Hook Form and Zod", "alternatives": ["TanStack Form and Zod"],
   "packages": ["react-hook-form", "zod", "@hookform/resolvers"]},
  {"id": "api-style", "record": "ADR-0001", "jobs": ["J_API"], "recommended": "The standard library",
   "alternatives": ["chi", "Gin", "Echo"], "choice": "chi", "packages": ["github.com/go-chi/chi/v5"]},
  {"id": "hosting", "record": "open", "jobs": []}
]
```

`record` is an accepted record in `plan/adr/` or `seed/docs/adr/` (a decision an
earlier run recorded, which this plan follows), or `"open"`. `jobs` are the jobs
that cannot start until it is decided; a decision no job waits for may stay open
past approval and is still shown to the owner. `recommended` and `alternatives` (one
to three) are the line on the recommended set; `choice` is the owner's answer once
recorded, when it differs from the recommendation. Changing a decision changes the
plan, so it is critiqued again (`vesper review-plan`) before approval.

## Approved packages

A library decision lists in `packages` every package it approves, with its companions
(`@types/*`, plugins, code generators), so a worker never asks about those separately; the
catalogue gives each option's packages. The components decision's `packages` covers the
registry dependencies of every entry in the designer's `components.json` (shadcn's
`@radix-ui/react-*`, `lucide-react`, Kokonut's and Bklit's, and `react-aria-components` for
`source: "react-aria"` entries), so `J_COMPONENTS` is not sent back for a routine component. A
registry other than the public npm registry is approved by listing it in a decision's
`registries`.

For every candidate, before build setup and the gates, the runner reads the files a package
manager reads (`package.json`, `pnpm-workspace.yaml`, `.npmrc`, `.yarnrc.yml`, `go.mod`,
`go.work`; an added or changed `.pnpmfile.cjs` is sent back) and sends the candidate back for
any direct dependency, alias, override, catalog entry, `replace` or registry that no
accepted decision approves. Transitive dependencies (lockfiles, `// indirect` requires) are
not checked: choosing Gin or pgx brings their own dependencies with it. A worker who needs a
package the decisions lack asks the planner, who puts it to the owner.

## Seeds propose, the owner decides

`vesper start --seed NAME` drafts the seed's choices (its manifest's `decisions`) as open
decisions marked `"seed": true` with the seed's choice as `recommended` and its `packages`.
Put them on the recommended set like any other line, and list in each one's `jobs` every job
that builds on the seed: `vesper review` refuses a seed decision with no job while the plan
has one, and a plan that drops one. A seed's packages are approved only while the seed
decision that brings them is accepted, and only the packages it now lists.

When the owner answers a seed line differently, record the answer as usual and set the
decision's `packages` to the owner's choice's. The plan's first job then adapts the seed and
removes the declined choice's packages: `J_COMPONENTS` in a plan that has it (a frontend
seed), otherwise the first job in the contract. Every other job, frontend or not, depends on
that job, directly or through another job; `review` refuses a plan with a declined seed
choice where one does not. `review` recognises a declined choice by its accepted `packages`
differing from the seed manifest's. To drop the seed altogether, start a new run without
`--seed`.

## The questions for each kind

### Stack

Ask what the owner or their team already knows and will maintain, what must run
where (browser, phone, server, laptop), and anything already built that must be
kept. Recommend Vesper's default stack (below), and say what each line gives the project;
another language or runtime is offered as an exception with its reason and with what Vesper
cannot do for it yet. In an existing repository the stack is the repository's (`"existing
repo"`) unless the owner asks to change it.

| Layer | Recommended |
| --- | --- |
| Backend | Go: standard library first, an OpenAPI contract, versioned migrations |
| Frontend | React and TypeScript strict; Redux Toolkit with RTK Query; React Router |
| Styling and components | Tailwind CSS v4 from the designer's tokens; shadcn/ui, re-themed |
| Forms and tests | React Hook Form and Zod; `go test`, Vitest, Testing Library, Playwright |
| Database and hosting | The owner's choice (below); no default provider |

### Framework

Ask what kind of project it is and what it must do that a page cannot (sign-in, live data,
offline use, a shop). Recommend from this needs table, show one to three alternatives with
what each gives up, and record the owner's choice:

| Kind of project | Recommended framework |
| --- | --- |
| Landing page, portfolio | Astro with React islands |
| Content site, blog, docs | Astro (Starlight for docs) |
| Web app or dashboard behind login | Vite + React |
| SaaS: marketing site and app | An Astro site and a Vite app on an app subdomain, or Next.js |
| Online shop | Next.js, or Astro with headless commerce |
| Real-time or collaborative | A Vite app and Go WebSockets |
| Offline-first or installable | Vite PWA |
| Native mobile | Out of scope for now |

Next.js outside the two rows that name it is never the recommendation; when the owner wants
it, compare it with the table's choice on what the owner needs, and record the answer.

### API style

For a Go API: the standard library (`net/http` routes by method and path), chi, Gin or Echo,
from the catalogue's "API style (Go)". Recommend the standard library unless the owner's
answers name a need it does not meet, and record the answer with the packages it approves.

### Libraries

For each capability that applies, take the options and the recommendation from
`capabilities.md`, ask the one or two questions that change the answer (does the product show
charts? in how many languages?), and put the line on the recommended set with its packages.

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

- Do not decide for the owner, take silence or a delegated default as an answer, or fold
  a material choice into a "delegated default". Routine, reversible choices (names, file
  layout, internal helpers) stay delegated; the kinds above never are.
- Do not show options without their limits and the date the limits were checked.
- Do not ask about routine choices, or present another backend language as supported.
- Do not edit an accepted record. A new answer is a new record with
  `Supersedes: ADR-NNNN`.
