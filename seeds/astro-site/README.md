# Site

An Astro site with React islands, started from Vesper's `astro-site` seed (the astro-site
skill describes the shape).

| Path                     | Holds                                                                                 |
| ------------------------ | ------------------------------------------------------------------------------------- |
| `src/layouts/Base.astro` | Title, description, canonical URL, Open Graph and Twitter tags, favicon, theme colour |
| `src/pages/`             | One `.astro` file per page; static HTML by default                                    |
| `src/components/`        | React islands (placed with a `client:` directive) and shadcn/ui components in `ui/`   |
| `src/styles/`            | The Tailwind CSS v4 entry and `theme.css`, generated from `tokens.json`               |

## Theme

`tokens.json` holds the design tokens (W3C format). Vesper's neutral placeholder is replaced
with the designer's `plan/design/tokens.json`; then `pnpm run theme` regenerates
`src/styles/theme.css`, and `pnpm run theme:check` fails while the two disagree.

## Scripts

`pnpm install`, then `pnpm run dev`. The checks, each one of Vesper's command gates and a step in
`.github/workflows/ci.yml`: `theme:check`, `check` (`astro check`), `format:check` and `build`.
