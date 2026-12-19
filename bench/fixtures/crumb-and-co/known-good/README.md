# Site

An Astro site with React islands, started from Vesper's `astro-site` seed (the astro-site
skill describes the shape).

| Path                     | Holds                                                                                 |
| ------------------------ | ------------------------------------------------------------------------------------- |
| `src/layouts/Base.astro` | Title, description, canonical URL, Open Graph and Twitter tags, favicon, theme colour |
| `src/pages/`             | One `.astro` file per page; static HTML by default                                    |
| `src/components/`        | Presentational React components and their stories; shadcn/ui components in `ui/`      |
| `src/content/bakery.ts`  | The bakery's data, in one place: hours, bakes, cake sizes, prices, flavours, contact  |
| `src/islands/`           | The three islands (status, today's row, cake enquiry) and their pure functions        |
| `src/styles/`            | The Tailwind CSS v4 entry and `theme.css`, generated from `tokens.json`               |

## Theme

`tokens.json` holds the design tokens (W3C format). Vesper's neutral placeholder is replaced
with the designer's `plan/design/tokens.json`; then `pnpm run theme` regenerates
`src/styles/theme.css`, and `pnpm run theme:check` fails while the two disagree.

## Scripts

`pnpm install`, then `pnpm run dev`. The checks, each one of Vesper's command gates and a step in
`.github/workflows/ci.yml`: `theme:check`, `check` (`astro check`), `format:check` and `build`.

## Changing the bakery's details

Edit `src/content/bakery.ts` only: the week's hours, the bakes, the cake sizes, prices and
flavours, and the contact details. No other file in `src/` writes them (story files aside). When the
site moves to its real address, set `site` in `astro.config.mjs` and the URLs in
`public/robots.txt` and `public/sitemap.xml`.

## Behaviour

Three islands hydrate; the rest of the page is static HTML and reads fine without JavaScript.

- Status (`src/islands/StatusIsland.tsx`): the phone's sticky strip and the rail's line say
  "Open now, until …" or when the bakery next opens, from the visitor's clock in Europe/London
  (`src/islands/opening.ts`, with `Intl`), re-evaluated every 60 seconds.
- Today (`src/islands/TodayIsland.tsx`): marks today's row in the rail's table and the phone's week.
- Cake (`src/islands/CakeIsland.tsx`): the size and flavour radios build the email link's subject and
  body from their visible labels (`src/islands/cake-link.ts`, URL-encoded). Nothing is posted.

With JavaScript off there is no open-now line and no Today mark, and the email link is a plain
`mailto:` with a hint. The behaviour and design checks (G_SITE, DESIGN_*) run in Vesper.
