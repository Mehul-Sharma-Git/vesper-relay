# Architecture

Crumb & Co.'s landing page (P4-G) on the `astro-site` seed: one static page built by Astro, with the
designer's components written as React components that Astro renders to HTML at build time, and
JavaScript shipped only for three small islands (the open-now status, today's row, the cake enquiry link).
Every library named below is a line on the recommended set (ADR-0001); nothing else may be added.

## Options memo

### Numbers
- Users: neighbours and visitors, mostly on phones; a few hundred visits a week at most, peaks at
  weekends and before holidays.
- Requests: one HTML page, its CSS, a few small scripts, fonts and images: well under 1 MB per visit.
- Storage: none; no visitor data is kept (no forms that post, no cookies, no analytics).
- Hosting fit: any static host serves it from a CDN; the bakery is a business, so a host whose free
  plan forbids commercial use is not an option (hosting.md: Vercel Hobby).

### Approaches
| Approach | Tradeoffs | Fits the numbers? |
| --- | --- | --- |
| Astro static page with React components rendered at build time, islands only where needed | Fast on a phone (HTML first, little JavaScript); components reviewable in Storybook; needs a build step | Yes, by a wide margin |
| Vite single-page React app | The same components; the whole page waits for JavaScript, slower first view on a phone | Yes, but slower where it matters |
| Hand-written HTML and CSS | No build or dependencies | No component library, no Storybook, no design gates for components |

### Recommendation
The Astro static page, because the visitor's first need (what, when, where) is plain content that
should appear before any script runs, and the components still go through components-first review.
What would make us switch: online ordering or accounts, which need a server (out of scope).

## Components
| Component | Decision | Why, or the trigger that brings it in |
| --- | --- | --- |
| Cache | no | Static files; the host's CDN caches them |
| Queue | no | Nothing runs after a request |
| CDN | now | The static host serves `dist/` from its CDN (hosting line on the recommended set) |
| Realtime | no | Hours and bakes change rarely; a rebuild publishes them |
| Search | no | One page |
| Storage | no | No visitor data is kept |

## Layout
- The seed's layout stays: `src/pages/index.astro` (the page), `src/pages/404.astro`,
  `src/layouts/Base.astro`, `src/components/` (React components and their stories),
  `src/styles/theme.css` generated from `tokens.json` by `scripts/theme.mjs`.
- The page's content (bakes, hours, address, cake sizes and prices) lives in one typed module,
  `src/content/bakery.ts`, so the owner changes text in one place.
- Storybook (`.storybook/`, `pnpm build-storybook` writing `storybook-static/`) for the React
  components, added by J_COMPONENTS (tooling line).

## Behaviour
- Hours: the full week is always in the HTML. An island marks today's row and says "Open now, until
  16:00" or "Closed now, opens Tuesday 7:30" from the visitor's own clock, computed in the bakery's
  time zone (Europe/London) with `Intl`; with JavaScript off the week still shows, with no highlight.
- Cake enquiry: an island lets the visitor pick a size and flavour and builds a `mailto:` link with a
  prefilled subject and body (size, flavour, date wanted, message); nothing is posted anywhere. The
  phone number is a `tel:` link. With JavaScript off, a plain `mailto:` link and the phone number show.
- Where: a static map illustration (no map library, no third-party tiles) and a link that opens
  directions in the visitor's own map app (an https link to OpenStreetMap's directions page).
- Images: Astro's `<Image />` for every raster image, with width and height; illustrations as SVG.
- Fonts are self-hosted files in the project (no requests to a font service).

## Approved packages
The runner's dependency check (P4-T14) reads every candidate's `package.json` before build setup and
sends the candidate back (failure kind `dependencies`) for any direct dependency no accepted decision in
`planning.json` approves: the declined `motion` package, and Storybook's default add-ons (Vitest,
Playwright, Chromatic, eslint-plugin-storybook), are refused that way; no extra gate is needed.

## Who builds what
J_COMPONENTS's components are presentational (props in, markup out; the contract names each
component's props). They hold no bakery data: hours, sizes, prices, flavours and contact details come in as props typed
from `src/lib/bakery-types.ts`, and the page passes them from `src/content/bakery.ts`. J_PAGE writes the behaviour in
`src/islands`: the open-now status and today's row from the visitor's clock, and the cake email link.
Three islands hydrate: the status island (StatusStrip, StatusLine), the today island (HoursTable and
WeekStrip's Today mark) and the cake island (CakeEnquiry); the rest is static HTML, and the page ships
under 90 KB of gzipped JavaScript. The islands read the weekly schedule from `src/content/bakery.ts`,
the one place hours are written; no time or price is written anywhere else in `src/` except story files. G_SITE's clock and mailto scenarios are the tests for that logic (no unit-test runner is on the
recommended set).

## Reachability (who and what can reach the site)
| # | Actor or channel | Could read or change | Handling | Gate |
|---|---|---|---|---|
| A1 | A visitor's browser on a phone or laptop | read the page | intended use | G_SITE |
| A2 | A third party the page loads from (fonts, maps, analytics) | learn who visits | none loaded: every asset is served from the site itself | G_SITE |
| A3 | Text in `src/content/bakery.ts` containing markup | inject markup into the page | Astro and React escape text; no `set:html` or `dangerouslySetInnerHTML` | G_SITE |
| A4 | A visitor's mail client given the `mailto:` link | send what the visitor typed | the visitor sends it themselves; the subject and body are URL-encoded | G_SITE |
| A5 | Someone who takes over the hosting or repository account | change the page | proposed risk: the owner's accounts and their two-factor sign-in, outside this build | none: proposed risk |

## Concurrent changes (two actors on the same record)
| # | What happens at once | Handling | Gate |
|---|---|---|---|
| C1 | None: the site keeps no data and takes no writes | not applicable | none: proposed risk (nothing to change at once) |

## First slice
J_COMPONENTS (Storybook added, every component and state in `components.json` as stories, the seed's
demo component removed) first; J_PAGE (the page and the 404 page from `plan/design/screens/`, the
content module and the three islands) depends on it.

## CI
The seed's `.github/workflows/ci.yml` keeps its jobs. J_COMPONENTS adds a `SITE_STORYBOOK` step
(the gate's command word for word). `vesper.ci` and `vesper.actionlint` check it on J_COMPONENTS
and on the final job.
Only command gates are in CI: G_SITE and the design gates run in Vesper's sandbox and do not ship with
the project (team/knowledge/technical-lead/ci.md: `checks/` never ships). After a content edit outside
Vesper, CI checks the theme, types, format, build and Storybook; the owner reruns the site through
Vesper (or by hand, as the README explains) to check behaviour and design again.
