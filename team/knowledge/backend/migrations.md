---
title: Database migrations
tags: [database, migrations, schema, backup, restore]
last_checked: 2026-12-05
sources: [https://github.com/golang-migrate/migrate/blob/master/MIGRATIONS.md, https://www.postgresql.org/docs/current/backup.html, https://www.sqlite.org/backup.html, https://martinfowler.com/bliki/ParallelChange.html]
licence: Our own words; no third-party text quoted
---
# Database migrations

Schema changes are code: versioned, reviewed, tested against the real engine, and safe to run on
a database that already holds the owner's data.

## Versioned

Each change is a numbered pair of files in `migrations/`: `0003_add_due_date.up.sql` and
`0003_add_due_date.down.sql`. Numbers only grow; a migration that has run anywhere is never
edited, only followed by a new one. The service records the applied version in a table (the
`schema_migrations` convention) and refuses to start against a database newer than it knows.
Run migrations as their own step before the new code serves traffic, not lazily inside a request.

## Reversible or forward-repairable

Every migration is either reversible (its down file restores the previous schema and the data it
can) or forward-repairable: when going back would lose data (a dropped column, a split table), say
so in the migration's header comment and in the plan, and name the follow-up migration that would
repair a bad rollout. Destructive steps go last, in a later release than the code that stopped
using what they remove.

## Expand, then contract

A change old and new code must both survive runs in steps: add the new column or table (nullable
or with a default), deploy code that writes both and reads the new one, backfill in bounded
batches, then make it required and drop the old one in a later migration. Never rename a column
in one step under running code. Check what locks a statement takes on the real engine: adding a
column with a volatile default or building an index without `CONCURRENTLY` can lock a Postgres
table for the whole rewrite.

## Tested

Test each migration up from the previous version with representative data, then down (or the
repair), then up again, against the engine production uses (Postgres in the sandbox, or the SQLite
file format). A test against a mock proves nothing about a migration.

## Backup and restore, tested

Before a migration that changes or removes data, take a backup (`pg_dump` for Postgres, the
SQLite online backup API or `VACUUM INTO` for SQLite) and prove the restore: restore it into a
fresh database and run the service's read tests against it. A backup never restored is a guess.
Record in the operations plan where backups live, how long they are kept, and the restore
command.
