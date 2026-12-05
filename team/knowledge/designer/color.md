---
title: Colour - palettes, contrast and dark mode
tags: [design, color, palette, contrast, dark mode, tokens]
last_checked: 2026-12-05
sources: [https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html, https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html, https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html, https://evilmartians.com/chronicles/oklch-in-css-why-quit-hsl, https://tailwindcss.com/docs/colors]
licence: Our own words; no third-party text quoted. WCAG thresholds are facts from the W3C pages listed.
---
# Colour

A palette is a small system: neutrals that carry most of the page, one accent that carries
attention, and semantic colours that carry status. Build it in OKLCH so steps of lightness look
even across hues, and name every token by purpose.

## Build the palette in OKLCH

OKLCH gives lightness (L, 0 to 1), chroma (C, colourfulness) and hue (H, degrees). Equal steps
in L look like equal steps to the eye, which HSL does not give: an HSL yellow and blue at the
same "lightness" look nothing alike. Make each colour a ramp of about ten steps from L 0.98 to
L 0.15, keeping the hue fixed and lowering chroma at the light and dark ends, where screens
cannot show strong colour. Tailwind v4's own palette is defined in OKLCH, so tokens drop
straight into its theme.

## Hue-biased neutrals

Pure greys (chroma 0) are what the stock shadcn theme ships (anti-pattern AP-03) and they look
lifeless next to a brand colour. Give the neutral ramp a small chroma (0.005 to 0.02) toward the
brand hue, or toward its complement for contrast: warm neutrals (H 60 to 90) for food, craft and
hospitality; cool neutrals (H 230 to 260) for finance, tools and health. Most of the interface
is neutral: backgrounds, surfaces, borders, body text.

## One accent

Pick one accent hue from the brief and use it for the primary action, the current selection,
links and focus. Everything else stays neutral. A second accent is allowed only for a clear
second job (for example highlighting new items) and must never compete with the primary action.
Do not reach for indigo or violet by default (AP-01); derive the accent from the brand, the
audience and the references. Check the accent at its button step against white or dark text
before committing to it.

## Semantic colours

Success, warning, danger and info each get a short ramp (a background tint, a border, a text
step and a solid step). Keep them distinct from the accent: if the brand accent is green, move
success toward teal or rely on an icon and label. Status never relies on colour alone: pair it
with an icon, a word or a pattern, because about one man in twelve has a colour vision
deficiency (WCAG 1.4.1, use of colour).

## Contrast rules

WCAG 2.2 level AA, which every Vesper design must meet:

- Body text and small labels: at least 4.5:1 against their background.
- Large text (at least 24 px regular, or about 18.7 px bold): at least 3:1.
- Interface components and meaningful graphics (input borders, focus rings, icons that carry
  meaning, chart lines): at least 3:1 against what is next to them (WCAG 1.4.11).
- Placeholder text and disabled controls: placeholders must still meet 4.5:1 if they carry
  information; disabled controls are exempt but should still be visibly controls.

Check contrast on the real surface, including tinted cards, images and gradients, in both themes.
Grey text on a coloured surface usually fails (AP-06): use the surface hue's own dark or light
step instead.

## Dark mode pairs

Dark mode is a second palette, not an inversion. Base background around L 0.15 to 0.22 with the
same hue bias as the light theme, never pure black (AP-13). Raised surfaces get lighter, not
shadowed: each elevation step adds about 0.03 to 0.05 L. Body text sits around L 0.90 to 0.95,
not pure white. Lower the accent's chroma a little and raise its lightness so it does not
vibrate on dark grounds, then recheck contrast: a button colour that passes on white often
fails on near-black. Define light and dark values for every token in `tokens.json` and switch
with a class or `prefers-color-scheme`; components never pick colours themselves.

## Palettes by product type and mood

Starting points to adapt to the brief, never to copy as-is.

| Product and mood | Neutrals | Accent | Notes |
| --- | --- | --- | --- |
| Bakery, cafe, local food: warm, handmade | Cream and warm grey (H 70 to 85) | Terracotta, burnt orange or deep red | Photography carries colour; keep UI quiet |
| Florist, wellness: soft, natural | Off-white with a green bias | Sage or muted rose | Low chroma overall; one deeper step for actions |
| Fintech, banking: trustworthy, precise | Cool slate (H 240 to 255) | Deep green or teal | Red and green for amounts need icons or signs too |
| Developer tool: focused, technical | Near-black dark theme first, hue-biased | One vivid accent (lime, amber or cyan) | Syntax colours are a separate semantic set |
| Health, care: calm, clear | White and cool grey | Blue-green | Large type, high contrast, nothing alarming by default |
| Kids, games, creative: playful | Light warm neutrals | Two or three saturated hues with distinct jobs | Keep text colour neutral for readability |
| Luxury, hospitality: quiet, premium | Deep warm neutral or ivory | Desaturated brass or oxblood | Mostly typography and space; colour sparingly |
| Operations dashboard: dense, legible | Neutral light theme with tinted surfaces | Brand accent for actions only | Data colours come from data-viz.md, not the accent |

## Tokens

Name colours by job (`color-bg`, `color-surface`, `color-border`, `color-text`,
`color-text-muted`, `color-accent`, `color-accent-text`, `color-danger`), each mapping to a ramp
step per theme. Source code uses only these tokens; raw hex, rgb, hsl or oklch values outside
the generated theme files fail the token-compliance gate (P4-T3).
