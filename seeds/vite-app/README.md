# App

A Vite + React + TypeScript single-page app, started from Vesper's `vite-app` seed (the
vite-app skill describes the shape).

| Path                 | Holds                                                                                 |
| -------------------- | ------------------------------------------------------------------------------------- |
| `src/main.tsx`       | Mounts `<Provider store>` around `<RouterProvider router>`                            |
| `src/app/store.ts`   | `configureStore` with the RTK Query API slice                                         |
| `src/app/router.tsx` | `createBrowserRouter`: routes, `lazy` pages, the error element                        |
| `src/api/`           | The empty base API; endpoints generated from the API's OpenAPI spec are injected here |
| `src/components/ui/` | shadcn/ui components, re-themed, each with stories and tests                          |
| `src/features/`      | Feature code, such as the sign-up form (React Hook Form and Zod)                      |
| `src/pages/`         | One folder per route                                                                  |
| `src/styles/`        | The Tailwind CSS v4 entry and `theme.css`, generated from `tokens.json`               |
| `e2e/`               | Playwright journeys, run against `vite build` + `vite preview`                        |

## Theme

`tokens.json` holds the design tokens (W3C format). Vesper's neutral placeholder is replaced
with the designer's `plan/design/tokens.json`; then `pnpm run theme` regenerates
`src/styles/theme.css`, and `pnpm run theme:check` fails while the two disagree. Components use
token classes (`bg-primary`, `rounded-md`, `px-md`), never raw colours or sizes.

## Scripts

`pnpm install`, then `pnpm run dev`. The checks, each one of Vesper's command gates and a step in
`.github/workflows/ci.yml`: `theme:check`, `typecheck`, `lint`, `format:check`, `test` (Vitest),
`build`, `build-storybook` and `e2e` (Playwright). `@playwright/test` is pinned to the Vesper
sandbox image's Playwright, whose browser the gates use.

## Deploying

The app calls the API at `/api` unless `VITE_API_URL` says otherwise. `vercel.json` rewrites
every path except `/assets/` to `index.html`, so on the host add an `/api` rewrite to the API
first (the same origin), or set `VITE_API_URL` and add the API's origin to the CSP's
`connect-src`. Which one is the project owner's hosting decision, wired at deploy time.
