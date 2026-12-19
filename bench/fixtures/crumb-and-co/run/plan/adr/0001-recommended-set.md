# ADR-0001: Stack, framework, libraries and hosting: the recommended set for Crumb & Co.

Status: accepted
Date: 2026-12-07
Decided by: the owner (owner decision; one record for the recommended set, one line per decision)
Supersedes: none

## Context
A one-page landing site for a small bakery (a business), read mostly on phones; no data kept, no
forms that post (product.md). Started from the `astro-site` seed, whose choices are proposals.
Components first needs Storybook, which the seed lacks. Library limits from
team/knowledge/technical-lead/capabilities.md (checked 2026-12-07); hosting limits from
hosting.md (checked 2026-12-06) and the providers' own pages, read on 2026-12-07.

## Options
| Line | Option | Limits (checked 2026-12-07) | For | Against |
| --- | --- | --- | --- | --- |
| Stack | **React and TypeScript strict** (recommended; seed) | Vesper's packs and gates cover it | Components the designer's stories check | A build step |
| Stack | Plain HTML and CSS | Nothing to build | No dependencies | No component library, no Storybook, no design gates for components |
| Framework | **Astro with React islands** (recommended; needs table: landing page) | Static HTML; JavaScript only for islands | Fast first view on a phone | Two component formats (`.astro` pages, `.tsx` components) |
| Framework | Vite + React | Single-page app | One component format | The page waits for JavaScript |
| Styling | **Tailwind CSS v4 from the designer's tokens** (recommended; seed) | MIT, active | The design gates read its `@theme` variables | Class names in markup |
| Styling | CSS Modules with the tokens as custom properties | Built into Astro | No dependency | The seed's theme and components rewritten |
| Components | **shadcn/ui, re-themed** (recommended; seed): button, badge and table from its registry, whose only package is the seed's `@radix-ui/react-slot` | MIT; the code is copied in | The project owns the components | Generic until re-themed (the design gates check that) |
| Components | React Aria Components alone | Apache-2.0 | Accessible behaviour built in | Restyled from scratch |
| Animation | **CSS transitions only** (recommended; declines the seed's Motion) | Nothing added | The locked `motion.json` is CSS-only (designer, round 2); no JavaScript for motion | No orchestrated or scroll-linked motion later without a new decision |
| Animation | Motion (seed) | MIT, active, medium size | Ready for React transitions; honours reduced motion | Ships a package nothing in the design uses |
| Tooling | **pnpm, Prettier and Storybook (with Vite for Storybook's React builder)** (recommended; changes the seed's line) | MIT; development only | Components-first review and the DESIGN_STORIES gate need Storybook | Three more development packages |
| Tooling | pnpm and Prettier (seed) | Development only | Fewer packages | No Storybook: the components-first step and its gate cannot run |
| Maps | **No map library: a static map illustration and a directions link** (recommended) | Nothing added; no third-party tiles | No tracking, no tile provider account, fast | Not interactive |
| Maps | MapLibre GL JS with a tile provider | BSD-3-Clause; large; tiles from a provider with its own terms | Interactive map | A tile provider account and its limits; large script |
| Hosting | **Cloudflare Pages Free** (recommended) | Read 2026-12-07: 500 builds a month, 1 at a time, 20 min each; 20,000 files, 25 MiB a file; 100 custom domains; free SSL and CDN; no commercial-use restriction found in its subscription agreement (it forbids collecting card data on free services) | Free for a business site; custom domain with HTTPS | A Cloudflare account; bandwidth limits not stated on the pages read |
| Hosting | Netlify Free | Read 2026-12-07: 300 credits a month (bandwidth 20 credits a GB, about 15 GB); custom domains with SSL; its commercial-use terms were not on the pricing page | Simple deploys | Credit-based limits; terms unverified |
| Hosting | Vercel Pro | Read 2026-12-07: $20 a month (Hobby is personal or non-commercial only, hosting.md) | The seed is set up for Vercel-style hosting | A monthly fee |
| Hosting | GitHub Pages | Read 2026-12-07: "not intended for or allowed to be used as a free web-hosting service to run your online business" | Free | Listed only to say why not: its terms exclude a business site |
| Auth | **None: a public page** (recommended) | No accounts | Nothing to manage | Anyone can read it (it is a shop's public page) |
| Auth | A password on preview deploys only | The host's access control | Keeps drafts private | One more setting on the host |
| Deployment | **Later, confirmed at the time: Git deploys on the chosen host** (recommended; P5-T8) | This build exports `dist/` only | Each push publishes; nothing outward happens in this build | A repository account and a host account to set up later |
| Deployment | Upload `dist/` by hand to the host | No Git link | No repository needed | Manual for every change |
| Build or buy | **Build** (recommended; the P4-G gate's brief) | Not applicable | A designed page the bakery owns, free to host | Build time and plan usage; the owner edits content in code |
| Build or buy | Buy: a site builder (Squarespace, Wix) | A monthly fee (not read for this record: no price is shown) | Editing in a browser | Its templates and its lock-in |
| Build or buy | Don't build: a Google Business Profile only | Free listing | Hours, map and phone where people search | No cake page, no design of the bakery's own |

Recommendation: the whole set as marked, because it is Vesper's landing-page stack, adds Storybook so
the designer's components are reviewed before the page, keeps visitors free of third-party requests,
and hosts a business site free where the terms allow it. What the owner gives up: a build step and a
Cloudflare account. Deploying is a later step the owner confirms at the time.

## Decision
The owner accepted the whole recommended set on 2026-12-11, every line as marked above, in their
words: "accept both sets and the defaults". Each line is the owner's answer.

## Consequences
Approved packages are exactly those listed per line in `plan/planning.json` `decisions`. Changing the
seed's tooling and animation lines makes J_COMPONENTS adapt the seed first (adding Storybook, removing
Motion), and J_PAGE depends on
it. The hosting answer records the plan only; creating the Cloudflare project and pointing the domain
are outward steps confirmed separately.
