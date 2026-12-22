---
title: Problem framing - why before what
tags: [problem, why, success measure, non-goals, build or buy, press release, faq, jobs to be done, framing]
last_checked: 2026-12-22
sources: [https://www.gov.uk/service-manual/agile-delivery/how-the-discovery-phase-works, https://www.gov.uk/service-manual/user-research/start-by-learning-user-needs, https://www.allthingsdistributed.com/2006/11/working_backwards.html, https://www.productplan.com/glossary/working-backward-amazon-method/, https://www.christenseninstitute.org/theory/jobs-to-be-done/, https://hbr.org/2016/09/know-your-customers-jobs-to-be-done]
licence: Our own words. The reframing and user-need ideas are adapted from the GOV.UK Service Manual (Crown copyright, Open Government Licence v3.0); the other sources are read for ideas only.
---
# Problem framing: why before what

An owner usually arrives with a solution ("I need an app with a calendar"). Write down the
problem behind it before you discuss any screen. The result is short: it fills `problem` in
`plan/planning.json` (`why`, `success`, `non_goals`) and opens `plan/product.md`.

## The problem statement

One or two sentences with four parts:

- **Who** has the problem: a person you could picture, not "users".
- **When** it happens: the moment and the place that set it off.
- **What goes wrong** today, and what they do instead (paper, a group chat, nothing).
- **What it costs** them: time, money, mistakes, embarrassment. A rough number beats none.

Weak: "The café needs a shift-swap app." Better: "When someone at the café cannot make a
shift, they ask in a group chat of 14 people; twice a month nobody notices who said yes and a
shift runs one short."

Test the statement by hiding the solution. If it only makes sense once you mention the app, it
is still a solution. Turn "we need a map of our branches" into "people who need a branch cannot
tell which one is nearest and open", then ask whether a map is the best answer to that.

## Success measure and non-goals

- **Success measure:** how the owner will know it worked, as something they can observe after
  delivery ("for a month, no shift runs short because of a swap"). `metrics.md` helps choose it.
- **Non-goals:** what this project will not try to fix, at least one. Choose tempting ones: the
  things a reasonable person would expect to be included. A non-goal nobody would have asked for
  protects nothing.

## Build, buy or don't build

Challenge the request once, with a reason, then respect the owner's answer:

| Option | It fits when | Say what it costs |
| --- | --- | --- |
| Don't build | A change of habit, a shared sheet or doing nothing solves most of it | What stays annoying |
| Buy or reuse | A product or a piece the owner already has does the core job | Price, lock-in, what it will not do |
| Build | The need is specific to them, or making it is itself the goal | Their time to look after it, and hosting |

Learning, fun and owning the result are honest reasons to build. Record the owner's answer in
their own words. Do not raise the challenge again once it is answered.

## Exercise: the press release and FAQ

Useful for a new product at `full` depth when the idea is still vague. It takes minutes and is a
working note, not a deliverable. The idea is Amazon's: write the launch documents first and work
back to the plan.

1. **Press release**, under 150 words: the customer and their problem, what they can do now, why it
   is better than what they did before, and how to start. No technology.
2. **Customer FAQ**: three to five questions a sceptical customer would ask ("what happens to my
   data if I stop?").
3. **Internal FAQ**: three to five questions the builder would ask ("what if two people accept the
   same swap?").

Read the release back to the owner. If it does not sound worth launching to them, the scope or the
problem is wrong. Each FAQ answer you had to invent is an assumption or a question for the owner.

## Jobs to be done

People take on a product to make progress in a situation; the product is "hired" for a job. Three
notes are enough:

- **The job:** the progress they want, with no product named: "be sure Saturday is covered".
- **The trigger:** what makes them look for help today: a message at 7 pm saying "I'm ill".
- **The hiring criteria:** what would make them choose this over what they do now, and what would
  make them drop it. Include feelings and what others will think: "I don't look like the one
  who always asks".

The strongest competitor is usually today's habit, not another product. If the plan does not beat
the group chat on the hiring criteria, more features will not help.
