---
name: web-performance
description: Use when a frontend job adds a page, a heavy dependency, images, fonts or third-party scripts, or when Core Web Vitals or the bundle budget must be shown.
---

# Web performance

Every page meets Core Web Vitals "good" at the 75th percentile, on a
mid-range phone over a slow 4G network:

| Metric | Good | Usual causes when it fails |
| --- | --- | --- |
| LCP (Largest Contentful Paint) | ≤ 2.5 s | A large or late hero image, render-blocking CSS or fonts, a client-rendered first screen |
| INP (Interaction to Next Paint) | ≤ 200 ms | Long tasks in event handlers, heavy re-renders, hydration of too much at once |
| CLS (Cumulative Layout Shift) | ≤ 0.1 | Images and embeds without size, late fonts, content inserted above what the user reads |

## Bundle budget

The plan sets a budget for the initial JavaScript, compressed; without
one, use 170 kB for an app's first route and 50 kB for a landing page.
Measure the build output (the bundler's report, or the compressed size of
the chunks the first page loads), and keep it under. Split by route,
import heavy libraries (charts, editors, maps) lazily where they are used,
and prefer a smaller library only if the approved spec lists it.

## Habits

- Images: modern formats (AVIF, WebP), explicit width and height, `srcset`
  for the widths the design uses, `loading="lazy"` below the fold and
  `fetchpriority="high"` on the LCP image.
- Fonts: self-hosted WOFF2, subset, `font-display: swap`, the display face
  preloaded, with a fallback whose metrics are adjusted (`size-adjust`) so
  the swap does not shift the layout.
- Animate only transform and opacity; long lists are virtualised; expensive
  work in a handler yields to the browser (`scheduler.yield()` or a
  `setTimeout`) before updating the screen.
- Third-party scripts only if the spec lists them, loaded after the page
  is interactive.

## Show it

Measure the built app, not the dev server: run Lighthouse (or
Playwright with a performance trace) at 375 px with mobile throttling on
each page the job changed, and report LCP, CLS and Total Blocking Time
(lab stand-in for INP), and the initial JavaScript against the budget.
Name the page, the conditions and the numbers in the hand-off; a number
without its conditions is not evidence.
