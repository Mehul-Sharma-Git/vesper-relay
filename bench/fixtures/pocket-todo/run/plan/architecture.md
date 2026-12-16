# Architecture

Pocket Todo on Vesper's default stack (P4-G): a Go API on the standard library with SQLite on the
laptop, and a React app (Vite, TypeScript strict) that the same Go program serves from the same
origin. The product is unchanged from the Python version (product.md, decisions.md); the API is in
api-contract.md (canonical) and is not repeated here. Every library named below is a line on the
recommended set (ADR-0004); nothing else may be added.

## Options memo

### Numbers
- Users: one owner with two devices (a laptop and a phone) on the home Wi-Fi.
- Requests: a few a minute, about 20 a minute at the busiest (adding a batch of todos).
- Storage: hundreds of todos, a few thousand after a year: well under 1 MB of SQLite.
- Hosting fit: not hosted (D3, ADR-0003): the laptop runs it. If it is ever hosted, the free hosts
  lose a file on local disk (team/knowledge/technical-lead/hosting.md), so storage moves to a hosted
  database first (ADR-0002).

### Approaches
| Approach | Tradeoffs | Fits the numbers? |
| --- | --- | --- |
| One Go program on the laptop: the API, SQLite and the built React app on one origin | Shared by phone and laptop on the home Wi-Fi with no hosting or login; one origin keeps the browser-safety rules simple (no CORS); works only while the laptop is on; needs Go and pnpm to build | Yes, by a wide margin |
| Go API and the React app on two origins (Vite's server in front) | The frontend reloads quickly while building; two ports, CORS and an Origin allow-list for a home app, and two processes to start | Yes, but more moving parts for no user benefit |
| Hosted app with login | Reachable anywhere; needs hosting, accounts and TLS, which the owner excluded | Yes, but out of scope (D3) |

### Recommendation
One Go program on the laptop serving the API and the built app, because one origin keeps the rules
that stop other websites (api-contract.md, "Browser safety") exactly as the owner approved them, and
one SQLite file holds years of todos. What would make us switch: the owner wants the app away from
home, which reopens ADR-0002 and ADR-0003.

## Components
| Component | Decision | Why, or the trigger that brings it in |
| --- | --- | --- |
| Cache | no | Every read is one small indexed query |
| Queue | no | Nothing outlives a request |
| CDN | no | A few static files served by the same program on the home network |
| Realtime | later | When the owner wants a change on one device to show on the other without a reload (Server-Sent Events on the standard library, the catalogue's recommendation) |
| Search | no | Lists stay short; the filter runs in SQL |
| Storage | now | One SQLite file on the laptop (ADR-0002) |

## Repository layout
- The Vite app is the repository root, as the `vite-app` seed lays it out (`src/`, `e2e/`,
  `.storybook/`, `package.json`, `pnpm-lock.yaml`). The seed's demo pieces that Pocket Todo does not
  use (the sign-up form, its page and route, `vercel.json`) are removed by J_COMPONENTS (components)
  and J_UI (pages and routes).
- The Go server is its own module in `server/` (`server/go.mod`, module `pockettodo`,
  `server/cmd/pocket-todo/`, `server/internal/...`, `server/migrations/`). It is kept out of the root
  so the Go tools never walk `node_modules/` (some npm packages ship `.go` files), and the Go gates run
  inside it (`go -C server ...` or `cd server && ...`; QA sets the exact commands).
- `.github/workflows/ci.yml` (from the seed) runs every command gate of the contract word for word,
  the Go ones included (team/knowledge/technical-lead/ci.md); J_API adds the Go steps.

## Launch
From the repository root: `pnpm build`, then `go -C server run ./cmd/pocket-todo --db PATH
[--addr 127.0.0.1:8742] [--static ../dist]`, or the built binary. `--db` is required (the README
suggests `~/pocket-todo.sqlite3`, outside the repository; `.gitignore` lists `*.sqlite3*`). `--addr`
defaults to `127.0.0.1:8742` (its own port, not the common 8080: A13); port 0 picks a free port.
`--static` is the built app's folder, resolved against the working directory, default `../dist`
(`go -C server` makes the working directory `server/`, so the default is the root's `dist/`); a Go
test covers the default. A missing folder serves the API alone and answers 404 for app paths. The
server holds an exclusive lock on `PATH.lock` (`flock`) and refuses to start while another server
holds it (C8). After binding,
print exactly one line `READY http://HOST:PORT` to standard output and flush. Creates the schema
and the Inbox list on first start. Logs are `log/slog` JSON lines on standard error, never a todo
title or list name.

## Data
- lists(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, fold TEXT UNIQUE (the case-folded name,
  `cases.Fold()`), inbox INTEGER 0/1, rev INTEGER)
- todos(id INTEGER PRIMARY KEY AUTOINCREMENT, list_id FK ON DELETE CASCADE, title TEXT,
  done INTEGER, created INTEGER)
- Migrations are numbered up and down SQL files in `server/migrations/`, applied at start by the
  migrations line of the recommended set.
- Existing data (ADR-0004: start fresh): a missing or 0-byte `--db` file is created, and the first
  migration sets `PRAGMA application_id = 0x50544F44` ("PTOD"), the app's identity mark. Any other file
  must carry that mark (checked before goose runs) and hold goose's version table whose applied versions are all this app's own migrations (older ones are
  migrated up; an unknown version, another tool's goose table or a version newer than the last
  migration is refused), otherwise the server exits non-zero before
  printing READY, names the file in its message and leaves it unchanged (a Python-era file, another
  SQLite database, a file that is not SQLite). G_API asserts all of these.
- Data access through `database/sql` with the SQLite driver on the recommended set and SQL written
  by hand with placeholders, never built from strings. One `*sql.DB` with a 5 s busy timeout and
  `foreign_keys` on for every connection (set in the driver's DSN, so a pooled connection never
  lacks it). Each write runs in one immediate transaction (`BEGIN IMMEDIATE`, the driver's
  `_txlock=immediate`), so a todo change and its list's `rev` change commit together, and
  simultaneous writes from two devices wait instead of failing.
- The process sets its file-creation mask to owner-only (`syscall.Umask(0o077)`) before opening the
  database, so the database and its journal files are readable and writable by the owner only.

## Server
- `net/http` with `http.ServeMux` method and path patterns (`GET /api/lists`,
  `DELETE /api/lists/{id}`); one middleware applies the browser-safety rules before any route, for
  every path and method, and sets the security headers on every reply, errors included.
- Request bodies are read through `http.MaxBytesReader` (64 KB, 413) and decoded with
  `json.Decoder` into `json.RawMessage` fields that are type-checked by hand, so `true`, `"1"` and
  `null` are refused where the contract wants an integer, and an unknown or doubled field changes
  nothing.
- `http.Server` with read-header, read, write and idle timeouts, so a client that stalls mid-body
  cannot hold the server (A8); one goroutine per request, so the other device is still served.
- The static handler serves only files inside `--static` (`os.Root` or an equivalent that refuses
  `..`, symlinks out and dot-files), `index.html` for `/` and `/lists/{id}`, and never lists a
  directory.
- An OpenAPI description of api-contract.md in `server/api/openapi.yaml` (go-delivery skill), which
  the frontend's RTK Query endpoints follow.

## Frontend
- React and TypeScript strict on Vite, with the libraries of the recommended set: Redux Toolkit and
  RTK Query for server data (one API slice, tags per list, no automatic retry of a write), React
  Router with `/` (Inbox) and `/lists/:id`, Tailwind CSS v4 from the designer's tokens
  (`tokens.json` through `scripts/theme.mjs`), and shadcn/ui components re-themed, as the designer's
  `components.json` lists them.
- The content-security policy forbids inline script and `<style>` elements (api-contract.md). Any
  component that injects a `<style>` element (Radix's scroll lock in Dialog, Sheet or Popover) is
  replaced by one that does not, or configured not to; G_BROWSER fails on a CSP violation in the
  console.
- The two-device behaviours in design.md (409 and 404 handling, the draft kept, the status region)
  live in one place, the API slice's error handling, so every action announces the same way. Every
  write button is busy (`aria-disabled`, no second request) while its request is in flight.
- The delete dialog captures the list's `rev` and todo count when it opens and sends that `rev`, whatever
  the cache holds by the time Delete is pressed; the app does not refetch on focus or reconnect while the
  dialog is open (RTK Query's `refetchOnFocus`/`refetchOnReconnect` stay off, or the dialog keeps its
  captured values). G_BROWSER fires focus, visibility and online events with the dialog open.
- RTK Query endpoints are written by hand from `server/api/openapi.yaml` (no code generator: none is
  on the recommended set); J_UI updates the seed's note in `src/api/base.ts` that says otherwise,
  and the Vite dev proxy forwards `/api` to `http://127.0.0.1:8742` without stripping the prefix.
- End-to-end tests (APP_E2E) run against the real server: `playwright.config.ts`'s web server builds
  the app and starts `go -C server run ./cmd/pocket-todo --db <temp file> --addr 127.0.0.1:<port>
  --static ../dist`; no test mocks the API.
- Components first: J_COMPONENTS builds every component, variant and state in
  `plan/design/components.json` as Storybook stories in `src/components/`; the pages (J_UI) use only
  those components.

## Reachability (who and what can reach the app)
| # | Actor or channel | Could read or change | Handling | Gate |
|---|---|---|---|---|
| A1 | The owner's browser, laptop or phone, at `localhost` or the laptop's IP | everything | intended use | G_API, G_BROWSER |
| A2 | Another website in the owner's browser sending a form or `fetch` | write todos and lists | Origin must match, writes need a JSON body (403, 415) | G_API |
| A3 | Another website that rebinds its own host name to the laptop | read and write | `Host` must be `localhost` or an IP (403) | G_API |
| A4 | Another website reading the JSON | read todos | no CORS header, so the browser blocks the read | G_API |
| A5 | Another website framing the page to trick a click | delete or change | `frame-ancestors 'none'`, `X-Frame-Options: DENY` | G_API |
| A6 | A todo title or list name containing markup or script | run script in the app | React renders text (no `dangerouslySetInnerHTML`), CSP `default-src 'self'` | G_BROWSER |
| A7 | A request for any other path (`/server/`, `/../`, the database, `.env`, `/assets/../`) | read server files | only files inside `--static` and the app routes are served (404) | G_API |
| A8 | An oversized, malformed or stalled body | crash, hold or exhaust the server | 64 KB limit (413), JSON validation (400), server timeouts, one goroutine per request | G_API |
| A9 | Other devices on the home Wi-Fi when started with `--addr 0.0.0.0:PORT` | everything | proposed risk (D3): no login in v1; loopback is the default | none: proposed risk |
| A10 | Other accounts on the laptop | the database file | the database and journal files are owner-only (mode 600) | G_API |
| A11 | Any program or account on the laptop using the loopback port | everything, like the owner's browser | proposed risk: no login in v1; a local program can do what the owner can | none: proposed risk |
| A12 | Someone on the home network watching or flooding traffic (with `--addr 0.0.0.0:PORT`) | read todos in transit (plain HTTP); slow the app | proposed risk: outside the threat model (decisions.md); no TLS in v1 | none: proposed risk |
| A13 | Another web app the owner ran earlier on the same address and port (its service worker or cached files) | run its code on the app's origin | proposed risk: outside the threat model; Pocket Todo's default port is its own (8742), not the common 8080 | none: proposed risk |
| A14 | A compromised or typo-squatted npm or Go package | run code at build time or in the browser | only packages an accepted decision approves (the runner's dependency check), lockfiles committed, `GO_VULN` and CI's Trivy scan | GO_VULN, vesper.ci |

## Concurrent changes (two actors on the same record)
| # | What happens at once | Handling | Gate |
|---|---|---|---|
| C1 | Device A confirms "Delete list" while device B adds, completes or deletes one of its todos, or renames it (even keeping the same count) | the delete carries the list's `rev`; any change raises `rev`; a stale delete gets 409 and deletes nothing; the UI announces it and reloads | G_API, G_BROWSER |
| C2 | Device A adds a todo to a list that device B deleted | 404; the UI reloads the lists, makes Inbox current, keeps the draft in the field and does not post it anywhere | G_API, G_BROWSER |
| C3 | Device A acts on a todo or list id that was deleted and might be reused | ids are never reused (AUTOINCREMENT), so a stale id gets 404 and never reaches a new record | G_API |
| C4 | Device A completes or deletes a todo that device B deleted | 404; the UI reloads the current list and announces it | G_API, G_BROWSER |
| C5 | Two devices rename the same list, or set the same todo done and not done | last write wins: the earlier rename or done state is overwritten without a message; each device shows the result on its next reload | none: proposed risk (one owner; only a name or a tick is overwritten, never a todo or a list) |
| C6 | An Add whose response is lost after the server saved it, then retried by the owner | the UI never retries a write by itself (RTK Query mutations have no retry); a duplicate the owner creates by retrying is visible and deletable | none: proposed risk (one owner, visible, reversible) |
| C7 | An older read finishing after a newer one (switch from Inbox to Work while Inbox's todos are still loading) | the todo view shows only the current route's query result, so Inbox's todos never show under Work | G_BROWSER (holds the older reply) |
| C8 | Two server processes on one database file | the second refuses to start while the first holds `PATH.lock` (flock) | G_API, GO_TEST |
| C9 | Device A renames, deletes or selects a list, or completes or deletes a todo, that device B already deleted; or adds or renames a list to a name B just took | 404 or 409; the UI reloads, makes Inbox current if its list is gone, keeps the typed text and says why in the status region | G_API, G_BROWSER |
| C10 | Both devices write at the same moment | the busy timeout and immediate transactions make one wait; both writes succeed | G_API (20 parallel adds), GO_TEST (-race) |

## First slice
J_COMPONENTS (the design system as Storybook stories, the seed adapted to the owner's answers) runs
first; J_API (the Go server, its tests and CI steps) depends on it, since a declined seed choice
must be gone before any other job builds; J_UI (the pages and routes against the API, the
two-device behaviours) depends on both.

## CI
The seed's `.github/workflows/ci.yml` keeps its jobs; J_API adds a `go` job (`actions/setup-go`
pinned to a commit with the Go version of `server/go.mod`) that installs `staticcheck`,
`golangci-lint` and `govulncheck` at the sandbox image's versions (pinned), fetches the Go
vulnerability database into `.vulndb/` exactly as the contract's build step does, and then runs a
step per Go gate named by its ID, word for word; and adds `server/go.mod` to the Trivy scan. J_API
also adds `actions/setup-go` to the `e2e` job, whose Playwright tests start the Go server.
Only command gates are in CI: G_API, G_BROWSER and the design gates run in Vesper's sandbox
(team/knowledge/technical-lead/ci.md). `vesper.ci`
and `vesper.actionlint` check it on J_API and on the final job.
