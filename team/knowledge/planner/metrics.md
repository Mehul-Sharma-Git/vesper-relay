---
title: Metrics - success measures a project can observe
tags: [metrics, success measure, leading, lagging, guardrail, heart, north star, outcome]
last_checked: 2026-12-22
sources: [https://www.gov.uk/service-manual/measuring-success/how-to-set-performance-metrics-for-your-service, https://research.google/pubs/measuring-the-user-experience-on-a-large-scale-user-centered-metrics-for-web-applications/, https://www.interaction-design.org/literature/article/google-s-heart-framework-for-measuring-ux, https://www.heartframework.com/, https://amplitude.com/blog/product-north-star-metric]
licence: Our own words. The purpose-to-measure steps are adapted from the GOV.UK Service Manual (Crown copyright, Open Government Licence v3.0); HEART (Google) and the north-star measure are ideas, not text.
---
# Metrics: success measures a project can observe

`problem.success` in `plan/planning.json` is one sentence the owner can check after delivery. Choose it
before the solution, or the solution will choose it for you.

## Pick the size that fits

| Project | Use |
| --- | --- |
| A fix or a small build | A single checkable outcome: "the export opens in Excel with accents intact" |
| A site | One visitor action the owner already notices: calls, bookings, fewer repeated questions |
| A product with users | One north-star measure, one or two leading measures, and one guardrail |

Most Vesper projects need the first or second row. A dashboard for one landing page is
gold-plating.

## Make it observable

- Name who looks, where, and when: "the owner counts the calls in the first month".
- Use what already exists: the phone, the inbox, the till, the server's own log. A new analytics
  tool is a decision for the owner, with privacy attached (`privacy-and-compliance.md`).
- Write down today's number, even a rough one. Without a baseline, no change can be seen.
- Say what result would make the owner stop or change course. If no result would, it is not a measure.
- A gate passing is not a success measure. Gates prove it was built as agreed; the measure says whether
  it was worth building.

## Leading, lagging and guardrail measures

- **Lagging:** the result that matters, seen late (shifts that ran short this month).
- **Leading:** an early sign that moves first and that you can influence (offers taken within 24
  hours). Say why you believe it leads to the result; that belief is an assumption.
- **Guardrail:** what must not get worse while you improve the rest (no shift shows two people; the page
  stays readable within 2.5 seconds).

A target with no guardrail invites the wrong fix: calls fall if the phone number is hard to find.

## HEART

Google's five kinds of user-experience measure. Choose the one or two that fit the goal; the
framework was never meant to be filled in completely.

| Kind | Asks | Example |
| --- | --- | --- |
| Happiness | How do people feel about it? | One question after a swap |
| Engagement | How much do they choose to use it? | Little meaning for a tool people must use at work |
| Adoption | How many start? | Staff who offered or took a shift in the first two weeks |
| Retention | How many come back? | Still used in month three |
| Task success | Can they do it, how fast, with how many errors? | Offers finished out of offers started |

Work from **goal** to **signal** (what people would do if the goal were met) to **metric** (that signal,
counted over a period). Starting from what is easy to count gives numbers nobody acts on.

## North-star measure

For a product that will keep growing, name one measure that rises only when a customer gets what they
came for: "shifts covered without the manager's help", not "registered users". It should follow from
the problem statement, move early enough to guide work, and be hard to raise by annoying people. A
small build has no north star; do not invent one.
