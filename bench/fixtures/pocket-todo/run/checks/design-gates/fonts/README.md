# Fonts for the Notebook direction

| Face | Role | File(s) | Source | Licence |
| --- | --- | --- | --- | --- |
| Fraunces (variable: wght 100-900, opsz 9-144) | Display: list name headline, list names in the index, dialog title, empty-state line | `fraunces-latin-opsz-normal.woff2`, `fraunces-latin-ext-opsz-normal.woff2` | npm `@fontsource-variable/fraunces@5.3.1`, `files/` | SIL OFL 1.1, `OFL-Fraunces.txt` (copied from the package's LICENSE) |
| DM Sans (variable: wght 100-1000, opsz 9-40) | Body and UI: todos, labels, buttons, counts (tabular figures), status | `dm-sans-latin-opsz-normal.woff2`, `dm-sans-latin-ext-opsz-normal.woff2` | npm `@fontsource-variable/dm-sans@5.3.1`, `files/` | SIL OFL 1.1, `OFL-DMSans.txt` |

SHA-256 (as copied on 10 Dec 2026):

```
7234ed860a9cc83045413c4faee63c960a8f2d1917adcf728119307d56e0d783  fraunces-latin-opsz-normal.woff2
a2930b27d13a228bd9ab6a49269b5f800237892ad560cb9dd7fab01b1620f88e  fraunces-latin-ext-opsz-normal.woff2
ca72d2bcea8f4daa783dbdfa2d9b46068c3ce38168e05918fb867aa453b4f890  dm-sans-latin-opsz-normal.woff2
5d18d31d23ada61ebee1d589b11d5da30db9e158f589d5e35221ba2b1a45de54  dm-sans-latin-ext-opsz-normal.woff2
```

Only the normal (upright) styles are shipped: the design uses no italics. Latin-ext is split by
`unicode-range`, so a browser downloads it only for names such as "Łódź" or "Đorđe".
`fonts.css` holds the `@font-face` rules; the frontend copies the `.woff2` files into the app
(e.g. `src/assets/fonts/`), keeps the two OFL texts beside them and lists both faces in the
project's third-party notices. No `<link>` to any font host, no `@import url(http...)`.
Preload only `fraunces-latin-opsz-normal.woff2` and `dm-sans-latin-opsz-normal.woff2`.
