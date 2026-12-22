---
title: Scope and slicing - the smallest thing that delivers
tags: [scope, slice, appetite, rabbit holes, no-gos, prioritisation, moscow, rice, kano, phases, jobs]
last_checked: 2026-12-22
sources: [https://basecamp.com/shapeup/1.2-chapter-03, https://basecamp.com/shapeup/1.4-chapter-05, https://basecamp.com/shapeup/1.5-chapter-06, https://basecamp.com/shapeup/3.5-chapter-14, https://www.agilebusiness.org/dsdm-project-framework/moscow-prioritisation.html, https://www.intercom.com/blog/rice-simple-prioritization-for-product-managers/, https://www.productplan.com/glossary/kano-model/, https://jpattonassociates.com/the-new-backlog/]
licence: Our own words; no third-party text quoted. Shape Up (Basecamp), MoSCoW (DSDM), RICE (Intercom), Kano and story mapping are ideas, not text.
---
# Scope and slicing

You propose the scope and what is left out; the owner decides it. The aim is the smallest slice that
delivers a complete observable outcome: one person finishes one journey and can tell it worked.

## The smallest slice

- Start from the walking skeleton (`acceptance-criteria.md`, "Story mapping"): every step of the main
  journey in its thinnest form, with its failure paths.
- A slice goes through every layer it needs. "The API first, the screens later" delivers nothing the
  owner can look at.
- Test it with one sentence: "After this, Asha can …, and she knows because …". If you cannot finish
  the sentence, it is a layer or a task, not a slice.
- Put the riskiest unknown in the first slice, not the last.

## Appetite before estimate

An estimate asks how long this idea takes. An appetite asks how much it is worth to the owner, and
then shapes the idea to fit: fixed time, variable scope.

- Ask for the appetite early: "Is this worth an evening, a week or a month to you?" For a run in
  Vesper, also show the plan-limit estimate (`vesper estimate`), because that is what it will use.
- If the idea does not fit, bring two smaller versions that do, and say what each leaves out. Do not
  bring a longer estimate alone.
- Quality is not the thing that varies: gates, accessibility, security and the failure paths of what is
  in scope stay.

## Rabbit holes and no-gos

- **Rabbit hole:** a part that could take many times longer than it looks: something nobody here has
  done, a design nobody has drawn, two systems that must agree, "just import the old data". Walk
  the journey in slow motion to find them. Then close each one: decide it now, cut it, or ask for a
  spike the owner confirms.
- **No-go:** something deliberately left out so that the rest fits. Write it under "Excluded" in
  `plan/product.md` so that nobody adds it back out of kindness.

## When the owner must choose

Most scope settles by asking what the journey needs. Use a method only when real candidates compete,
and show the owner the result, not the arithmetic.

| Method | Use it when | How | Watch out for |
| --- | --- | --- | --- |
| MoSCoW | Fixing the scope of one delivery | Must (without it, do not deliver), Should, Could, Won't this time | Everything becomes a Must. Test each with "would you cancel without it?" and keep Musts to about 60% of the effort |
| RICE | Ranking many ideas for a product with users | Reach × impact × confidence ÷ effort | Invented numbers. With no users yet, reach is a guess: say so, or do not use it |
| Kano | Deciding what kind of value a feature adds | Basic (missed when absent), performance (more is better), delighter (a surprise) | Skipping basics to build delighters; delighters turn into basics with time |

One of them is enough. The output is a recommendation with its reason, and the owner's answer.

## Cutting scope without cutting quality

Compare with what people do today, not with the ideal. In this order, cut:

1. whole variants (one kind of shift, one language, one list order);
2. settings (pick one behaviour and state it as a decision);
3. automation of a rare step (the manager edits a file once a month);
4. reach (fewer devices or roles, if the owner agrees that those people wait).

Never cut: the failure paths of what stays, accessibility, protection of people's data, or the check
that proves a promise. A smaller thing that works is a delivery; a larger thing that half works is not.

Each cut the owner would notice is their decision. Put the cuts to them together, with what each saves.

## Phases and jobs

- **Phases** (`phases` in `plan/planning.json`): each ends with something the owner can use or judge.
  Phase 1 is the walking skeleton. Later phases stay short; they will change.
- **Jobs:** agree the list with the tech lead, who owns the seams between them. Each job is about 400
  changed lines, has its own checks, and passes INVEST (`acceptance-criteria.md`). Generated files and
  lockfiles do not count toward the size.
- **Split a large job** by step of the journey, by variant or by role, or into "works" then "handles
  failure" when both land before delivery. Do not split by layer unless a contract is agreed first.
- **Dependencies:** declare them where two jobs share a contract, and keep their writable paths apart. In
  a build with frontend jobs, J_COMPONENTS comes first.
- A job with an "and" in its goal is usually two.
