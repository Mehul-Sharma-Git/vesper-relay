---
title: Component decision table (cache, queue, CDN, realtime, search, storage)
tags: [architecture, components, cache, queue, cdn, realtime, search, storage, scale, trigger, template]
last_checked: 2026-12-06
sources: [https://martinfowler.com/bliki/MonolithFirst.html, https://boringtechnology.club/]
licence: Our own words
---
# Component decision table

Every full-depth architecture decides six components, each **now**, **later** with the trigger
that brings it in, or **no**. The table sits in the architecture artifact under
`## Components`, and the same decisions are recorded in `planning.json` `components`.
`vesper review` refuses a full-depth plan whose artifact lacks the heading or leaves a
component out of it.

## Template

```markdown
## Components
| Component | Decision | Why, or the trigger that brings it in |
| --- | --- | --- |
| Cache | no | Every read is one indexed query under 5 ms |
| Queue | later | When a request must wait on email or payment (over 1 s) |
| CDN | now | Static site on Vercel serves through its CDN |
| Realtime | later | When the owner wants another device's change without reloading |
| Search | no | Lists stay under 1,000 items; filter in SQL |
| Storage | now | Neon Postgres, chosen by the owner (ADR-0002) |
```

## Simple now, scale later

The default answer is **no** or **later**. Each component added now costs code, a failure
mode, a bill and something to monitor. Bring one in when a named trigger is hit, measured
against the options memo's numbers:

| Component | Typical trigger | First step when it fires |
| --- | --- | --- |
| Cache | A hot read costs more than its latency budget, or the database is the bottleneck | HTTP caching headers; then an in-process cache with a short TTL; a shared cache last |
| Queue | Work outlives the request (email, image processing, retries to a third party) | A jobs table polled by the API; a hosted queue when that cannot keep up |
| CDN | Static assets or public pages served to people far from the server | The static host's CDN (Vercel includes one) |
| Realtime | People must see each other's changes without reloading | Polling with ETags; then server-sent events; WebSockets for two-way |
| Search | Text search over more rows than a `LIKE` can scan in budget | Postgres full-text search; a search service last |
| Storage | Any data that must survive a restart | A hosted database the owner chooses (hosting.md); files in object storage, never local disk on a free host |

Boring technology wins ties: the standard library, one process, one Postgres. A trigger is a
number or an event someone can observe ("p95 over 300 ms", "first paying customer"), not
"when we grow".
