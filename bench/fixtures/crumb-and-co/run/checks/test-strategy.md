# Test strategy: Crumb & Co. landing page (P4-G)

The owner's testing line (ADR-0002) decides unit tests; with "none", the hours logic and the mailto builder are tested by G_SITE's clock and mailto scenarios, not by unit tests (planner, after critique 7, P4-G). QA owns the contract,
integration and end-to-end gates below. Each gate's failure-path matrix is in
`plan/planning.json` (`failure_paths`); each gate's broken variant is in `checks/_broken/<ID>/`.

## Risks and the gate that covers each

| Risk | Level | Check |
| --- | --- | --- |
| Open now computed in the browser's time zone, not Europe/London; summer time ignored | End to end (fixed clocks, browser in New York) | G_SITE |
| Open-now decided at build time and baked into the HTML | End to end (JavaScript off) | G_SITE |
| Wrong day marked Today; Monday (closed all day) mishandled | End to end (Thursday, Monday, Sunday clocks) | G_SITE |
| Hours, address, phone or email vanish without JavaScript | End to end (JavaScript off, 375 and 1280 px) | G_SITE |
| Status or what is baked below the first screen on a phone | End to end (375x667) | G_SITE |
| A third-party request (fonts, map tiles, analytics) | End to end (every scenario records requests) | G_SITE |
| mailto: subject/body not following the choice, or not URL-encoded ('&' in "Crumb & Co." splits the body) | End to end (choose, re-choose) | G_SITE |
| A second copy of the bakery's data (hours, prices, contact details, bakes, flavours) in a component, island or page (stays stale when the owner edits src/content/bakery.ts) | Contract (source scan of src/, except src/content/ and story files) | G_SITE |
| Content text rendered as markup (A3) | Contract (source scan) | G_SITE, SITE_CHECK |
| Horizontal scroll at 320 px; two h1s; missing landmarks; skip link not first by keyboard | End to end (320/375/1280, keyboard Tab/Enter) | G_SITE |
| 404 returns 200 or a bare page | Integration (static server falls back to 404.html with status 404) | G_SITE |
| Raw colours or px outside the generated theme | Contract (source scan) | DESIGN_TOKENS |
| Generic look (stock shadcn theme, default fonts, nested cards, grey on colour) | Contract + rendered DOM | DESIGN_ANTIPATTERNS |
| WCAG A/AA violations in light or dark | Integration (axe-core, 375/1280, light/dark) | DESIGN_A11Y |
| Motion under prefers-reduced-motion | Integration | DESIGN_MOTION |
| Page drifts from the approved mocks | Integration (pixel diff, 5%) | DESIGN_FIDELITY |
| A component state built without a story; a story with an axe violation | Integration (Storybook static build) | DESIGN_STORIES |
| theme.css edited by hand | Contract | SITE_THEME |
| Types, format, build, Storybook build broken; CI drifting from the gates | Contract | SITE_CHECK, SITE_FORMAT, SITE_BUILD, SITE_STORYBOOK (CI drift: vesper.ci, vesper.actionlint) |

## Coverage limits (residual risks)

- **Full-depth extras left out this round** (30-minute limit, planner's instruction): no Firefox or
  WebKit run, no load test, no baseline security scan, no Core Web Vitals, no mutation testing
  (Gremlins/StrykerJS). G_SITE runs Chromium only, one run per width. The planner puts this
  to the owner as a risk.
- **Fidelity covers two screens only**: `landing` at `/` and `404` at `/404`. The
  `landing-monday`, `landing-cake-choice` and `landing-nojs` mocks are states of `/`. The fidelity
  gate fixes one clock per screen but can't click a choice or turn JavaScript off, so it can't reproduce them. G_SITE
  checks those states by behaviour, not by pixels; the designer's review sees the side-by-sides.
- **The fidelity comparison runs on the mock's clock.** `checks/design-gates/config.json` fixes the
  landing and 404 screens at Thursday 10 Dec 2026 10:40 London (the moment the mock shows), so the
  status strip's text matches the mock on any day the gate runs. Other days' statuses are checked by
  G_SITE's clock scenarios, not by pixels.
- G_SITE checks text, roles and links, not the mock's markup; it doesn't judge visual design. The
  automated axe scan isn't an accessibility verdict: only the Tab-to-skip-link keyboard route
  is driven. 200% text resize (check_wide_header_and_text at 640 CSS px) and WCAG 2.4.11 for the sticky strip
  (check_strip_never_covers) are automated by G_SITE; other zoom levels are not.
- No known-good build exists yet. prove-checks runs against the seed, which fails every gate
  except SITE_THEME, SITE_CHECK, SITE_FORMAT and SITE_BUILD [assumed for the last three; no
  node_modules here]. Those variants are reported inconclusive; each note.md names the evidence
  gathered instead (the same break applied to the approved mocks).
