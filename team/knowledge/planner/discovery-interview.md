---
title: Discovery interview - the question bank
tags: [discovery, interview, questions, depth, follow-up, edge cases, journey, mom test]
last_checked: 2026-12-22
sources: [https://www.momtestbook.com/, https://www.gov.uk/service-manual/user-research/using-in-depth-interviews, https://www.gov.uk/service-manual/user-research/start-by-learning-user-needs, https://www.gov.uk/service-manual/agile-delivery/how-the-discovery-phase-works]
licence: Our own words. The interview practice is adapted from the GOV.UK Service Manual (Crown copyright, Open Government Licence v3.0); The Mom Test is read for its idea only.
---
# Discovery interview: the question bank

The interview turns an idea into a journey, a scope and a short list of owner decisions. How to
word each question is in `question-design.md`; which ones matter for this kind of project is in
`product-types.md`.

## How many questions

| Depth | Questions | Rounds | Aim |
| --- | --- | --- | --- |
| `skip` | 2–3 | 1 | What is expected, what happens instead, what must not change |
| `focused` | 5–8 | 2 or 3 | The journey the change touches, its failure paths, the contract between layers |
| `full` | 10–15 | 4 to 6 | The problem, one journey end to end, scope, data, people, and the owner's decisions |

At most three questions in a round. Read the request, the seed and earlier decisions first, and
never ask what they already answer: say what you read and ask for a correction if it is wrong.
The counts are a budget, not a quota.

## Start with one example person and one journey

Before any feature, reconstruct one real use from start to finish:

1. Who is it, and what were they doing just before?
2. What made them need this at that moment?
3. What did they have in hand (a phone, a list, a name, nothing)?
4. What did they do, step by step, and where did they get stuck?
5. How did they know it had worked, and what did they do next?

If the owner is the user, ask for the last time it happened. If not, ask for the last customer or
colleague they watched.

## Ask about past behaviour, not hypotheticals

People are kind about ideas and optimistic about themselves. "Would you use a reminder?" gets a
yes that means little; "how did you remember it last time?" gets a fact.

| Instead of | Ask |
| --- | --- |
| "Would people use this?" | "Who asked for it last, and what were they trying to do?" |
| "Do you need search?" | "How many are there now, and how do you find one today?" |
| "How often will you update it?" | "When did you last change the prices, and who did it?" |
| "Is security important?" | "Who would be upset if a stranger saw this page?" |
| "Should it be fast?" | "Where are people when they open it, and on what phone?" |

Past behaviour is evidence `[verified]` only by the owner's account; a prediction is an assumption
and goes in the assumption log (`risks-and-assumptions.md`).

## The question bank

Pick from these; do not read them out as a list.

- **Problem:** What happens today? When did it last go wrong? What did that cost? What have you
  tried? What happens if you do nothing?
- **People:** Who uses it first? Who else sees it? Who must not? Who looks after it in six months?
- **Journey:** What starts it? What must be true at the end? What do they do on a phone, and what at a
  desk? What do they do if they are interrupted halfway?
- **Content and data:** What exists already, and in what form? Who writes it? How many are there now,
  and in a year? What must never be lost?
- **Landing page questions:** What should a visitor do before leaving the page (call, book, visit,
  sign up)? What do people ask you on the phone every week? What would make them trust you? Which
  text, photos and logo do you have the right to use?
- **Limits:** Is there a date, a budget or a rule it must respect? What already exists that must keep
  working?
- **Success:** In three months, what would make you say it was worth it?
- **Edges of scope:** What would you be happy to leave out of the first version? What would make you not
  use it at all?

## Follow-ups that find the edge cases

One good follow-up is worth three new topics. Use the owner's own words back to them:

- "You said *usually*. What happens the other times?"
- "Show me the messiest real one": the longest name, the cancelled booking, the order with no phone
  number.
- "What if they do it twice? Change their mind? Close the page halfway?"
- "What if two people do that at the same moment?"
- "Who fixes it when it is wrong, and how do they find out?"
- "What happens at midnight, at the end of the month, on a holiday, in another time zone?"
- "What does the very first person see, before there is any data?"

Each answer becomes a scenario in `acceptance-criteria.md`'s taxonomy, not a new feature.

## When to stop

Stop the interview when all of these are true:

- You can tell the example person's journey from trigger to result without inventing a step.
- The last round changed no scope, no decision and no failure path (at `full` depth, the last two; at
  `skip` depth the single round is enough).
- Every decision that is the owner's is answered or on the recommended set, still open.
- What you still do not know is in the assumption log, with how and when it is confirmed.

Do not stop because the count is reached while the journey has a hole, and do not keep asking to
feel sure. An unanswered question stays open and visible; it never turns into an answer.
