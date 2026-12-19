# Pocket Todo API contract

Carried over from the 9 Nov 2026 run and the P1-G to P3-G gates, for a Go server (P4-G). What
changed: the static files are the built Vite app, and case folding is defined for Go.

Canonical contract shared by backend, frontend and QA (acknowledged in planning.json).
architecture.md does not repeat it.

## API (JSON; errors are `{"error": "message"}`)
| Method & path | Body | Success | Errors |
|---|---|---|---|
| GET /health | | 200 `{"ok": true}` | |
| GET /api/lists | | 200 `[{"id","name","inbox","active","total","rev"}]`, Inbox first, then by case-folded name | |
| POST /api/lists | `{"name"}` trimmed 1-40 | 201 list | 400 invalid, 409 duplicate |
| PATCH /api/lists/{id} | `{"name"}` | 200 list | 400 invalid or Inbox, 404, 409 duplicate |
| DELETE /api/lists/{id}?rev=N | | 204, its todos removed | 400 Inbox or missing/invalid rev, 404, 409 rev differs |
| GET /api/todos?list=ID&status=all\|active\|done | | 200 `[{"id","listId","title","done"}]` oldest first | 400 bad status, 404 unknown list |
| POST /api/todos | `{"listId","title"}` title trimmed 1-200 | 201 todo (done false) | 400 invalid, 404 unknown list |
| PATCH /api/todos/{id} | `{"done": bool}` | 200 todo | 400, 404 |
| DELETE /api/todos/{id} | | 204 | 404 |
| GET or HEAD `/lists/{id}` (the app's own route for a list) | | `index.html`, the same reply as `/` (the app shows "not found" for an unknown id) | |
| GET or HEAD `/` and any file the built app holds (`/assets/*`, `/favicon.svg`; from `--static`) | | the file, with its type (`text/html`, `text/javascript`, `text/css`, `image/svg+xml`, fonts) | 404 for any other path: no directory listings, no `..` or encoded `..`, no dot-files, nothing outside the static folder; `/api/*` paths never fall through to a file |

- `active` and `total` are todo counts. JSON replies carry `Content-Type: application/json`.
- Wrong input returns 400 and changes nothing: a body that is not a JSON object (for example
  an array, a number or `null`), a `name` or `title` that is not a string, a `listId` that is
  not an integer (`true` and `"1"` are not integers), a `done` that is not `true` or `false`,
  a missing field, or a `rev` that is not digits. A body over 64 KB returns 413.
- A refused request (any 4xx) changes nothing: no record and no `rev`.
- List names are unique after trimming and full Unicode case folding (`cases.Fold()` from
  `golang.org/x/text`, the same folding as Python's `str.casefold()`): "Work" and "WORK",
  "École" and "école", or "Straße" and "STRASSE" are duplicates. A list may be renamed to a
  different casing of its own name ("Work" to "WORK"). The name keeps the casing typed.
- `rev` is a list's revision. It starts at 1 and goes up by one with every successful change to
  the list or its todos: a rename, and a todo add, PATCH (even one that sets the same value)
  or delete.
- Deleting a list sends the `rev` the confirmation dialog showed. The server compares it
  with the stored `rev` and deletes the list with its todos in one transaction; if it
  differs (another device changed the list or its todos), it answers 409 and deletes nothing.
- List and todo ids are never reused, even after a delete.

## Browser safety (no login, so the server refuses what another website could do)
These checks run before any route, for every path and method.
- Every request must carry exactly one `Host` header whose whole value is `localhost`, a
  dotted IPv4 address (`127.0.0.1`) or a bracketed IPv6 address (`[::1]`), optionally
  followed by `:` and a port of digits. Anything else gets 403: no or an empty `Host`, two
  `Host` headers, or values such as `localhost.evil.example`, `127.0.0.1.evil.example`,
  `localhost.`, `a@127.0.0.1` or `127.0.0.1:x`. This stops DNS-rebinding pages.
- POST, PATCH and DELETE: if an `Origin` header is present it must equal exactly `http://` +
  the `Host` header, else 403. So `null`, `https://`, another port (`http://127.0.0.1:3000`),
  the other loopback name (`http://localhost:PORT` when Host is `127.0.0.1:PORT`) and
  `http://HOST.evil.example` are all refused. POST and PATCH need
  `Content-Type: application/json` (parameters such as `charset` allowed), else 415.
  A refused request changes nothing.
- Every response, errors included (400, 403, 404, 413, 415), carries `Content-Security-Policy: default-src 'self'; frame-ancestors 'none'`,
  `X-Frame-Options: DENY` and `X-Content-Type-Options: nosniff`, and no CORS header
  (`Access-Control-Allow-Origin`). So the page cannot be framed by another site, and the
  UI must use no inline script or `<style>` element: the built app's script and CSS files only.
  Setting a style from script through the DOM (`element.style`, React's `style` prop) is allowed;
  a component that injects a `<style>` element is not (some Radix primitives' scroll lock does).
