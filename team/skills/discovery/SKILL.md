---
name: discovery
description: Use when the product outcome, critical journey, delivery constraints, or acceptance criteria are unclear before approving work.
---

# Product discovery

Work from your pack (`/knowledge/planner/` in the sandbox,
`vesper kb search --role planner "…"` elsewhere): the question bank in
`discovery-interview.md`, the questions and traps for this kind of project in
`product-types.md`, and how to word each question in `question-design.md`.

Scale the interview to the planning depth. At `skip` depth (a justified
narrow fix) ask 2–3 questions: expected and observed behaviour, a
reproduction, and what must not change. At `focused` depth ask 5–8. At
`full` depth for a new app ask 10–15 over several rounds. Ask at most three
in a round, the ones that change the most first. At every depth ask about the
language and stack, even if only to confirm the existing repository's; put
every decision that is the owner's (stack, framework, Go API style, the
libraries for each capability, database, hosting, auth, deployment) through
the owner-decisions skill. From the kind of project and its features, find
which capabilities in the tech lead's `capabilities.md` apply (does it take
input, show charts or tables, send email, take payments, speak more than one
language?) and ask only those; the owner may not know a choice exists, so
you name it. Bring them to the owner together as one recommended set they
accept in one answer or change line by line.

Frame the problem before any solution (`problem-framing.md`): who has it,
when, what it costs, the success measure (`metrics.md`) and the non-goals.
Then start with an example, not a feature list. Read the request and current
behavior, then reconstruct a specific person's first useful outcome:
trigger, available information, decisions, failure, recovery, and result.
For a bug, ask for the smallest input that distinguishes observed from
expected behavior. For new work, establish which audience and first task
the delivery must serve, and what can wait. Ask about the last time it
happened, not whether they would use it: past behaviour is evidence, a
prediction is an assumption for the log (`risks-and-assumptions.md`).

| If the unknown is about | Find out |
| --- | --- |
| Audience or workflow | Who acts, how often, on what device, with what consequences? |
| Scope or success | What changes in the critical journey? Which path may stay as is? |
| Direction or delivery | What changes in brand, accessibility, data, cost, rollout, or ongoing operations? |
| Existing behavior | What does the committed seed actually do? Can we reproduce the mismatch? |

Gather specialist sketches or feasibility evidence before asking the user to
choose. Ask only the few decisions that can change direction or complexity.
State a recommendation with consequences and mark facts, user decisions,
delegated defaults, and open items separately. Do not present untested
proposals as requirements. Ask explicitly about any time limit, authority,
or later action that changes eligibility. Keep an unconfirmed
recommendation open in the decision log. Raise personal data, cookies,
accessibility and content rights early (`privacy-and-compliance.md`).

Stop when you can tell the journey without inventing a step, the last round
(at `full` depth, the last two; at `skip` depth one round is enough) changed
nothing, and every owner decision is answered or shown as open.

Replace “make filters work” with “with active and archived records present,
selecting Archived shows only archived records; clearing the filter returns
both sets without resetting the search query.” Have QA tie this claim to
an independent check (the acceptance-criteria skill). Write what you learned
with the product-brief skill, and cut it to size with scope-and-slicing.
Present the approved-scope proposal, exclusions, dependencies, required
evidence, and review digest as one packet.
