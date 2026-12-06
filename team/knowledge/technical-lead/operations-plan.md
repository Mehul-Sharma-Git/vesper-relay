---
title: Operations plan template (logs, alerts, backups, migrations, recovery, CI/CD)
tags: [operations, logs, alerts, backups, migrations, recovery, ci, cd, deploy, runbook, template]
last_checked: 2026-12-06
sources: [https://sre.google/sre-book/monitoring-distributed-systems/, https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions]
licence: Our own words
---
# Operations plan template

How the app is run once it ships. A full-depth plan for anything hosted carries this in the
architecture artifact (`## Operations`), sized to the app: a personal app on free tiers needs
a page, not a runbook. There is no DevOps agent: the technical lead decides the CI shape here,
the starter seeds carry it, and QA's command gates are its single source (00-context.md, CI).

## Template

```markdown
## Operations
Logs: where they go (the host's log view), what each request logs (request ID, route, status,
duration; never secrets or personal data), how long the host keeps them.
Alerts: what wakes someone, and how: a failing health check, error rate, a free-tier limit
near its cap (hosting.md). For a personal app: the host's email alert on a failed deploy.
Backups: what is backed up, how often, where to, and the last time a restore was tried.
Migrations: run as their own step before the new code serves traffic
(team/knowledge/backend/migrations.md); expand, then contract.
Recovery: the steps to bring the app back after a bad deploy (roll back the service; the
database rolls forward with a repair migration) and after losing the database (restore the
latest backup; say how much data that loses).

### CI/CD
Jobs: which jobs run (lint, test, build, scan) and what each runs: the project's command
gates, word for word, never a second list.
Triggers: one trigger per event (pull_request for checks, push to the main branch for
deploy), with path filters only where a required check cannot go missing.
Caches: what each job caches and its key (the lockfile hash).
Gates: which QA gates run in CI and which only in the sandbox, and why.
Deploy: how a merge reaches the host (the host's Git integration or a deploy job), and what
the owner confirms first (every outward step is human-confirmed, P5-T8).
```

`ci.md` holds the rules the CI/CD section follows. Keep the plan short and true: a line that
says "no alerts on the free tier; the owner checks the dashboard weekly" beats a promise
nobody set up.
