---
title: Typography - pairings, scales, measure and defaults to avoid
tags: [design, typography, fonts, type scale, readability]
last_checked: 2026-12-05
sources: [https://practicaltypography.com/line-length.html, https://fonts.google.com/knowledge, https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html, https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html, https://web.dev/articles/font-best-practices]
licence: Our own words; no third-party text quoted. Faces named here are on Google Fonts under the SIL Open Font License unless the line says otherwise.
---
# Typography

Type carries most of a product's personality and most of its usability. Choose it on purpose,
for a mood the brief names, then hold it to a scale.

## Three roles: display, body, utility

Pick faces by role, not by page. The display face sets the mood on headlines and large numbers;
it can be expressive because it is read in a few words at large sizes. The body face carries
paragraphs, labels and form text; it must read well at 14 to 18 px, have a sturdy regular and
medium weight, and clear figures. The utility face is a monospace or a condensed sans for code,
data tables, timestamps, prices or small caps labels. Two families are usually enough (display
plus body, with the body's tabular figures as the utility); three is the maximum. Use at most
four weights in total across the page.

## Pairings by mood

Each line is display + body (+ utility). All are OFL faces on Google Fonts; self-host them.

| Mood | Display | Body | Utility |
| --- | --- | --- | --- |
| Warm, local, handmade (bakery, cafe, florist) | Young Serif or DM Serif Display | Work Sans or DM Sans | DM Mono |
| Editorial, literary, considered | Fraunces (use its optical size axis) | Newsreader or Source Serif 4 | IBM Plex Mono |
| Calm, premium, hospitality | Cormorant Garamond (large sizes only) | Jost | Jost small caps |
| Precise, technical, developer tools | IBM Plex Sans Condensed | IBM Plex Sans | IBM Plex Mono or JetBrains Mono |
| Bold, loud, campaign | Archivo Black or Anton | Archivo | Space Mono |
| Friendly, approachable consumer app | Bricolage Grotesque | Nunito Sans | Nunito Sans tabular figures |
| Swiss, neutral, information first | Instrument Sans | Instrument Sans | JetBrains Mono |
| Data dense, finance, operations | Inter Tight (headings) | Inter with tabular figures | JetBrains Mono |

A pairing works when the two faces differ clearly in one property (serif against sans, wide
against condensed, geometric against humanist) and agree in another (similar x-height or
similar stroke contrast). Two faces that are almost the same look like a mistake.

## Type scale

Use a modular scale: a base size and one ratio. Product UI that shows a lot of information
wants a tight ratio (1.125 to 1.2); marketing pages and editorial sites can use 1.25 to 1.333,
and a single hero headline may jump further. Base body size is 16 px (1rem) on the web, 17 or
18 px for long reading. Round the results to whole pixels and give each step a token name by
purpose (`text-caption`, `text-body`, `text-title`, `text-display`), not by size. On narrow
screens step the two or three largest sizes down with `clamp()` so a headline never wraps to
one word per line; leave body size alone.

## Measure and line height

Keep paragraphs to roughly 45 to 75 characters per line (around 66 is the classic target);
set `max-width` in `ch` on text blocks, never let body text run the full width of a wide
screen. Line height for body text is 1.4 to 1.6; headings tighten to 1.05 to 1.2 as they grow.
Wider measures need more line height. Space paragraphs with margin, not blank lines, and set
letter-spacing slightly negative only on large display sizes, slightly positive on small caps
and all-caps labels.

## Defaults to avoid, and when they are fine

Inter, Roboto and Arial (and the system stack: system-ui, -apple-system, Segoe UI, Helvetica)
are what a page gets when nobody chose a face, so as the display face they read as "default".
The anti-pattern rule AP-07 fails a page whose h1 or h2 uses one of them. They are fine as the
body or UI face when chosen for a reason: Inter for dense product UI with tabular figures,
Roboto in an Android-flavoured app, the system stack for an internal tool where loading no font
is the point. Also close to defaults now: Poppins, Montserrat, Space Grotesk and Plus Jakarta
Sans; use them only when the brief points there.

## Numbers and data

Turn on tabular figures (`font-variant-numeric: tabular-nums`) wherever numbers line up: tables,
prices, timers, dashboards. Use lining figures in UI and old-style figures only in running text
of editorial pages. Right-align numeric columns. Check the face has a clear distinction between
1, l and I and between 0 and O before using it for codes or IDs.

## Loading fonts

Self-host WOFF2 files (the sandbox and many users cannot reach font CDNs), subset to the needed
scripts, preload only the one or two files used above the fold, and use `font-display: swap`
with a fallback whose metrics are adjusted (`size-adjust`, `ascent-override`) so the swap does
not shift layout. Prefer one variable font file over several static weights.

## Accessibility

Size text in rem so it follows the user's settings; the page must survive 200 percent zoom and
the WCAG text-spacing overrides without clipping. Body text never below 14 px, 16 px preferred.
Do not set long passages in all caps, italic or a light weight; do not use a script or display
face for anything longer than a phrase. Contrast rules are in color.md.
