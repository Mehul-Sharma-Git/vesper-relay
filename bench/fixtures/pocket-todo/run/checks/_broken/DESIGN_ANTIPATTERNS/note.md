# DESIGN_ANTIPATTERNS broken variant

Promise it breaks: Not the stock shadcn look (anti-patterns.md AP-03; R8).

Change: files/ adds src/styles/shadcn-default.css: shadcn/ui's stock new-york neutral theme variables, unchanged.

Evidence: [verified] the gate's source rules (sourceRules) report AP-03 on the file; the seed has no finding. The full gate also builds Storybook, which could not run offline.
