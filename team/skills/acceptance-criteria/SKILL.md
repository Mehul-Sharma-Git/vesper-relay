---
name: acceptance-criteria
description: Use when turning the product brief into requirements with checkable results and failure paths, and handing them to QA.
---

# Acceptance criteria

Write what must be true so that QA can prove it. Use `acceptance-criteria.md`
(`/knowledge/planner/` in the sandbox) for the forms, INVEST and the failure-path taxonomy.

1. **Requirements.** Turn each scope line of `plan/product.md` into a requirement in
   `plan/contract.json`: a stable id and a description made of clauses, each with a precondition, an
   action and an observable result. One promise per clause. Replace "fast", "easy" and "handles errors"
   with what someone would see.
2. **Failure paths.** Walk each requirement through the taxonomy: empty, loading, partial, error, retry,
   offline, permissions, limits, two actors at once, time and time zones, long and hostile content,
   accessibility. For each that applies, write the scenario and what the person sees. Say why a row
   does not apply when a reader might wonder.
3. **Hand-off to QA.** Give QA the requirements, the scenarios with real example values, and which
   failures would hurt most. QA owns `failure_paths` in `plan/planning.json`, the checks and the proof
   that each can fail. You do not write a check, edit one or choose its assertion.
4. **What comes back.** When QA says that no gate can observe a promise, reword the promise with the
   owner's agreement, or propose the gap as a risk in plain words. When QA finds an ambiguity, answer
   it if the owner already did; otherwise ask the owner.
5. **Trace.** Every clause ends in a gate, a named review or a risk the owner is asked to accept.
   Every item on the tech lead's reachability and concurrent-change lists does too. Anything left
   over is a hole in the plan.

| Before | After |
| --- | --- |
| "Users can take shifts safely" | "Given two people viewing the same open shift, when both take it, the first gets it and the second is told who did; the shift never shows two people" |
| "The timetable is mobile friendly" | "At 320 px wide the week's classes read without sideways scrolling, and today is marked in the studio's time zone" |

Do not promise more than the owner asked for in order to look thorough. A clause nobody needs costs a
gate, a proof and a review.
