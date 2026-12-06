# ADR-0003: Hosting: not hosted, the owner's laptop on home Wi-Fi

Status: accepted
Date: 2026-12-06
Decided by: the owner (owner decision)
Supersedes: none

## Context
One owner, a phone and a laptop on the same home Wi-Fi (D1, D3). The app is personal and not
commercial. The owner wants no accounts and nothing to pay for or look after. A slow first
request is acceptable; losing todos is not.

## Options
| Option | Limits (checked 2026-12-06, team/knowledge/technical-lead/hosting.md) | For | Against |
| --- | --- | --- | --- |
| Not hosted: the laptop runs `server.py`; the phone uses it over home Wi-Fi | Only while the laptop is on and on the same network; the OS firewall must allow the port | No account, no cost, data stays on the laptop | Not reachable away from home; anyone on that Wi-Fi can use it (A9) |
| Render free web service for the API, Vercel Hobby for the page | Render spins down after 15 minutes idle (about a minute to wake), 750 instance hours a month, no persistent disk; Vercel Hobby is for non-commercial use | Reachable anywhere | Needs a hosted database (ADR-0002 reopens), login, TLS and two accounts, which the owner excluded (D3) |

Recommendation: not hosted, because the owner wants no accounts or hosting (D3), the app is used
only at home, and the SQLite file stays on the laptop (ADR-0002).

## Decision
The owner chose not to host the app on 9 Nov 2026 (D3) and confirmed it on 2026-12-06 with the
options above shown: the laptop runs it, the phone reaches it over home Wi-Fi.

## Consequences
No deployment, accounts or running cost. The app works only while the laptop is on. Hosting it
later reopens this decision and the database (ADR-0002), and needs login before it leaves the
home network.
