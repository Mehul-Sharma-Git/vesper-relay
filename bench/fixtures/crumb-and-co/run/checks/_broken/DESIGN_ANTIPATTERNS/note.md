# DESIGN_ANTIPATTERNS: broken variant

Promise broken: Not the stock shadcn theme (anti-pattern AP-03, R4).

Change: Adds shadcn's stock neutral variables (`--primary: oklch(0.205 0 0)` and two more) to global.css, as `npx shadcn init` would.

Evidence: [verified] the gate's sourceRules report three AP-03 hits in src/styles/global.css; the seed has none. The full gate then builds, which needs node_modules (not run here).
