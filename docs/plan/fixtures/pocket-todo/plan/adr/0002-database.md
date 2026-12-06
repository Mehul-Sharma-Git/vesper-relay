# ADR-0002: Database: one SQLite file on the laptop

Status: accepted
Date: 2026-12-06
Decided by: the owner (owner decision)
Supersedes: none

## Context
The data is a few thousand todos at most, for one owner, on the owner's laptop (D3). It must
survive a restart of the server. The app is not hosted, so the free hosts' lack of a persistent
disk does not apply today; it would if the app were ever hosted (hosting.md, "Data on local
disk").

## Options
| Option | Limits (checked 2026-12-06, team/knowledge/technical-lead/hosting.md) | For | Against |
| --- | --- | --- | --- |
| SQLite file on the laptop | The laptop's disk; no service limits | No account, no network, Python's sqlite3 | Lost if the app moves to a free host; backups are the owner's own |
| Neon Free (hosted Postgres) | 1 GB per project; scales to zero after 5 minutes idle; 6 hours of restore | Survives hosting; restore window | An account and the internet for a home-only app; a cold first query |
| Supabase Free (hosted Postgres) | 500 MB; paused after 1 week of inactivity; no backups | Auth and storage included | Weekly pause; an account; no backups on Free |
| Turso Free (hosted SQLite) | 5 GB; 500 million rows read and 10 million written a month; 1 day of restore | Keeps the SQLite model | An account and the internet; a libSQL client instead of sqlite3 |

Recommendation: the SQLite file on the laptop, because the owner chose no hosting and no
accounts (D3) and it needs nothing beyond Python. If the app is ever hosted, move to a hosted
database first.

## Decision
The owner chose one SQLite file on the laptop, never hosted (D3), with the options above shown.

## Consequences
`vesper review` shows the hosting pack's local-disk warning for this plan; it is expected while
the app is never hosted. Backups are the owner's copy of the database file. Hosting the app
reopens this decision: a new record chooses a hosted database and supersedes this one.
