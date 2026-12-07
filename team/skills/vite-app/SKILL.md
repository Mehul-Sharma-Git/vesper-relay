---
name: vite-app
description: Use when building or changing a web app or dashboard behind a login, a real-time app or an installable (PWA) app on Vite and React.
---

# Vite app

A Vite + React + TypeScript single-page app: the default for an app behind
a login, a dashboard, a real-time client (with Go WebSockets) and, with
`vite-plugin-pwa`, an offline-first or installable app. Marketing pages
and content belong in an Astro site instead (astro-site skill).

## Shape

| Path | Holds |
| --- | --- |
| `src/main.tsx` | Mounts `<Provider store>` around `<RouterProvider router>`; nothing else |
| `src/app/store.ts` | `configureStore` with the RTK Query API slice and each feature slice |
| `src/app/router.tsx` | `createBrowserRouter`: routes, loaders, actions, `errorElement`s, `lazy` pages |
| `src/api/` | The generated RTK Query endpoints (`@rtk-query/codegen-openapi`) and the empty base API |
| `src/components/` | The components from `components.json`, each with its stories and tests |
| `src/pages/` | One folder per route; pages compose components, never restyle them |
| `src/styles/` | The Tailwind CSS v4 entry and the theme generated from `tokens.json` |

Keep `tsconfig` strict (`strict`, `noUncheckedIndexedAccess`). Use
pnpm, with the lockfile committed; scripts `dev`, `build`, `preview`,
`typecheck`, `lint`, `format`, `test` (Vitest), `e2e` (Playwright) and
`build-storybook`.

## Build and configuration

- Read configuration from `import.meta.env.VITE_*` only for values that
  are safe to publish (the API's base URL); a `VITE_` variable ends up in
  the bundle, so a secret never goes there.
- In development, proxy `/api` to the Go server with `server.proxy`, so the
  app and the API share an origin and cookies work as in production. In
  production, serve both from one origin or set the API's CORS allow-list
  to the app's origin only.
- A single-page app needs the host to rewrite unknown paths to
  `index.html` (on Vercel, a `rewrites` entry in `vercel.json`); keep that
  file with the app.
- Split by route with the router's `lazy`, and keep heavy libraries
  (charts, editors) out of the first route's chunk; check the result
  against the bundle budget (web-performance skill).
- Set the Content-Security-Policy and other security headers in the host's
  configuration, not in a `<meta>` tag that can't set `frame-ancestors`.

## Dependencies

Add only packages an accepted owner decision approves: the `packages` of the
decisions in `plan/planning.json` (each capability's library with its
companions, such as `@types/*` and plugins). The runner reads `package.json`,
`pnpm-workspace.yaml` and `.npmrc` before the gates and sends back a
candidate with any other direct dependency, alias, override, catalog entry
or registry. A package the work needs and the decisions lack goes to the
planner as a question, never into `package.json` or the lockfile on your own.

## Verify

Run `pnpm build && pnpm preview` and exercise the built app, not only the
dev server: routing on reload, the error element for a failed loader,
and a deep link. Run the Playwright journeys against `preview`.
