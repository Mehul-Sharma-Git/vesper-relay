---
title: Free hosting and free hosted databases
tags: [hosting, render, vercel, database, postgres, sqlite, neon, supabase, turso, nile, prisma, aiven, free tier, local disk]
last_checked: 2026-12-06
sources: [https://render.com/docs/free, https://vercel.com/docs/plans/hobby, https://vercel.com/docs/limits, https://vercel.com/legal/terms, https://neon.com/docs/introduction/plans, https://neon.com/faqs/free-plan-limits-and-quotas, https://supabase.com/pricing, https://supabase.com/docs/guides/platform/billing-on-supabase, https://supabase.com/docs/guides/platform/compute-and-disk, https://turso.tech/pricing.md, https://www.thenile.dev/pricing, https://prisma.io/pricing?view=full, https://aiven.io/free-postgresql-database, https://aiven.io/docs/platform/concepts/free-plan]
licence: Our own words; facts from each provider's own pages, checked on the date above
---
# Free hosting and free hosted databases

Use this to help the project's owner choose where the app runs and where its data lives. The
owner decides; Vesper names no default database provider (00-context.md, owner, 5 Dec 2026).
Show two to four options with the limits below, say the date they were checked, recommend one
with its reason, and record the answer as a decision record (`decision-record.md`). Free tiers
change often: if `last_checked` is more than a few weeks old, check the provider's page again
before the owner chooses, and say what changed.

## Default hosts

| Host | Free limits (checked 2026-12-06) | What it means for the design |
| --- | --- | --- |
| Render free web service (Go API) | Spins down after 15 minutes without inbound traffic; the next request wakes it in about a minute. 750 free instance hours per workspace per month, then free services are suspended until the month ends. Render may restart it at any time. **No persistent disk: the filesystem is lost on every redeploy, restart or spin-down.** One instance, no shell, no one-off jobs; background workers and cron jobs are not free. | The API must be stateless and start fast. Keep every byte of data in a hosted database. Expect a cold start on the first request after a quiet spell; no background jobs on the free tier. |
| Render free Postgres | 1 GB. **Expires 30 days after creation**; 14 days' grace to upgrade, then Render deletes it with its data. No backups of any kind, no connection pooling. One free database per workspace. | Never the default and never for data the owner keeps: list it only with this warning, for a demo that may be thrown away. |
| Render free Key Value | In memory only: every restart loses all of its data. | A cache at most, never a store. |
| Vercel Hobby (React site) | **Personal or non-commercial use only** (Terms of Service, section 4). Functions run at most 300 s; 1,000,000 invocations, 100 GB fast data transfer, 1,000,000 CDN requests a month. Going over a limit can mean waiting 30 days before the feature works again. No persistent local disk for functions. | A static site, or a site whose few functions hold no state. A commercial product needs a paid plan or another host: ask the owner. |

## Free hosted databases

None of these is a default. Each row is what the provider's own page said on 2026-12-06;
"not stated" means the page did not say.

| Database | Engine | Storage and compute | Pausing, expiry | Connections | Backups | Regions | Commercial use |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [Neon Free](https://neon.com/docs/introduction/plans) | Postgres | 1 GB per project (20 GB across up to 100 projects); 100 CU-hours per project per month, autoscaling up to 2 CU; 5 GB egress per project | Scales to zero after 5 minutes idle (cannot be turned off), so the first query wakes it; compute is suspended for the rest of the month when CU-hours or egress run out; "none of these limits delete your data" | Not stated on the plan pages | Restore to any point in the last 6 hours (up to 1 GB of change history); 1 manual snapshot; automated backups only on paid plans | Not stated on the plan pages | Not restricted on the plan pages ("prototypes, side projects, and small teams") |
| [Supabase Free](https://supabase.com/pricing) | Postgres (with auth, storage, realtime) | 500 MB database per project; shared CPU, 500 MB RAM; 1 GB file storage; 5 GB egress; 2 active projects | **Paused after 1 week of inactivity**; a paused project is resumed from the dashboard | 60 direct; pooler up to 200 clients (pool size 15); direct connection is IPv6 only, the pooler serves IPv4 | No automatic backups, no point-in-time recovery | Not stated on the pricing page | Not stated |
| [Turso Free](https://turso.tech/pricing.md) | SQLite (libSQL), hosted | 5 GB; 500 million rows read and 10 million rows written a month; 3 GB syncs; 100 databases | No inactivity pause stated; a database is blocked once any monthly limit is exceeded (no overage on Free) | Not stated | Point-in-time restore for 1 day; a deleted database cannot be restored | Not stated on the pricing page | Not stated |
| [Nile Free](https://www.thenile.dev/pricing) | Postgres (multi-tenant) | 1 GB per workspace; 50 million query tokens a month; unlimited databases | "No pauses, always available", no cold start | 500 | None on Free | Any region, one region per database | Not stated ("for prototyping or side projects") |
| [Prisma Postgres Free](https://prisma.io/pricing?view=full) | Postgres | 2 GB; 200,000 operations a month (every query counts); 50 databases | Over the operations limit the databases stop accepting queries until next month (one 24-hour grace), no data deleted; no idle pause stated | 500 pooled, 45 direct per database | None on Free | Not stated | Allowed: "free forever for production apps within its limits" |
| [Aiven Free](https://aiven.io/free-postgresql-database) | Postgres | 1 GB storage, 1 GB RAM, 1 CPU, single node | Powered off after a period of inactivity (a notice is sent first); Aiven may move its cloud or region | Not stated for Free | Daily backups for disaster recovery (retention not stated) | "Selected" regions | Personal or professional, but **not for production workloads** (its FAQ) |

## Choosing with the owner

Ask first: what the data looks like and how big it gets in a year; how many users and where;
whether the app is commercial; whether losing a day of data is acceptable (backups); and how
long the free tier must last. Then:

- **Will be paused or sleep** (Neon scales to zero, Supabase pauses after a week): fine for a
  personal app if a slow first request is acceptable; say so on the decision sheet.
- **No backups on Free** (Supabase, Nile, Prisma, Render): the owner decides whether a nightly
  `pg_dump` the app or the owner runs is enough, or a paid plan is needed.
- **Commercial**: Vercel Hobby forbids it; Aiven Free forbids production; Prisma allows it. A
  provider that does not say is a question for the owner to check before launch, not a yes.
- **SQLite in production**: Turso keeps the SQLite model hosted; a SQLite file on the app's own
  disk does not survive the hosts above.

## Data on local disk

The free hosts above have no persistent disk: a SQLite file, an uploaded file or a JSON file the
app writes next to itself is lost on the next restart, redeploy or spin-down (appendix-b,
finding 15). When the design stores data on local disk, `vesper review` and the plan sheet warn
(builder/planning.py reads the rule below). Then either move the data to a hosted database the
owner chooses, or record in a decision record that the app is never hosted (a laptop or home
server only), so the warning is expected.

The rule: the plan's storage component (`planning.json` `components.storage`) and stack
choice are read in lower case; a `local_disk` phrase there warns unless a `hosted` phrase is
there too (a hosted SQLite such as Turso is not local disk).

```json
{"local_disk": ["sqlite", "local disk", "on disk", "local file", "data file", "json file", "file system",
                "filesystem", "uploads folder", ".db file"],
 "hosted": ["neon", "supabase", "turso", "nile", "prisma postgres", "aiven", "hosted database",
            "managed database", "hosted postgres"]}
```
