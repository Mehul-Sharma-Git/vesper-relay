# APP_THEME broken variant

Promise it breaks: theme.css is generated from tokens.json and never edited by hand (scripts/theme.mjs).

Change: change.patch edits one colour in src/styles/theme.css by hand (#1f2937 to #1f2938).

Evidence: [verified] `node scripts/theme.mjs --check` exits 0 on the seed and 1 with the patch.
