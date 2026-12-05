---
title: References - turning the owner's references into a brief
tags: [design, references, brief, mobbin, direction]
last_checked: 2026-12-05
sources: [https://www.businesswire.com/news/home/20260511053592/en/Mobbin-Launches-MCP-Server-Giving-AI-Tools-621500-Real-App-Screens-to-Reference, https://superdesign.dev/blog/why-ai-design-looks-generic, https://www.nngroup.com/articles/design-critiques/]
licence: Our own words; no third-party text quoted.
---
# References

A model with no direction returns the average. References are how the owner gives direction
without being a designer: sites they love and dislike, screenshots, brand assets, adjectives.
The designer's first job is to turn them into a brief (`plan/design/brief.json`, P4-T2) that
names concrete design properties, not moods.

## Ask for the right references

Ask the owner for three adjectives the product should feel like, two or three sites or apps they
love (for any reason, not only competitors), one they dislike, the audience, anything that must
be avoided, and existing brand assets (logo, colours, fonts, photography). Ask what they love
about each site in their own words, then ask one follow-up that forces a choice ("the big
photography or the quiet type?"). Screenshots are better than links: sites change.

## Turn references into properties

For each reference, write down what it does in design terms: typeface roles and contrast, colour
temperature and how much colour, density and white space, grid and alignment, image style,
corner radius and borders, motion character, copy voice. Then find what the loved references
share and how the disliked one differs; that difference is often the clearest instruction.
"Feels premium" becomes "large serif headlines, warm off-white ground, one dark accent, wide
margins, no shadows, slow fades". Adjectives that do not turn into properties are asked about
again, not guessed.

## Write the brief

The brief records the three adjectives, the loved and disliked references with the properties
taken from each, the audience and their context, must-avoid items (always including the generic
looks in anti-patterns.md unless the owner wants one on purpose), and the brand assets. Each
direction the designer explores later (2 to 4, different in composition, not only colour) says
which brief properties it serves and which it trades away.

## Mobbin and other reference libraries

When the owner has configured the Mobbin MCP (it is paid and optional; Vesper never requires it),
the designer may search real app screens and flows for patterns: how others lay out a pricing
table, an onboarding flow, an empty state. Use it to learn the pattern and the edge cases, then
design your own version from the brief. Without Mobbin, use the owner's references and
layout-patterns.md. Never paste a library screenshot into a mock as if it were the design.

## Never copy a real brand

A reference shows a property to borrow, never a design to reproduce. Do not copy a real brand's
logo, name, wordmark, illustrations, photography, exact colour palette with its typeface, or a
recognisable page layout; do not make a page that could be mistaken for another company's. If the
owner asks for "exactly like X", explain this and offer a direction that takes the properties
they like from X. Fonts and images used in mocks must be licensed for the project (OFL fonts,
the owner's own photos, or clearly marked placeholders).

## Feedback in design terms

When the owner reacts to a direction, translate the reaction into properties before changing
anything: "too busy" might mean too many colours, too little white space, or too many type sizes.
Ask which, show a variant that changes one property, and record the decision in the brief so it
binds the next round.
