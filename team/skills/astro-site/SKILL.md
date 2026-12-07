---
name: astro-site
description: Use when building or changing a landing page, portfolio, content site, blog or docs site on Astro, with React islands for the interactive parts.
---

# Astro site

Astro renders pages to HTML at build time and ships JavaScript only for
the interactive parts, as React islands. It is the default for a landing
page or portfolio (Astro + React islands), a content site or blog, and
docs (Starlight). The app part of a SaaS stays a Vite app on its own
subdomain (vite-app skill).

## Pages and content

- Pages live in `src/pages/`; layouts in `src/layouts/` set the title,
  description, canonical URL, Open Graph and Twitter card tags, favicon
  and theme colour for every page from its front matter.
- Content (posts, docs, case studies) goes in content collections with a
  Zod schema, so a missing title or date fails the build.
- For a public site add a `robots.txt` and, when a decision's `packages`
  approves it, `@astrojs/sitemap`; use
  Astro's `<Image />` for every raster image, with width, height and
  `alt`.
- Static output by default. Use server rendering only for a page that
  needs request data, and say why in the hand-off.

## React islands

- Write an interactive part as a React component and place it with a
  client directive: `client:visible` for anything below the fold,
  `client:idle` for low-priority widgets, `client:load` only for what must
  work on first paint, `client:media` for a widget used only at some
  widths. Everything else stays static HTML with no JavaScript.
- Each island is its own React root. Islands that share state each wrap
  their component in a `<Provider store={store}>`, and every one of them
  imports the same store module (`src/store.ts`, which creates the store
  once at module level), so they share one store instance in the browser.
  Never create a store inside a component, and never pass a store as an
  island prop (props must serialise).
- Pass islands plain, serialisable props. Data an island fetches at
  runtime comes through RTK Query, as in the app.
- Shadcn components, Motion and the design tokens work inside islands as
  in any React code; static parts use the same Tailwind classes and
  tokens in `.astro` markup, so a section looks the same with or without
  JavaScript.

## Dependencies

Add only packages an accepted owner decision approves: the `packages` of the
decisions in `plan/planning.json` (each capability's library with its
companions, such as `@types/*` and plugins). The runner reads `package.json`,
`pnpm-workspace.yaml` and `.npmrc` before the gates and sends back a
candidate with any other direct dependency, alias, override, catalog entry
or registry. A package the work needs and the decisions lack goes to the
planner as a question, never into `package.json` or the lockfile on your own.

## Verify

Run `astro check` (types), `astro build`, then serve `dist/` and check each
page with JavaScript disabled (content and links still work) and enabled
(each island hydrates once, at the directive's moment). Keep the initial
JavaScript of a landing page near zero; measure it against the bundle
budget (web-performance skill).
