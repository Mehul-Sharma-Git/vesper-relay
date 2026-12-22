---
title: Risks and assumptions - the four big risks, the pre-mortem and the assumption log
tags: [risk, assumption, pre-mortem, value, usability, feasibility, viability, assumption mapping, accept]
last_checked: 2026-12-22
sources: [https://www.svpg.com/four-big-risks/, https://hbr.org/2007/09/performing-a-project-premortem, https://www.strategyzer.com/library/how-assumptions-mapping-can-focus-your-teams-on-running-experiments-that-matter, https://www.producttalk.org/assumption-testing/]
licence: Our own words; no third-party text quoted. The four big risks (SVPG), the pre-mortem (Gary Klein) and assumption mapping (David Bland) are ideas, not text.
---
# Risks and assumptions

A plan is a stack of beliefs. Write down the ones that would hurt if wrong, and give each a check, a
mitigation or the owner's acceptance.

## The four big risks

| Risk | Ask | Who leads | Cheap evidence before building |
| --- | --- | --- | --- |
| Value | Will anyone choose this over what they do now? | You | The last time it happened; someone already paying or making do |
| Usability | Can they work out how to use it? | The designer | A sketch, and one person asked to finish the task |
| Feasibility | Can it be built with this stack, time and skill? | The tech lead | A spike the owner confirms; a pack that already covers it |
| Viability | Does it work for the owner: cost, rules, time to look after it? | You | A free tier's terms, a licence, who updates it in six months |

Value is the one most often skipped, because everyone in the room likes the idea. For a personal
project the owner is the customer: ask about their last month, not their hopes.

## The pre-mortem

Do it once the plan has a shape and before the critique:

1. Say it has already failed: "It is three months later. Nobody uses it, or it was switched off. What
   happened?" Stating the failure as a fact makes the doubts easier to say.
2. Each role lists its own reasons first, separately; then join the lists. Ask the owner too.
3. Keep the ones that are both likely and harmful, usually three to seven.
4. Give each one a `check` (a gate ID) or a `mitigation` in `risks` in `plan/planning.json`.

Good ones are specific: "the manager stops exporting the spreadsheet in week three, so the shifts are
wrong". "Scope creep" and "bugs" are not risks, they are weather.

## The assumption log

`assumptions` in `plan/planning.json` holds one line for each belief the plan rests on:

| Field | What to write | Example |
| --- | --- | --- |
| `assumption` | One belief that could be false | Every member of staff has a phone with a current browser |
| `confirm` | How it is confirmed, by whom | The owner asks at Friday's meeting |
| `when` | By when: before which job or decision | Before J_PAGES starts |

- "Confirmed in testing" is not a way to confirm it: say what would be seen if it were false.
- A belief about what the owner wants is not an assumption. It is a question: ask it.
- When an assumption turns out false, bring the change and its consequence to the owner. Do not repair
  the plan around it on your own.

## Assumption mapping

When there are more than about eight, place each on two axes: how much depends on it, and how much
evidence there is.

| | Little evidence | Good evidence |
| --- | --- | --- |
| **Much depends on it** | Confirm before approval, or build it first | Note it and move on |
| **Little depends on it** | Leave it in the log | Drop it |

Only the top-left cell deserves the owner's time now.

## Risks the owner accepts

Some risks are cheaper to live with. Only the owner can accept one: by approving the plan with the
risk shown on the sheet, or, for a critique's blocker, with `vesper decide`. A line in `decisions.md` is not acceptance, and neither is silence.

Put each in plain words with three parts:

- **What could happen**, to whom: "Anyone on the café Wi-Fi could open the shift list."
- **How likely, and how bad**: "Unlikely; they would see first names and hours."
- **What avoiding it would cost**, and your recommendation: "A sign-in adds one job. I recommend
  adding it before this goes on the internet, and accepting the risk until then."

Usually the owner's to accept: anyone's personal data, money, being unavailable, a provider's limits,
losing data since the last backup, a failure path left out, a promise no gate can check. Never
fold one into a delegated default or bury it in another document; a risk the owner did not see was
not accepted.
