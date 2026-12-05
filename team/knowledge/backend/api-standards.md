---
title: API standards (error shape, pagination, naming, versioning)
tags: [api, openapi, errors, pagination, versioning, naming]
last_checked: 2026-12-05
sources: [https://spec.openapis.org/oas/v3.1.0, https://www.rfc-editor.org/rfc/rfc9110, https://www.rfc-editor.org/rfc/rfc9457, https://google.aip.dev/158]
licence: Our own words; no third-party text quoted
---
# API standards

The rules every JSON API Vesper builds follows, so the frontend, QA's contract tests and the
next job can rely on them. The contract is `api/openapi.yaml` (OpenAPI 3.1): change it first,
then the code, and keep the two the same.

## Error shape

Every error response has the same body, whatever the status:

```json
{"error": {"code": "invalid_text", "message": "text must be 1 to 2000 characters", "request_id": "6f1c..."}}
```

`code` is a stable snake_case identifier the client may branch on, and it is listed in the spec;
`message` is safe to show a user and never carries internal detail (security-baseline.md SB-10);
`request_id` matches the log line. A validation error may add `"fields": {"text": "too long"}`.
Status codes: 400 malformed request, 401 not signed in, 403 not allowed (or a refused cross-origin
write), 404 not found (also for another user's object, so IDs cannot be probed), 409 conflict
(a stale version, a duplicate), 413 body too large, 422 well-formed but invalid, 429 rate
limited, 500 our fault, 503 not ready.

## Pagination

Every list is bounded. Use cursor pagination for lists that grow: `?limit=` (default 20 or 50, a
fixed maximum such as 100) and `?cursor=` (opaque, from the last page), and answer
`{"items": [...], "next_cursor": "..."}` with `next_cursor` absent on the last page. Order by a
stable key with a unique tie-breaker (`created_at DESC, id DESC`), so a page boundary never skips
or repeats an item. Offset pagination only for small, rarely changing lists.

## Naming

Paths are plural nouns in lower case with hyphens (`/api/v1/shopping-lists/{listId}/items`); the
verb is the HTTP method, and an action that is not create, read, update or delete is a sub-resource
(`POST /orders/{id}/cancel`). JSON fields are snake_case; timestamps are RFC 3339 strings in UTC
ending in `Z`; IDs are strings when they are not small integers; enums are lower-case strings.
Each operation has an `operationId` in camelCase: the generated client uses it as the name.

## Versioning

The major version is in the path (`/api/v1/`). Within a version, only additive changes: a new
endpoint, a new optional field, a new error code the client can treat as a generic error. Removing
or renaming a field, making an optional field required, changing a type or a status code is a
breaking change: it goes to the planner, and ships as `/api/v2/` beside v1 until no client uses
v1. `info.version` in the spec follows semantic versioning.

## Requests

JSON bodies only, `Content-Type: application/json`, unknown fields refused, every field validated
(type, length, range, format). Idempotent creates take an `Idempotency-Key` header when a retry
could duplicate a side effect (a payment, an email).
