---
name: product-brief
description: Use when writing or revising plan/product.md and plan/decisions.md from the interview, before the tech lead, the designer or QA start from them.
---

# Product brief

Turn the interview into two files that the tech lead, the designer and QA can work from without
asking you. Use the template and the filled examples in `product-brief.md`
(`/knowledge/planner/` in the sandbox), `metrics.md` for the success measure, and
`privacy-and-compliance.md` for data and content.

## `plan/product.md`: what and for whom

1. Write the journey first: one person, the trigger, each step, and how they know it worked.
2. List the scope, one behaviour a line with its limits. A line that serves no step of the journey
   goes to "Excluded" with "later" or "never" and the reason.
3. Name the real content, who supplies what is missing, and who holds the rights to it.
4. State the delivery target, the success measure the owner can observe, the open questions with
   the jobs that wait for each, and what is carried over from earlier runs.
5. Keep technology out, unless the owner required it: a technology choice is a line on the
   recommended set (the owner-decisions skill).

## `plan/decisions.md`: who decided what

| Part | What belongs there |
| --- | --- |
| Confirmed by the owner | Each answer in the owner's words, with its date and its decision record |
| Delegated defaults | Routine, reversible choices you or a specialist made. Never one that is the owner's |
| Assumptions | A pointer to the log in `plan/planning.json` (`risks-and-assumptions.md`) |
| Open | Each unanswered decision, who answers it, and which jobs wait |
| Escalate if | The events that bring the owner back: a new cost, new personal data, a wider scope |

A line here is a record, not a confirmation. The owner accepts a risk only by approving the plan
that shows it, or with `vesper decide` for a critique's blocker.

## Before you hand it over

- Label each statement: what the owner said, what you propose, what is open. Do not write a
  proposal as if the owner had asked for it.
- Read it as the designer: could you draw the first screen? As QA: could each scope line fail? As the
  owner: is every sentence something they said or agreed to?
- Check `anti-patterns.md` PP-01, PP-02 and PP-05.
- When the owner changes something later, change both files and say what else it moves.
