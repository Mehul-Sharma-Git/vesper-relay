---
title: Anti-patterns - the generic AI look and how to detect it
tags: [design, anti-patterns, generic, gates, review]
last_checked: 2026-12-05
sources: [https://superdesign.dev/blog/why-ai-design-looks-generic, https://prg.sh/ramblings/Why-Your-AI-Keeps-Building-the-Same-Purple-Gradient-Website, https://ui.shadcn.com/docs/theming, https://github.com/anthropics/skills]
licence: Our own words; no third-party text quoted. The shadcn theme values are facts copied for detection only.
---
# Anti-patterns: the generic AI look

When a brief is vague, a model returns the most common answer it has seen: Inter, an indigo to
purple gradient, a centred hero over three identical cards, the stock shadcn theme. Each is fine
once; together they say "nobody designed this". This file names each look, says why it reads as
generic and what to do instead, and gives the design gates (P4-T3) a rule to detect it.

## How the rules work

Every entry below has exactly one of two things. A fenced `json` block is a machine rule the
anti-pattern lint runs; a line starting `Review only:` marks a look only a person (the designer
as reviewer, or the owner) can judge, with the reason. Rule kinds:

- `source`: `pattern` is a regular expression tested against each source file whose extension is
  in `files`; any match fails. Run it with the `u` flag (and `i` when `ignore_case` is true).
  `fails` lists text the rule must catch and `passes` text it must leave alone; a test proves
  both, so a rule cannot drift into catching nothing or everything.
- `share`: counts `pattern` and `among` across all matching files; the check fails when the
  pattern has at least `min_count` hits and more than `max_share` of the `among` hits.
- `dom`: a check on the rendered page in a browser at each of `widths` (px), light and dark,
  described in `test` precisely enough to implement with computed styles.

Patterns use only the syntax JavaScript and Python spell the same way: no lookbehind, no named
groups, no inline flags. Skip generated token and theme files only where an entry says so, and
skip tests and fixtures for the copy rules.

## AP-01 Indigo and purple gradients

The single most recognisable AI default: a hero or button washed from indigo to violet or pink.
It signals "template" before anyone reads a word, and it rarely has anything to do with the
brand. Do instead: one accent hue chosen from the brief (see color.md), used flat; if a gradient
earns its place, build it from two neighbouring brand tokens, not from Tailwind's indigo row.

```json
{"check": "source", "files": ["tsx", "jsx", "html", "css", "astro", "vue", "svelte"],
 "pattern": "(?:from|via|to)-(?:indigo|purple|violet|fuchsia)-[0-9]{2,3}|linear-gradient\\([^)]*(?:indigo|purple|violet|#6366f1|#4f46e5|#8b5cf6|#7c3aed|#a855f7)",
 "ignore_case": true,
 "fails": ["<section className=\"bg-gradient-to-br from-indigo-500 via-purple-500 to-pink-500\">",
           ".hero { background: linear-gradient(135deg, #6366f1, #a855f7); }"],
 "passes": ["<section className=\"bg-surface text-ink\">", ".hero { background: var(--color-surface); }",
            "<p className=\"text-indigo-700\">Label</p>"]}
```

## AP-02 Centred hero followed by three identical cards

A centred headline, a sub-line, two buttons, then a row of three equal cards each with an icon,
a title and two lines of copy. It is the median landing page. Do instead: let the product's main
job set the composition (see layout-patterns.md): show the product, lead with one concrete claim,
give features unequal weight by importance, or use a list, a comparison or a demo.

```json
{"check": "dom", "widths": [1280],
 "test": "The first section after the site header has a centred h1 (computed text-align center on the h1 or its block container), and that section or the next one contains a row of exactly three sibling elements with equal widths (within 2 px), the same top offset, and the same child tag sequence, each holding a heading and a paragraph."}
```

## AP-03 Stock shadcn theme

shadcn/ui is a good base, but its default theme is now itself a recognisable AI look, because
v0 and many tools ship it untouched: achromatic greys, a near-black primary, the default chart
colours. Do instead: generate the theme from the designer's tokens (hue-biased neutrals, the
brand accent, your own radius scale). The rule matches the stock neutral values of the current
Tailwind v4 theme and the old v3 slate and zinc primaries; it runs on CSS including the theme
file, because that file is where a stock theme lives.

```json
{"check": "source", "files": ["css"],
 "pattern": "--[a-z0-9-]+:\\s*oklch\\(0\\.(?:145|205|269|556|708|922|97|985) 0 0(?: / [0-9]+%)?\\)|--chart-1:\\s*oklch\\(0\\.646 0\\.222 41\\.116\\)|--primary:\\s*(?:222\\.2 47\\.4% 11\\.2%|240 5\\.9% 10%)",
 "fails": ["  --primary: oklch(0.205 0 0);", "  --border: oklch(1 0 0 / 10%);\n  --muted-foreground: oklch(0.708 0 0);",
           "  --chart-1: oklch(0.646 0.222 41.116);", "  --primary: 222.2 47.4% 11.2%;"],
 "passes": ["  --primary: oklch(0.42 0.11 152);", "  --muted-foreground: oklch(0.55 0.02 250);",
            "  --radius: 0.375rem;"]}
```

## AP-04 Emoji used as icons

Rockets, sparkles and lightning bolts in headings and feature cards. Emoji render differently on
every platform, carry no consistent stroke or size, are read aloud by screen readers by name,
and look like a first draft. Do instead: one icon set with a consistent stroke (lucide is the
shadcn default; re-weight it to match the type), marked `aria-hidden` when decorative. Emoji in
user content or product data are fine; keep them out of interface source.

```json
{"check": "source", "files": ["tsx", "jsx", "html", "astro", "vue", "svelte"],
 "pattern": "[🌀-🫿✨⚡✅⭐]",
 "fails": ["<span className=\"text-2xl\">🚀</span>", "<h3>✨ AI-powered insights</h3>"],
 "passes": ["<RocketIcon aria-hidden=\"true\" className=\"size-5\" />", "<h3>Faster checkout</h3>"]}
```

## AP-05 Nested cards

A card inside a card inside a section that looks like a card: borders and shadows stacked until
nothing has an edge that means anything. Do instead: one level of container per group; separate
items inside a card with spacing, a divider or a subtle background step, not another card. A
control is not a card: a button or a radio tile's indicator inside a card is fine.

```json
{"check": "dom", "widths": [375, 1280],
 "test": "Call an element card-like when it is not a control (a link, a button, a form field, a label, a summary, or an element with a button, link, radio, checkbox, switch, tab, option or menu item role) and sits inside no control other than a link, has a visible border or a box-shadow, a border-radius above 0, and a background colour that differs from its nearest painted ancestor. The check fails when a card-like element contains another card-like element as a descendant."}
```

## AP-06 Grey text on colour

Neutral grey body text placed on a coloured panel or button. It looks muddy, usually fails
contrast, and shows the colours were never checked together. Do instead: on a coloured surface,
use that hue's own dark or light step for secondary text (see color.md), or white/near-black
with reduced weight rather than grey.

```json
{"check": "dom", "widths": [375, 1280],
 "test": "For every visible text node, take the computed colour of its element and the background of its nearest ancestor with a non-transparent background colour, both converted to OKLCH. The check fails when the text has chroma below 0.03 and lightness between 0.35 and 0.80 while that background has chroma above 0.08."}
```

## AP-07 Default fonts as the display face

Inter, Roboto, Arial or the system stack on headlines, because nothing else was chosen. Body
text in Inter can be a fine choice for a dense product UI; a headline in it says no type
decision was made. Do instead: pick a display face by mood (see typography.md) and keep the
neutral face for body and UI text.

```json
{"check": "dom", "widths": [1280],
 "test": "Read the first family named in the computed font-family of every visible h1 and h2. The check fails when it is Inter, Roboto, Arial, Helvetica, Helvetica Neue, system-ui, -apple-system, BlinkMacSystemFont, Segoe UI or a generic family (sans-serif, serif), or when that family is not among the loaded faces in document.fonts."}
```

## AP-08 One radius everywhere (`rounded-lg` on everything)

Every box, button, input, badge and image at the same `rounded-lg`. Radius should follow size
and role: small controls tighter, large surfaces softer or square, pills only for tags and
toggles. A single value on everything flattens the hierarchy. Do instead: a radius scale in the
tokens (for example 2, 6, 12 px plus full) mapped to component sizes.

```json
{"check": "share", "files": ["tsx", "jsx", "html", "astro", "vue", "svelte"],
 "pattern": "(?:^|[\\s\"'`])rounded-lg(?=[\\s\"'`])",
 "among": "(?:^|[\\s\"'`])rounded(?:-[a-z0-9]+)?(?=[\\s\"'`])",
 "max_share": 0.6, "min_count": 8,
 "fails": ["<div className=\"rounded-lg border\"><img className=\"rounded-lg\" /><button className=\"rounded-lg\" /><input className=\"rounded-lg\" /><span className=\"rounded-lg\" /></div>",
           "<Card className=\"rounded-lg\" /><Badge className=\"rounded-lg\" /><Dialog className=\"rounded-lg\" /><Avatar className=\"rounded-full\" /><Tile className=\"rounded-lg\" />"],
 "passes": ["<div className=\"rounded-lg border\"><img className=\"rounded-sm\" /><button className=\"rounded-md\" /><input className=\"rounded-md\" /><span className=\"rounded-full\" /></div>",
            "<Card className=\"rounded-xl\" /><Badge className=\"rounded-full\" /><Dialog className=\"rounded-lg\" /><Avatar className=\"rounded-full\" /><Tile className=\"rounded-lg\" />"]}
```

## AP-09 Gradient text on headings

A headline filled with a gradient through `background-clip: text`. It is the second most common
AI flourish after the purple wash, it lowers contrast at one end of the gradient, and it makes
selection and high-contrast modes look broken. Do instead: carry emphasis with weight, size,
a second typeface or a single accent colour.

```json
{"check": "source", "files": ["tsx", "jsx", "html", "css", "astro", "vue", "svelte"],
 "pattern": "(?:^|[\\s\"'`])bg-clip-text(?=[\\s\"'`])|background-clip:\\s*text",
 "fails": ["<h1 className=\"bg-gradient-to-r from-sky-400 to-blue-600 bg-clip-text text-transparent\">",
           "h1 { -webkit-background-clip: text; background-clip: text; }"],
 "passes": ["<h1 className=\"font-display text-5xl text-ink\">", ".card { background-clip: padding-box; }"]}
```

## AP-10 Blurred colour blobs behind the hero

Large, heavily blurred circles of colour floating behind the content. They add paint cost,
fight the text for contrast and say nothing about the product. Do instead: real imagery,
product screenshots, a pattern drawn from the brand, or a plain surface. Backdrop blur for an
overlay over moving content is a different thing and is not caught here.

```json
{"check": "source", "files": ["tsx", "jsx", "html", "css", "astro", "vue", "svelte"],
 "pattern": "(?:^|[\\s\"'`])blur-(?:2xl|3xl|\\[[0-9]{2,3}px\\])(?=[\\s\"'`])|(?:^|[\\s;{])filter:\\s*blur\\((?:[4-9][0-9]|[1-9][0-9]{2,})px\\)",
 "fails": ["<div className=\"absolute -top-40 size-96 rounded-full bg-sky-400/30 blur-3xl\" />",
           ".glow { filter: blur(120px); }"],
 "passes": ["<div className=\"fixed inset-0 backdrop-blur-sm\" />", ".thumb { filter: blur(8px); }",
            ".sheet { backdrop-filter: blur(60px); }"]}
```

## AP-11 Stock marketing copy

"Unlock the power of", "supercharge", "seamless", "next-level", "elevate your". Copy written to
fill a slot rather than to tell someone what the product does. Do instead: say the concrete
thing (what a person can do, how fast, for whom) in the words the audience uses; take copy
from the brief and the owner's references.

```json
{"check": "source", "files": ["tsx", "jsx", "html", "astro", "vue", "svelte", "md", "mdx"],
 "pattern": "\\b(?:unlock the (?:power|potential)|supercharge|seamless(?:ly)?|revolutioni[sz]e|next[- ]level|elevate your|cutting[- ]edge|game[- ]chang(?:er|ing)|in today's fast-paced)\\b",
 "ignore_case": true,
 "fails": ["<p>Unlock the power of seamless collaboration.</p>", "title: Supercharge your workflow"],
 "passes": ["<p>Book a table for Friday in two taps.</p>", "<p>Invoices go out at 9:00 on the first of the month.</p>"]}
```

## AP-12 Placeholder content shipped

Lorem ipsum, "John Doe" and example addresses left in a candidate. Layout built around fake
text breaks on real text (longer names, longer translations, empty values). Do instead: design
with representative content from the brief, including the longest and the emptiest case.

```json
{"check": "source", "files": ["tsx", "jsx", "html", "astro", "vue", "svelte", "md", "mdx"],
 "pattern": "\\blorem ipsum\\b|\\b(?:john|jane) doe\\b|\\bexample@example\\.com\\b",
 "ignore_case": true,
 "fails": ["<p>Lorem ipsum dolor sit amet</p>", "{ name: \"John Doe\", role: \"Admin\" }"],
 "passes": ["<p>Open Tuesday to Sunday, 8:00 to 15:00</p>", "{ name: \"Amara Okafor\", role: \"Admin\" }"]}
```

## AP-13 Pure black dark mode

Dark mode made by swapping the page to `#000` with white text. Pure black against pure white
glares, smears on OLED screens when scrolling, and leaves no room for raised surfaces. Do
instead: a dark neutral with the same hue bias as the light theme (OKLCH lightness about
0.15 to 0.22), surfaces a step lighter, text slightly off-white (see color.md).

```json
{"check": "source", "files": ["css"],
 "pattern": "(?:--background|--color-background|background(?:-color)?)\\s*:\\s*(?:#000(?:000)?\\b|black\\b|oklch\\(0 0 0\\)|rgb\\(0,? ?0,? ?0\\))",
 "ignore_case": true,
 "fails": [".dark { --background: #000; }", "body { background-color: black; }"],
 "passes": [".dark { --background: oklch(0.18 0.012 250); }", ".overlay { background: rgb(0 0 0 / 0.5); }"]}
```

## AP-14 Announcement pill above the hero headline

A small rounded badge ("New", a sparkle, "Now with AI") sitting over the headline. Copied from
product launch pages, it is now filler. Do instead: only when there is real news, with a link
to it; otherwise start with the headline.

Review only: a pill can carry real, linked news; only a person who knows the product can tell an announcement from decoration.

## AP-15 Tinted icon circle on every feature

Every feature led by the same icon in a soft-tinted circle or rounded square, then a bold title
and two lines. Do instead: show the feature (a cropped screenshot, a number, an example), and
vary weight by how much the feature matters.

Review only: icons above items are sometimes the clearest option for a scan list; judging whether they add meaning needs the content in front of you.

## AP-16 Invented social proof

A "trusted by" row of placeholder logos, made-up testimonials, round-number stats ("10k+
users"). It is untrue and readers spot it. Do instead: leave the slot out until the owner
provides real evidence, or show a real customer quote with a name the owner can confirm.

Review only: whether a logo, quote or number is real needs the owner's evidence, which markup cannot show.

## AP-17 Same section rhythm all the way down

Every section the same height, the same centred heading, the same padding, alternating left
and right image blocks. The page has no pace and no climax. Do instead: vary density and width
by purpose (a dense comparison, an airy statement, a full-bleed image) and give the page one
section that is clearly the most important.

Review only: rhythm is about the sequence as a whole; spacing values alone cannot tell deliberate repetition from monotony.

## AP-18 Hover lift on everything

Every card and button scales or rises on hover, whether it is clickable or not. Motion then
stops meaning "you can act here". Do instead: a hover response only on interactive elements,
matching what the click will do (see motion.md); nothing on static content.

Review only: a hover effect is right or wrong depending on whether the element is interactive, which the reviewer checks against the component inventory.
