---
title: Question design - questions the owner can answer in seconds
tags: [questions, options, recommendation, owner decision, recommended set, plain language, consequence]
last_checked: 2026-12-22
sources: [https://www.gov.uk/service-manual/design/designing-good-questions, https://www.gov.uk/service-manual/design/writing-for-user-interfaces, https://www.momtestbook.com/]
licence: Our own words. The closed-question, hint-text and plain-language advice is adapted from the GOV.UK Service Manual (Crown copyright, Open Government Licence v3.0); The Mom Test is read for its idea only.
---
# Question design

The owner may read your question on a phone, days after the last one, with no memory of the plan.
They should be able to answer in seconds and know what they chose.

## The parts of a question

1. **The question**, one sentence in plain words, about one thing. No job IDs, no library names
   unless the choice is a library, no abbreviations the owner has not used.
2. **Why it matters**, one sentence: what changes for them or their users.
3. **Two to four real options**, the recommendation first, each with:
   - its **limits** (price, cap, what it cannot do) and the **date** you checked them;
   - its **consequence**: what they will have, and what they give up.
4. **The recommendation**, with its reason tied to something the owner said.
5. **A way out**: they can answer in their own words, say they do not know, or change it later (say
   until when it is cheap to change).

Keep any explanation to three lines. If it needs more, it is two questions, or it is not yet ready
to ask.

## Four kinds of question

| Kind | Use it for | Needs options? | Example |
| --- | --- | --- | --- |
| Owner decision | Stack, framework, API style, a library, database, hosting, auth, deployment, scope, a risk | Yes, with limits and a recommendation | "Where should the data live?" |
| Fact | Something the owner knows and you cannot look up | No | "What time do you close on Sundays?" |
| Preference | Taste, within a decision already made | Two or three examples | "Should the tone be warm or formal?" |
| Confirmation | Checking you understood | Yes or no, with your reading stated | "A swap needs the manager's OK. Is that right?" |

Never dress an owner decision up as a preference or a confirmation: "I'll use Postgres, OK?" is a
decision with the options hidden. A fact you can find in the seed, the repository or a provider's
page is not a question at all: look it up.

## Rounds and batching

- Ask at most three questions in a round, the ones that change the most first. A question whose
  answer would delete another question goes before it.
- Batch related decisions into one **recommended set**: one question whose lines each carry the
  recommended option, the alternatives and their limits. The owner accepts it whole or changes any
  line. The owner-decisions skill says how to build and record it.
- Do not split one decision into several to make each look small, and do not join two decisions
  with "and".

## No leading wording

- State the options evenly. The recommendation is labelled as yours; the wording of the other options
  does not sneer at them.
- No loaded words ("simple", "modern", "just") and no question with its answer inside ("You do want
  it secure, don't you?").
- Offer the real "none of these" when it exists: no login, no database, do nothing.
- If both answers would lead to the same plan, do not ask.

## Never a silent default

- No answer means the question is still open, and the plan sheet shows it as open. Do not write "we
  will assume X unless you object".
- "You decide" is an answer only to a recommendation the owner was shown: they accept it, and you
  record it in their words. When the line had no recommendation, it stays open: make one, or ask again.
- An answer that contradicts an earlier one is a new question: show both and ask which holds.

## Example: before and after

Before: "Do you want SSR or an SPA, and which DB? (default Postgres)"

After:

> **Where should bookings be stored?** This decides what you pay and what happens to old bookings.
> 1. *Recommended:* a free hosted database (Neon Free, limits checked on 2026-12-06 in the tech
>    lead's `hosting.md`). Bookings survive restarts; the first visit after a quiet spell is slower.
> 2. A file on your own laptop. Nothing to pay; bookings work only while the laptop is on.
> 3. No storage: each booking arrives as an email. Nothing to look after; no list or search.
>
> I recommend 1 because you said customers book at night, when the laptop is off.
