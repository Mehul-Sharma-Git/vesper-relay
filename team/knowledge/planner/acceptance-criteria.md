---
title: Acceptance criteria - from a need to a checkable claim
tags: [acceptance criteria, given when then, invest, story mapping, failure paths, edge cases, gate, requirements]
last_checked: 2026-12-22
sources: [https://martinfowler.com/bliki/GivenWhenThen.html, https://cucumber.io/docs/gherkin/reference/, https://xp123.com/articles/invest-in-good-stories-and-smart-tasks/, https://jpattonassociates.com/the-new-backlog/, https://jpattonassociates.com/story-mapping/, https://www.gov.uk/service-manual/agile-delivery/writing-user-stories, https://www.w3.org/WAI/standards-guidelines/wcag/new-in-22/]
licence: Our own words. The goal-first story and "done when" ideas are adapted from the GOV.UK Service Manual (Crown copyright, Open Government Licence v3.0); INVEST (Bill Wake), Given/When/Then and story mapping (Jeff Patton) are ideas, not text.
---
# Acceptance criteria

You write the acceptance criteria: what must be true. QA writes the checks that prove them. Acceptance
criteria are ready when someone who has never met the owner could tell, by looking, whether each holds.

## From a need to a checkable claim

Every criterion answers four questions:

| Part | Question | Example |
| --- | --- | --- |
| Precondition | What is already true? | Asha has a shift on Saturday; Ben does not |
| Action | What does someone do? | Ben takes Asha's offered shift |
| Observable result | What can be seen, by whom, and how soon? | Both see "Ben is covering" on the shift after a reload; the offer is gone from the open list |
| Who checks | A gate, a review or the owner? | Gate `G_SWAPS`; the wording by the designer's review |

Replace a word nobody can check with what the owner would see:

| Vague | Checkable |
| --- | --- |
| "Fast" | "On a mid-range phone on 4G the timetable is readable within 2.5 seconds" |
| "Easy" | "A first-time user offers a shift in three taps from the first screen" |
| "Handles errors" | "With the server stopped, Offer keeps the note and says the offer was not sent" |
| "Secure" | "Signed in as Ben, changing Asha's shift is refused and the shift is unchanged" |
| "Filters work" | "With active and archived records present, Archived shows only archived ones, and clearing it brings both back with the search text kept" |

Write one claim per clause. "Shows the list and saves the order" is two promises, and a gate that
checks one of them looks like it checks both. Do not promise what no check can assert: ask QA before
the plan promises it, or put it to the owner as a risk.

## Given, When, Then

Use the form when the order of events matters; a plain sentence is fine otherwise.

```text
Given Asha has offered Saturday 8:00-14:00
  And Ben and Chloe both have the open list on screen
When Ben takes it, and then Chloe taps Take without reloading
Then Chloe is told Ben has it, and the shift shows Ben
```

One `When` per scenario. Use real names and values: "a user with a shift" hides the overlap, the
midnight and the long name. Say what is seen, never how it is built: no table names or components.

## INVEST, for jobs

Check each job against INVEST before you agree the job list with the tech lead:

- **Independent:** it can be built and accepted without a later job.
- **Negotiable:** it says what and why; the engineer still chooses how, within the plan.
- **Valuable:** someone can see or use the result. A layer on its own ("the database") rarely
  passes; a shared foundation such as J_COMPONENTS is the exception, and says who waits for it.
- **Estimable:** the tech lead can size it. If not, it hides a question or needs a spike.
- **Small:** about 400 changed lines, so one reviewer can read it whole.
- **Testable:** its checks exist, and each can fail.

## Story mapping

Lay the journey out before listing jobs, so that a missing step shows as a hole:

1. **The backbone:** the big things the person does, left to right in the order you would tell the
   story: see my shifts, offer one, take one, see it is covered.
2. **Under each:** the steps and variants, the necessary ones at the top.
3. **The walking skeleton:** the top row, the thinnest version that goes all the way across. It is the
   first slice.
4. **Slices:** cut across the map, never down one column. Each slice leaves the whole journey working
   and a little better.

## The failure-path taxonomy

Walk each requirement through these rows. For each, write what the person sees, or say why it cannot
happen here.

| Path | Ask | Becomes a gate such as |
| --- | --- | --- |
| Empty | What does the first person see, before any data? | No shifts: a sentence and the next step, not a blank list |
| Loading | What shows while it waits, and after how long? | A delayed reply shows progress; nothing can be sent twice |
| Partial | What if some of it arrives or is saved? | One failed section says so; the rest still works |
| Error | What does it say, what is kept, what can they do next? | A refused save keeps the text and names the field |
| Retry | What if they try again, or the reply was lost? | The same request sent twice makes one swap |
| Offline | What works with no connection, and what is said? | With the network cut, the page says so and loses nothing |
| Permissions | Who may see it, and who may change it? | Another person's object ID is refused, and nothing changed |
| Limits | What is the longest, the most, the largest? | 200 characters are kept, 201 refused with a message |
| Two actors at once | Two people, two tabs, or a person and a job? | Both take one shift: one wins, the other is told |
| Time and time zones | Midnight, month end, clock change, another zone? | A fixed clock either side of midnight; a zone ahead and one behind |
| Long and hostile content | Long names, emoji, markup, pasted junk? | A 40-character name fits at 320 px; `<script>` shows as text |
| Accessibility | Keyboard only, a screen reader, zoom, reduced motion? | The journey by keyboard with visible focus; status changes announced |

## From a row to a gate

- Each row that applies becomes an entry in `failure_paths` in `plan/planning.json`, which QA owns:
  `items`, `scenario`, `assertion`, `catches` (the wrong build it catches) and `gates`.
- A row you decide not to cover is a proposed risk: `accept` with its reason, in plain words, for the
  owner. Leaving it out without saying so is hiding it.
- You bring the scenario and the result. QA brings the assertion and proves the gate can fail. If QA
  says no gate can observe it, change the promise with the owner's agreement or put the risk to the
  owner; never soften the gate.
- Go deepest where harm is largest (lost work, wrong person, money, a repeated action). Twelve rows on
  one critical action are worth more than one row on twelve trivial ones.
