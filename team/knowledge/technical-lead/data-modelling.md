---
title: Data modelling
tags: [database, data model, schema, entities, keys, constraints, indexes, tenancy, time zones, money, soft delete, retention, migrations]
last_checked: 2026-12-06
sources: [https://www.postgresql.org/docs/current/ddl-constraints.html, https://www.postgresql.org/docs/current/indexes.html, https://www.postgresql.org/docs/current/datatype-datetime.html, https://www.sqlite.org/lang_createtable.html]
licence: Our own words; no third-party text quoted
---
# Data modelling

The technical lead owns the data model in the architecture handoff; the backend owns the
schema, migrations and queries that implement it (`team/knowledge/backend/migrations.md`).
The database engine and provider are the project owner's choice (hosting.md). Write the model
so that QA can test it against the real engine.

## Entities and keys

Name each entity, who creates it, and its lifetime. Give every table a surrogate primary key
the database generates (`bigint generated always as identity` in Postgres, `INTEGER PRIMARY
KEY AUTOINCREMENT` in SQLite when ids must never be reused). Expose an opaque public id (a
UUID) when ids appear in URLs that strangers can see. Natural keys (an email, a slug) get a
unique constraint, not the primary key, because they change.

## Constraints hold the invariants

An invariant the code relies on belongs in the database, where every writer obeys it:
`NOT NULL`, `UNIQUE` (with the same case folding the product promises), `CHECK` for ranges
and enums, foreign keys with a chosen `ON DELETE` (cascade, restrict or set null, each a
product decision). Two writers racing past an application check is the bug a constraint
prevents. Name each constraint so the error the API maps it to is stable.

## Indexes from the queries

List the queries each screen and endpoint runs, then index for them: the foreign key on the
many side, the columns in `WHERE` and `ORDER BY` together, a partial index for "active only".
No speculative indexes: each one slows writes. Check with `EXPLAIN` on realistic row counts
from the options memo.

## Tenancy and ownership

Every row that belongs to someone carries the owning column (`user_id`, `account_id`), and
every query filters on it on the server. Decide early whether tenants share tables with an
owner column (the default) or get separate schemas; moving later is a migration of every
table.

## Time zones and money

Store instants as `timestamptz` in UTC (Postgres) or an integer of Unix milliseconds
(SQLite); convert at the edge with the user's zone. Store a wall-clock date ("due on 3 March")
as a `date`, not an instant. Store money as integer minor units with its currency code, never
a float.

## Soft delete and retention

Soft delete (`deleted_at`) only when someone needs undo or an audit; it leaks into every
query and every unique constraint (make them partial). Say how long data is kept and what
deletes it; personal data has a retention the owner states.

## How each choice migrates later

For each decision, say the migration that would change it: adding a column (expand, then
contract), splitting a table, moving to tenant schemas, SQLite to Postgres. A choice whose
migration is a rewrite of every row (ids, time representation, money) is decided now and
recorded in a decision record.
