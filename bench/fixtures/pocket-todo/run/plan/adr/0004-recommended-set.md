# ADR-0004: Stack, framework and libraries: the recommended set for Pocket Todo on the default stack

Status: accepted
Date: 2026-12-07
Decided by: the owner (owner decision; one record for the recommended set, one line per decision)
Supersedes: ADR-0001

## Context
Pocket Todo is rebuilt on Vesper's default stack for the P4-G gate: the product, the database
(ADR-0002: one SQLite file on the laptop) and hosting (ADR-0003: not hosted) stay as the owner
decided them. The owner chose the scope on 2026-12-07: the same product as before (two devices,
SQLite on the laptop), with the `vite-app` seed and a Go API. One owner, one screen with a list
picker, single-field inputs (add todo, new list, rename list), a JSON API on the same origin.
The laptop is the owner's Mac (confirmed 11 Dec 2026). ADR-0002 and ADR-0003 were
written for the Python server; their answers (one SQLite file on the laptop, not hosted) apply to
the Go server unchanged. Library limits are from team/knowledge/technical-lead/capabilities.md (checked 2026-12-07); the
SQLite driver, case folding and migrations lines were read on pkg.go.dev on 2026-12-07.

## Options
| Line | Option | Limits (checked 2026-12-07) | For | Against |
| --- | --- | --- | --- | --- |
| Stack | **Go API and React with TypeScript strict** (recommended) | Vesper's packs, skills, seed and gates cover both | The default stack; typed contract end to end | Two toolchains (Go and pnpm) on the laptop to build |
| Stack | Go API and static pages without a framework | Go only; no component library or Storybook | No Node toolchain | No components-first step; the design system is hand-written CSS |
| Framework | **Vite + React** (recommended; needs table: web app) | Single-page app, built to static files the Go program serves | Fast builds; the seed's gates | No server rendering (not needed at home) |
| Framework | Astro with React islands | Static pages with islands | Less JavaScript on first load | The app is one interactive screen: nearly all of it would be an island |
| API style | **The standard library** (`net/http` method and path patterns) (recommended) | Ships with Go; BSD-3-Clause | No dependency, no context type | Middleware written by hand (one here) |
| API style | chi (`github.com/go-chi/chi/v5`) | MIT, small, active | Route groups and middleware helpers | A dependency for one middleware |
| State | **Redux Toolkit and RTK Query** (recommended; seed) | MIT, active, medium size | One store; endpoints follow the OpenAPI contract; no write retries by default | More concepts than the app strictly needs |
| State | TanStack Query alone | MIT, active, small | Smaller | The seed's store and tests are rewritten |
| Routing | **React Router (data router)** (recommended; seed) | MIT, active, small | `/lists/:id` gives each list a link and the Back button | One more library for two routes |
| Routing | No router (the current list in component state) | Nothing added | Smaller | No link to a list; Back leaves the app |
| Styling | **Tailwind CSS v4 from the designer's tokens** (recommended; seed) | MIT, active | The design gates read its `@theme` variables | Class names in markup |
| Styling | CSS Modules with the tokens as custom properties | Built into Vite | No dependency | The seed's theme script and components are rewritten |
| Components | **shadcn/ui, re-themed** (recommended; seed), with the registry dependencies of the designer's `components.json`: `@radix-ui/react-slot`, `@radix-ui/react-label`, `@radix-ui/react-checkbox`, `lucide-react` | MIT (shadcn/ui, Radix, Lucide); the code is copied in | The project owns the components; the tokens theme them | shadcn's alert-dialog injects a `<style>` element (its scroll lock), which the app's CSP blocks: the designer replaced it with a native `<dialog>` |
| Components | React Aria Components alone | Apache-2.0, by Adobe | Accessible behaviour built in | Restyled from scratch; its dialog and buttons also inject `<style>` elements (react-aria 3.54.0, checked by the designer on 2026-12-11) |
| Forms | **None: plain inputs** (recommended; declines the seed's React Hook Form and Zod) | Nothing added | Every form here is one field; the API validates | The seed's sign-up demo and its form packages are removed |
| Forms | React Hook Form and Zod (seed) | MIT, small | Ready if forms grow | Three packages for single-field forms |
| Tests | **Vitest, Testing Library and Playwright** (recommended; seed) | MIT; Apache-2.0; development only | The sandbox has Playwright's browsers | None for this app |
| Tests | Jest, Testing Library and Playwright | MIT; development only | Familiar | Needs its own TypeScript transform |
| Tooling | **pnpm, ESLint, Prettier and Storybook** (recommended; seed) | MIT; development only | The design gates' stories check is set up for it | None for this app |
| Tooling | pnpm, Biome and Storybook | MIT or Apache-2.0; development only | One fast tool | Fewer lint rules (no React hooks plugin) |
| SQLite driver | **modernc.org/sqlite** (recommended) | v1.64.0 (1 Dec 2026), BSD-3-Clause, pure Go (no cgo); 1.3–2x slower than C on CPU-bound work | Builds anywhere without a C compiler; pragmas in the DSN | Larger module graph (modernc.org/libc) |
| SQLite driver | github.com/mattn/go-sqlite3 | v1.14.53 (5 Nov 2026), MIT, needs cgo and gcc | The most used; C SQLite speed | A C compiler on the laptop and in CI |
| SQLite driver | github.com/ncruces/go-sqlite3 | v0.38.2 (30 Nov 2026), MIT, no cgo (Wasm), pre-1.0 | No cgo, close to C SQLite | Pre-1.0; more memory per connection |
| Data access | **`database/sql`, SQL written by hand** (recommended) | Ships with Go | Two tables, nine queries: plain SQL the reviewer reads | No generated types |
| Data access | `database/sql` with sqlc | sqlc as a pinned tool | Type-checked queries | A code generator for nine queries |
| Migrations | **goose** (`github.com/pressly/goose/v3`) (recommended; catalogue) | v3.30.2 (25 Nov 2026), MIT, active | Numbered up and down SQL files, run from the binary at start | One more module |
| Migrations | Plain numbered SQL files applied by the app | Nothing added | No dependency | The project owns a small migration runner |
| Case folding | **golang.org/x/text (`cases.Fold`)** (recommended) | v0.44.0 (9 Nov 2026), BSD-3-Clause, the Go team; advisories listed only for v0.40.0 and older | Full Unicode folding, as approved: "Straße" and "STRASSE" are duplicates | One module |
| Case folding | The standard library's simple folding (`strings.EqualFold`) | Ships with Go | No dependency | "Straße" and "STRASSE" become different names: a change to the approved rule |

| Auth | **No login** (recommended; D3) | One owner; loopback by default | Nothing to sign in to on the owner's own devices | Anyone on the home Wi-Fi can use it when started with `--addr 0.0.0.0:PORT` (A9) |
| Auth | A shared passphrase (a signed cookie session) | Standard library | Stops other devices on the Wi-Fi | A passphrase to type on each device; more code and tests |
| Deployment | **Run by hand on the Mac from the export folder** (recommended; ADR-0003) | Not hosted | Nothing to set up | The owner starts it after each restart |
| Deployment | A launchd agent that starts the server at login | macOS only | Always on when the Mac is | One more file to install and remove |
| Existing data | **Start fresh** (recommended) | The server refuses a database it did not create | No migration from the Python app | Any todos in the Python-era file stay there |
| Existing data | Import the Python-era database file | Same tables (lists, todos, revisions) | Keeps old todos | A one-time import step and its tests |
| Build or buy | **Build** (recommended; the P4-G gate rebuilds Pocket Todo) | Not applicable | The owner's own app on the default stack | Build time and plan usage |
| Build or buy | Buy: Apple Reminders | Free with the Mac and iPhone; data in iCloud | Syncs everywhere, no upkeep | Data at Apple; not the owner's app |
| Build or buy | Don't build: keep the Python Pocket Todo | Already exists | No work | Ships the CSRF hole of 9 Nov fixed only in later gates' checks |

Recommendation: the whole set as marked, because it is Vesper's default stack where it fits this
app, drops only what the app does not use (the seed's form libraries), and adds the three Go
modules the approved product needs (SQLite, full case folding) or the catalogue recommends
(migrations). What the owner gives up: a Node toolchain is needed to build the app; no server
rendering.

## Decision
The owner accepted the whole recommended set on 2026-12-11, every line as marked above, in their
words: "accept both sets and the defaults". Each line is the owner's answer. The same answer took the designer's
three detail questions at their defaults (decisions.md).

## Consequences
Approved packages are exactly those listed per line in `plan/planning.json` `decisions`; a worker who
needs another asks the planner, who puts it to the owner. Declining the seed's form libraries makes
J_COMPONENTS adapt the seed first (removing `react-hook-form`, `zod`, `@hookform/resolvers` and the
sign-up demo), and every other job depends on it. Hosting the app later reopens ADR-0002 and
ADR-0003, not this record.
