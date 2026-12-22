---
name: scope-and-slicing
description: Use when deciding what goes in and what stays out, cutting a plan to size, or agreeing phases and jobs with the tech lead.
---

# Scope and slicing

Deliver the smallest slice with a complete observable outcome, and make every cut the owner would
notice the owner's decision. Use `scope-and-slicing.md` (`/knowledge/planner/` in the sandbox) for
the methods and `acceptance-criteria.md` for story mapping and INVEST.

1. **Map the journey**: the backbone left to right, the steps and variants under it. The top row is the
   walking skeleton.
2. **Ask for the appetite**: how much this is worth to the owner. Shape the scope to fit it, and offer
   two smaller versions rather than a longer estimate alone.
3. **Cut** variants, settings, automation of rare steps, then reach. Never cut the failure paths of what
   stays, accessibility, protection of people's data, or a check. Write each cut under "Excluded".
4. **Find the rabbit holes** with the tech lead and close each: decide it, cut it, or ask the owner to
   confirm a spike.
5. **Agree the phases and the job list with the tech lead.** You bring the outcomes and their order; the
   tech lead brings the seams, the shared contracts and the sizes. Phase 1 is the walking skeleton.
   Each job is about 400 changed lines, has its own checks, and has writable paths apart from
   the others. In a build with frontend jobs J_COMPONENTS comes first, and every page depends on it.
6. **Estimate** with `vesper estimate`, and show the owner what the plan will use of their plan limits.
   If it is above the appetite, go back to step 3.

Use MoSCoW, RICE or Kano only when real candidates compete and the owner must choose: one method, a
recommendation with its reason, the owner's answer.

When the scope grows after the owner agreed it, list what was added and ask: keep, cut or later. When
the tech lead cannot size a job, it hides a question; find the question before you split the job.
