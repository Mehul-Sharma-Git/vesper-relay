---
title: Capability catalogue
tags: [library, capability, state, forms, routing, styling, components, animation, charts, tables, dates, i18n, tests, tooling, data access, migrations, payments, email, uploads, maps, realtime, api style, recommended set]
last_checked: 2026-12-07
sources: [https://spdx.org/licenses/, https://github.com/reduxjs/redux-toolkit, https://github.com/TanStack/query, https://github.com/pmndrs/zustand, https://github.com/remix-run/react-router, https://github.com/TanStack/router, https://github.com/tailwindlabs/tailwindcss, https://ui.shadcn.com/docs, https://github.com/adobe/react-spectrum, https://github.com/mui/material-ui, https://github.com/motiondivision/motion, https://github.com/juliangarnier/anime, https://gsap.com/licensing/, https://github.com/react-hook-form/react-hook-form, https://github.com/colinhacks/zod, https://valibot.dev/, https://github.com/TanStack/form, https://github.com/recharts/recharts, https://github.com/apache/echarts, https://github.com/chartjs/Chart.js, https://github.com/TanStack/table, https://github.com/ag-grid/ag-grid, https://github.com/date-fns/date-fns, https://github.com/iamkun/dayjs, https://github.com/moment/luxon, https://github.com/i18next/react-i18next, https://github.com/formatjs/formatjs, https://github.com/lingui/js-lingui, https://github.com/vitest-dev/vitest, https://github.com/jestjs/jest, https://github.com/microsoft/playwright, https://github.com/testing-library/react-testing-library, https://github.com/eslint/eslint, https://github.com/prettier/prettier, https://github.com/biomejs/biome, https://github.com/storybookjs/storybook, https://pkg.go.dev/database/sql, https://github.com/jackc/pgx, https://github.com/sqlc-dev/sqlc, https://github.com/go-gorm/gorm, https://github.com/pressly/goose, https://github.com/golang-migrate/migrate, https://github.com/stripe/stripe-go, https://www.paddle.com/pricing, https://github.com/resend/resend-go, https://pkg.go.dev/net/smtp, https://developers.cloudflare.com/r2/pricing/, https://github.com/aws/aws-sdk-go-v2, https://github.com/maplibre/maplibre-gl-js, https://github.com/Leaflet/Leaflet, https://operations.osmfoundation.org/policies/tiles/, https://github.com/coder/websocket, https://github.com/gorilla/websocket, https://pkg.go.dev/net/http, https://github.com/go-chi/chi, https://github.com/gin-gonic/gin, https://github.com/labstack/echo]
licence: Our own words; licences from each project's licence file, checked on the date above
---
# Capability catalogue

The tech lead's catalogue for the libraries a project needs, one section per capability. The
planner puts each capability the project needs to the owner with the owner-decisions skill: these
options with their limits, the recommendation and its reason. Discovery decides which capabilities
apply (the kind of project and its features); only those are asked. The default stack's choices
(00-context.md, "Default stack") are the recommendations where they apply.

How to use a section:

- Every option here is scored with `library-rubric.md` (the last column: maturity, maintenance,
  licence, size and lock-in). An option that scored a "Stop" is not listed (GSAP's custom licence
  and react-leaflet's Hippocratic licence, for example). Security history changes daily: check
  each option on osv.dev (or `pnpm audit`, `govulncheck`) when you show it, and give the date.
  Score any option not listed here the same way before you show it.
- `Packages` are what the decision's `packages` in `plan/planning.json` lists when the owner
  takes that option, companions included (`@types/*`, plugins, code generators), so a worker
  never has to ask about them separately. Add the exact registry dependencies the designer's
  `components.json` entries need to the components decision.
- Size is relative (small, medium, large) for the browser bundle or the Go module graph.
  Maintenance is what the repository showed on `last_checked`; when that is more than a few weeks
  old, read the repository and give the date you read it.
- A hosted service (payments, email, uploads, maps) also has prices and free-tier limits that
  change: read the provider's pricing page, give the date you read it, and say what it costs the
  owner. This file gives no prices.
- A Go module path ends in its major version (`/v2` and up): where a row says "current major
  version", the decision's `packages` names the exact path the repository's `go.mod` declares.
- Another backend language is offered only as an exception: possible, but Vesper has no pack,
  skill, seed or gates for it yet. Go comes first.

## API style (Go)

Decision id: `api-style`. When: every Go API.

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| The standard library | none (`net/http` method and path patterns) | BSD-3-Clause (Go) | Ships with Go | Nothing added | None | Good |
| chi | `github.com/go-chi/chi/v5` | MIT | Active, small API | Small, no dependencies | Low: plain `http.Handler` | Good |
| Gin | `github.com/gin-gonic/gin` | MIT | Active, widely used | Medium, its own dependencies | Medium: its own context type spreads through handlers | Warning: lock-in (its context type spreads through handlers) |
| Echo | `github.com/labstack/echo` (current major version) | MIT | Active | Medium | Medium: its own context type | Warning: lock-in (its context type spreads through handlers) |

Recommendation: The standard library, because Go's `http.ServeMux` routes by method and path, so a
framework adds a dependency and a context type without adding a capability the API needs.

## State and server data

Decision id: `state`. When: every React frontend.

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| Redux Toolkit and RTK Query | `@reduxjs/toolkit`, `react-redux` | MIT | Active, maintained by the Redux team | Medium | Medium: slices and endpoints, generated from the OpenAPI spec | Good |
| TanStack Query and Zustand | `@tanstack/react-query`, `zustand` | MIT | Active | Small each | Low to medium: hooks per query | Good |
| TanStack Query alone | `@tanstack/react-query` | MIT | Active | Small | Low: server data only; shared client state stays in React context | Good |

Recommendation: Redux Toolkit and RTK Query, because one store holds server data and shared client
state, and its endpoints are generated from the API's OpenAPI contract.

## Routing

Decision id: `routing`. When: a frontend with more than one screen (Astro routes by file).

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| React Router (data router) | `react-router` | MIT | Active, widely used | Small | Medium: loaders and actions | Good |
| TanStack Router | `@tanstack/react-router` | MIT | Active | Small | Medium: typed route tree | Good |

Recommendation: React Router (data router), because it is the default stack's router and its
loaders and actions fit RTK Query.

## Styling

Decision id: `styling`. When: every frontend.

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| Tailwind CSS v4 from the designer's tokens | `tailwindcss`, `@tailwindcss/vite`, `clsx`, `tailwind-merge`, `class-variance-authority` | MIT | Active | Small: only used classes ship | Medium: class names in markup | Good |
| CSS Modules with the tokens as custom properties | none (built into Vite and Astro) | Not applicable | Part of the build tool | Nothing added | Low | Good |
| vanilla-extract | `@vanilla-extract/css`, `@vanilla-extract/vite-plugin` | MIT | Active | Small, zero runtime | Medium | Good |

Recommendation: Tailwind CSS v4 from the designer's tokens, because the design gates read its
`@theme` variables and the components below are written in it.

## Components

Decision id: `components`. When: every frontend with an interface.

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| shadcn/ui, re-themed | Kokonut UI and Bklit UI come through its registry, React Aria for complex widgets; the registry dependencies of every `components.json` entry (`@radix-ui/react-*`, `lucide-react`, Kokonut's and Bklit's; `react-aria-components` for React Aria) | MIT (shadcn/ui, Radix); Apache-2.0 (React Aria) | Active | Small: the code is copied in | Low: the components are the project's own files | Good |
| React Aria Components alone | `react-aria-components` | Apache-2.0 | Active, by Adobe | Medium | Low | Good |
| MUI | `@mui/material`, `@emotion/react`, `@emotion/styled` | MIT (core; MUI X advanced parts are commercial) | Active | Large | High: its theme and styling system | Warning: size (its own styling system) and lock-in (its theme spreads); two Warnings need a reason in the plan |

Recommendation: shadcn/ui, re-themed, because its components become the project's own code that
the designer's tokens theme, and the designer's direction is built from it.

## Forms and validation

Decision id: `forms`. When: a frontend that takes input beyond a single field.

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| React Hook Form and Zod | `react-hook-form`, `zod`, `@hookform/resolvers` | MIT | Active | Small | Low: schemas are plain Zod | Good |
| TanStack Form and Zod | `@tanstack/react-form`, `zod` | MIT | Active, newer | Small | Low | Good |
| React Hook Form and Valibot | `react-hook-form`, `valibot`, `@hookform/resolvers` | MIT | Active | Smallest | Low | Good |

Recommendation: React Hook Form and Zod, because uncontrolled inputs keep re-renders low and the
same Zod schemas validate in tests and at the boundary.

## Animation

Decision id: `animation`. When: the design direction names motion (`motion.json`).

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| Motion | `motion` | MIT | Active | Medium | Low: per-component | Good |
| Anime.js | `animejs` | MIT | Active | Small | Low | Good |
| CSS transitions only | none | Not applicable | Part of the browser | Nothing added | None | Good |

Recommendation: Motion, with Anime.js added only for timelines, SVG or scroll sequences, because
the designer's `motion.json` is written for React transitions and both honour reduced motion.

## Charts

Decision id: `charts`. When: the product shows data over time or across categories.

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| Recharts | `recharts` | MIT | Active | Medium | Low: React components | Good |
| Apache ECharts | `echarts`, `echarts-for-react` | Apache-2.0 | Active, Apache project | Large (tree-shakeable) | Medium: option objects | Warning: size (import only the charts used) |
| Chart.js | `chart.js`, `react-chartjs-2` | MIT | Active | Medium | Low | Good |

Recommendation: Recharts, because its charts are React components the tokens can theme, and most
dashboards need only line, bar and area charts.

## Tables

Decision id: `tables`. When: the product shows rows to sort, filter or page through.

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| TanStack Table | `@tanstack/react-table` | MIT | Active | Small, headless | Low: markup is the project's | Good |
| AG Grid Community | `ag-grid-community`, `ag-grid-react` | MIT (Enterprise features are commercial) | Active | Large | High: its grid owns the markup | Warning: size and lock-in (its grid owns the markup); two Warnings need a reason in the plan |
| A plain table | none | Not applicable | Not applicable | Nothing added | None | Good |

Recommendation: TanStack Table, because it is headless, so the designer's table component keeps
its look and the logic (sorting, filtering, paging) comes from a small library.

## Dates

Decision id: `dates`. When: the product parses, formats or computes with dates beyond `Intl`.

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| date-fns | `date-fns` | MIT | Active | Small, per function | Low | Good |
| Day.js | `dayjs` | MIT | Active | Smallest | Low | Good |
| Luxon | `luxon`, `@types/luxon` | MIT | Active | Medium | Low; strong time zones | Good |
| `Intl` only | none | Not applicable | Part of the browser | Nothing added | None | Good |

Recommendation: date-fns, because its plain functions on native dates tree-shake to what is used;
use `Intl` alone when the product only formats dates.

## Internationalisation (i18n)

Decision id: `i18n`. When: the product ships in more than one language.

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| i18next and react-i18next | `i18next`, `react-i18next` | MIT | Active | Medium | Medium: translation keys | Good |
| FormatJS (react-intl) | `react-intl` | BSD-3-Clause | Active | Medium | Medium: ICU messages | Good |
| Lingui | `@lingui/core`, `@lingui/react`, `@lingui/cli` | MIT | Active | Small | Medium: macros at build time | Good |

Recommendation: i18next and react-i18next, because it is the most used, loads languages on demand
and works in both Vite and Astro.

## Tests

Decision id: `tests`. When: every project with a frontend (a Go API tests with `go test`, no package).

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| Vitest, Testing Library and Playwright | `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/jest-dom`, `@testing-library/user-event`, `@playwright/test` | MIT; Apache-2.0 (Playwright) | Active | Development only | Low | Good |
| Jest, Testing Library and Playwright | `jest`, `jest-environment-jsdom`, `@testing-library/react`, `@testing-library/jest-dom`, `@playwright/test` | MIT; Apache-2.0 (Playwright) | Active | Development only | Low; needs its own TypeScript transform | Good |

Recommendation: Vitest, Testing Library and Playwright, because Vitest reuses the Vite
configuration and the sandbox image already carries Playwright's browsers.

## Tooling (linters, formatters, Storybook)

Decision id: `tooling`. When: every project (Go's tools are QA's gates, already in the image).

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| pnpm, ESLint, Prettier and Storybook | `eslint`, `@eslint/js`, `typescript-eslint`, `eslint-plugin-react-hooks`, `eslint-plugin-react-refresh`, `globals`, `prettier`, `storybook`, `@storybook/react-vite` | MIT | Active | Development only | Low | Good |
| pnpm, Biome and Storybook | `@biomejs/biome`, `storybook`, `@storybook/react-vite` | MIT or Apache-2.0 (Biome) | Active | Development only, one binary | Low; fewer lint rules than ESLint's plugins | Good |

Recommendation: pnpm, ESLint, Prettier and Storybook, because the seeds and the design gates
(DESIGN_STORIES) are set up for them, and ESLint has the React hooks rules.

## Data access (Go)

Decision id: `data-access`. When: a Go API with a database.

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| `database/sql` with pgx and sqlc | `github.com/jackc/pgx` (current major version; sqlc runs as a pinned tool: `github.com/sqlc-dev/sqlc`) | MIT | Active | Small | Low: plain SQL, generated Go | Good |
| `database/sql` with pgx, SQL written by hand | `github.com/jackc/pgx` (current major version) | MIT | Active | Small | None | Good |
| GORM | `gorm.io/gorm`, `gorm.io/driver/postgres` | MIT | Active | Medium | High: its models and query builder | Warning: lock-in (its models and query builder spread through the code) |

Recommendation: `database/sql` with pgx and sqlc, because the queries stay plain SQL the reviewer
can read and sqlc type-checks them against the migrations. For SQLite or Turso use that engine's
driver in place of pgx.

## Migrations (Go)

Decision id: `migrations`. When: a project with a database.

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| goose | `github.com/pressly/goose` (current major version) | MIT | Active | Small | Low: numbered SQL files | Good |
| golang-migrate | `github.com/golang-migrate/migrate` (current major version) | MIT | Active | Medium (many drivers) | Low: up and down SQL files | Good |
| Plain numbered SQL files applied by the app | none | Not applicable | Not applicable | Nothing added | None; the project owns the runner | Good |

Recommendation: goose, because it runs the numbered up and down SQL files the go-api seed's
`migrations/` holds, from the binary or the command line.

## Payments

Decision id: `payments`. When: the product takes money.

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| Stripe (Checkout) | `github.com/stripe/stripe-go` (current major version), `@stripe/stripe-js` | MIT (SDKs); a paid service | Active | Small | High: customers and subscriptions live at Stripe | Warning: lock-in (customers and subscriptions live at Stripe; they can be exported) |
| Paddle (merchant of record) | `@paddle/paddle-js` | Apache-2.0 (SDK); a paid service | Active | Small | High; Paddle also handles sales tax | Warning: lock-in (customers and tax records live at Paddle) |

Recommendation: Stripe (Checkout), because the hosted checkout keeps card data out of the app; take
Paddle when the owner wants someone else to handle sales tax. Read both pricing pages and date them.

## Email

Decision id: `email`. When: the product sends mail (sign-in links, receipts, alerts).

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| Resend | `github.com/resend/resend-go` (current major version) | MIT (SDK); a paid service with a free tier | Active | Small | Low: plain messages | Good |
| Any SMTP provider through the standard library | none (`net/smtp`) | BSD-3-Clause (Go) | Ships with Go | Nothing added | None | Good |
| Amazon SES | `github.com/aws/aws-sdk-go-v2/service/sesv2` | Apache-2.0 (SDK); a paid service | Active | Medium | Medium: an AWS account | Good |

Recommendation: Resend, because its API and free tier suit a small app's transactional mail; use
SMTP through the standard library when the owner already has a mail provider. Read the free tier's
limits and date them.

## File uploads

Decision id: `uploads`. When: users upload files the app keeps.

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| S3-compatible storage with presigned uploads | `github.com/aws/aws-sdk-go-v2/service/s3` | Apache-2.0 (SDK); a paid service, some with a free tier (such as Cloudflare R2) | Active | Medium | Low: the S3 API has many providers | Good |
| The chosen database provider's storage (such as Supabase Storage) | that provider's SDK | Per provider; a paid service with a free tier | Per provider | Small | Medium: tied to that provider | Warning: lock-in (tied to that provider) |

Recommendation: S3-compatible storage with presigned uploads, because files never pass through the
free API host's memory and any S3 provider can take over. Never keep uploads on the host's local
disk (`hosting.md`, "Data on local disk").

## Maps

Decision id: `maps`. When: the product shows places on a map.

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| MapLibre GL JS with a tile provider | `maplibre-gl` | BSD-3-Clause; tiles from a provider with its own terms | Active | Large | Low: open style format | Warning: size (load the map only on its page) |
| Leaflet with a tile provider | `leaflet`, `@types/leaflet` (a small React wrapper the project owns) | BSD-2-Clause | Active | Small | Low | Good |

Recommendation: MapLibre GL JS with a tile provider, because it is open source and renders vector
tiles; the public OpenStreetMap tile servers' usage policy rules out an app's traffic, so the owner
picks a tile provider and its limits are read and dated.

## Realtime

Decision id: `realtime`. When: users must see each other's changes without reloading (the
component table's realtime is "now").

| Option | Packages | Licence | Maintenance | Size | Lock-in | Rubric (`library-rubric.md`) |
| --- | --- | --- | --- | --- | --- | --- |
| Server-Sent Events on the standard library | none (`net/http`) | BSD-3-Clause (Go) | Ships with Go | Nothing added | None; one-way, server to browser | Good |
| WebSockets with coder/websocket | `github.com/coder/websocket` | ISC | Active | Small | Low | Good |
| WebSockets with gorilla/websocket | `github.com/gorilla/websocket` | BSD-2-Clause | Maintained again after an archived period | Small | Low | Warning: maintenance (archived for a time, maintained again since) |

Recommendation: Server-Sent Events on the standard library, because most live updates flow one way
and SSE needs no dependency; take coder/websocket when the browser must also stream to the server.
