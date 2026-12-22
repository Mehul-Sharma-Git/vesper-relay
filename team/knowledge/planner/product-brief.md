---
title: Product brief - the template for plan/product.md
tags: [product brief, template, product.md, scope, exclusions, delivery target, open questions, example]
last_checked: 2026-12-22
sources: [https://www.gov.uk/service-manual/user-research/start-by-learning-user-needs, https://www.gov.uk/service-manual/agile-delivery/how-the-discovery-phase-works, https://basecamp.com/shapeup/1.5-chapter-06]
licence: Our own words. The user-need idea is adapted from the GOV.UK Service Manual (Crown copyright, Open Government Licence v3.0); Shape Up is read for its idea only. The example projects are invented.
---
# Product brief: the template for `plan/product.md`

`plan/product.md` says what is being made and for whom, in words the owner would use. The tech
lead, the designer and QA all start from it, so a gap here becomes a guess in three places. Aim for
one page. How it is built belongs to `architecture.md`, how it looks to `design.md`, who decided what
to `decisions.md`.

## Template

```markdown
# Product: <name>
## User and journey
One person, the moment they need this, what they have in hand, each step, and how they know it worked.
## Scope
- What a person can do or see, one behaviour a line, with its limits (counts, lengths, sizes).
## Excluded
What a reasonable person might expect and will not get, each with "later" or "never" and why.
## Content
The real text, data, images and names: what exists, who supplies the rest, and who holds the rights.
## Delivery target
What is handed over, where it runs, on which devices, and how the owner starts it.
## Success measures
The one outcome the owner will check, how, and when. For a product: a leading measure and a guardrail.
## Open questions
Each question, who answers it, and which job waits for it. An open owner decision is listed here and in `planning.json`.
## Carried over
From earlier runs: decision records followed (ADR numbers), what is already built, risks already accepted.
```

## Writing it

- Write the journey first. Every scope line should serve a step in it; a line that serves none is a
  candidate for "Excluded".
- Give numbers for anything a gate will check: "up to 200 characters", "14 staff", "works at 320 px".
- Keep the owner's own names for things and use the same name everywhere.
- Mark what the owner said, what you propose and what is still open. A proposal is not a requirement
  until the owner agrees.
- "Excluded" is a promise too: a worker who builds an excluded item is out of scope.
- "Carried over" is empty on a first run. Say "none" rather than dropping the heading.

## Example: an app

```markdown
# Product: Shift Swap
## User and journey
Asha works the counter at a café with 14 staff. On Thursday evening, on her phone, she learns she
cannot work Saturday 8:00–14:00. She opens Shift Swap, picks that shift, taps "Offer" and adds a
short note. Ben sees it in the list of open shifts and takes it. Asha and the manager both see
"Ben is covering". She stops worrying.
## Scope
- See the next four weeks of shifts, mine first.
- Offer one of my future shifts, with an optional note of up to 200 characters; withdraw the offer
  until someone takes it.
- Take an open shift that does not overlap one of mine. If two people take it at once, the first one
  gets it and the second is told who did.
- The manager adds, changes and deletes shifts, and can undo a swap up to the start of the shift.
## Excluded
Pay and hours totals (the payroll tool has them; never). Push notifications (later). Chat (never:
the group chat stays).
## Content
The next four weeks of shifts, from the manager's spreadsheet (they will export it). Staff first
names only.
## Delivery target
A web app for a phone and the manager's laptop, exported to a new folder. Hosting is an open decision.
## Success measures
For the first month no shift runs short because of a swap; the manager keeps a tally. Leading: open
offers taken within 24 hours. Guardrail: no shift ever shows two people covering it.
## Open questions
- Hosting and sign-in: the owner, on the recommended set; J_API waits.
- May a trainee take any shift? The owner; blocks the rule for taking a shift.
## Carried over
None: first run.
```

## Example: a site

```markdown
# Product: Harbour Yoga
## User and journey
Someone new in town searches for a beginners' yoga class on their phone at lunchtime. They want to
know whether it suits a beginner, when the next class is, what it costs and where it is. They leave by
calling, or by opening directions.
## Scope
- One page in this order: what it is and for whom, this week's classes, prices, the teacher, where to
  find it, contact.
- The timetable reads well at 320 px wide and marks today, in the studio's time zone.
- Phone and directions links open the visitor's own apps.
- Works without JavaScript except for marking today.
## Excluded
Online booking and payment (later, once the class times settle). Analytics and cookies (never asked
for). A blog (never).
## Content
Class times and prices from the owner's printed timetable, typed in. Two photos the owner took. The
logo exists as a PNG only; the designer sets the name in type until the owner has a better file.
## Delivery target
A static site in a new folder, with the command to build it. Hosting is an open decision.
## Success measures
In the next month, new callers stop asking for the timetable; the owner notes each time one does.
## Open questions
- Who updates the timetable, and how often? The owner; decides whether it lives in one data file.
- Hosting: the owner, on the recommended set; no job waits.
## Carried over
None: first run.
```

## Before you hand it over

- Could the designer draw the first screen from it without asking you anything?
- Could QA write a failing check for each scope line? If not, see `acceptance-criteria.md`.
- Does any line name a technology? Move it to the recommended set, unless the owner required it.
- Would the owner recognise every sentence as what they said or agreed to?
