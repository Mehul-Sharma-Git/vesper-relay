# SITE_THEME: broken variant

Promise broken: theme.css is generated from tokens.json and never edited by hand (R4).

Change: Edits `--color-primary` in src/styles/theme.css without changing tokens.json, as a builder hand-tweaking a colour would. `pnpm run theme:check` must report theme.css out of date.

Evidence: The seed passes SITE_THEME, so this variant is conclusive against the seed [inferred from scripts/theme.mjs --check comparing the file byte for byte].
