---
title: Anti-patterns - planning mistakes and how to spot them in a plan
tags: [anti-patterns, planning mistakes, review, critique, scope creep, silent default, gold-plating]
last_checked: 2026-12-22
sources: [https://www.gov.uk/service-manual/agile-delivery/how-the-discovery-phase-works, https://www.momtestbook.com/, https://basecamp.com/shapeup/1.4-chapter-05, https://basecamp.com/shapeup/3.5-chapter-14, https://jpattonassociates.com/the-new-backlog/, https://www.svpg.com/four-big-risks/]
licence: Our own words. The reframing idea is adapted from the GOV.UK Service Manual (Crown copyright, Open Government Licence v3.0); the other sources are read for ideas only.
---
# Anti-patterns: planning mistakes

Read your own plan against this list before you ask for the critique. Each entry says what the mistake
looks like on the page, because from the inside it feels like progress.

## PP-01 Solution first

The plan starts from a feature or a technology, and the problem was written afterwards to fit it.

Spot it in a plan: `problem.why` names the thing to be built ("there is no app for …"), the options
memo's approaches differ only in tools, or build, buy or don't build has no recorded answer.

Do instead: rewrite the problem without the solution (`problem-framing.md`) and check that the plan is
still the best answer to it.

## PP-02 A feature list with no journey

Scope is a list of nouns: login, search, settings, notifications. Nobody is trying to do anything.

Spot it in a plan: `plan/product.md` has no person, no trigger and no "how they know it worked", or a
scope line serves no step of the journey.

Do instead: write one person's journey first, then keep only the lines it needs
(`product-brief.md`).

## PP-03 Acceptance that cannot be checked

The words are agreeable and nobody could fail them: fast, easy, intuitive, robust, "handles errors".

Spot it in a plan: a requirement with an adjective where a result should be, two promises joined by
"and" with one check, or a gate that would still pass if the promise were broken.

Do instead: precondition, action, observable result and who checks, one claim per clause
(`acceptance-criteria.md`).

## PP-04 Asking routine questions

The owner is asked about file names, folder layout or button padding, and stops reading before the
question that matters.

Spot it in a plan: the decision log is full of entries the owner could not care about, or a round had
more than three questions, or either answer would have given the same plan.

Do instead: delegate what is routine and reversible to the specialist, and spend the owner's attention
on the decisions that are theirs (`question-design.md`).

## PP-05 A silent default

A decision that belongs to the owner was made for them and written down as if it were nothing.

Spot it in a plan: "delegated default" next to a stack, library, database, host, sign-in or scope
choice; "assumed unless you object"; a decision record accepted with no words from the owner; a choice
visible in the architecture that is missing from `decisions`.

Do instead: put it on the recommended set and leave it open until the owner answers. An open decision is
honest; a silent one is found after delivery.

## PP-06 A hidden risk

The plan knows about a danger and mentions it where the owner will not look.

Spot it in a plan: "out of scope for v1", "acceptable" or "known limitation" in the architecture, a
decision log or a test strategy with no matching `accept` item on the approval sheet; a failure path
missing without a reason.

Do instead: propose it as a risk in plain words: what could happen, to whom, and what avoiding it costs
(`risks-and-assumptions.md`).

## PP-07 Gold-plating

Work nobody asked for, added because it would be nice or because good projects have it.

Spot it in a plan: a scope line with no journey step and no owner answer behind it, a component marked
"now" with no trigger, settings for a single user, a metrics dashboard for a landing page.

Do instead: move it to "Excluded" with "later" and its trigger. If you believe in it, offer it to the
owner as a choice with its cost.

## PP-08 Scope that grew without a decision

Each addition was small and reasonable, and together they doubled the work.

Spot it in a plan: more requirements or jobs than when the owner last agreed the scope, with no decision
that explains the difference; a job far over 400 changed lines; an estimate that rose while the brief
stayed the same.

Do instead: compare the plan with the last scope the owner saw, list what was added, and put the additions
to them together: keep, cut or later (`scope-and-slicing.md`).

## PP-09 A plan the critique keeps patching without a decision from the owner

Every critique finds something new, every fix changes the plan, and nobody asks whether the gap matters.

Spot it in a plan: a third critique round on the same area, findings that get smaller each time, checks
edited by someone other than QA, or a blocker whose real answer is "the owner should choose".

Do instead: after two rounds of fixes, stop patching. Sort what remains into a defect (fix it, once), more
coverage (QA says whether it is worth it) and a choice (the owner fixes it or accepts the risk with
`vesper decide`). Give the owner your recommendation for each, not the decision.
