# DESIGN_TOKENS: broken variant

Promise broken: No raw colour or px outside src/styles/theme.css (R4).

Change: Adds the Tailwind arbitrary value `bg-[#f5e6c8]` to a component.

Evidence: [verified] `node .vesper-design/gate.ts tokens` reports `src/components/Details.tsx:32: raw value #f5e6c8`. Inconclusive against the seed overall: the seed already fails on the theme-color meta tags in src/layouts/Base.astro (#ffffff, #09090b), which J_PAGE must remove or replace (see the hand-off).
