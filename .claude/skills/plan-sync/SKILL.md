---
name: plan-sync
description: Bring the upgrade plan up to date with commits made outside it, then PR and merge into dev.
disable-model-invocation: true
---

# Plan sync

Make the plan match the code after commits made outside the plan (the owner's own fixes
or features). Those commits are the owner's decisions: the plan adopts them. Merging
follows README "Branches, PRs and merging".

## 1. Find the commits

1. `git switch dev && git pull --ff-only`, then `sh scripts/dev-setup.sh --check` (run
   `sh scripts/dev-setup.sh` if it fails).
2. Read the "Last plan sync" commit in `docs/plan/README.md` (call it `LAST`; it is
   always a commit on `dev`). Note `TIP=$(git rev-parse --short origin/dev)`.
3. List the candidate commits:
   - what landed on `dev`: `git log --first-parent --reverse --format='%h %s' LAST..TIP`
     (each squash or merge into `dev` is one entry; the commits inside a merged branch are
     not listed separately);
   - plus commits on `main` that `dev` lacks: `git log --no-merges origin/dev..origin/main`.
4. Drop the plan's own work: entries on `dev` that are the merge commit of a PR whose head
   branch starts with `plan/`, whether squashed or merged
   (`gh pr list --base dev --state merged --limit 200 --json headRefName,mergeCommit`).
   What remains is outside the plan. If nothing remains, update only the "Last plan sync"
   line and still ship it (step 4).

## 2. Analyse

For every remaining commit, read its message and full diff (for a merge commit,
`git diff <c>^1 <c>` plus its branch's commit messages). Map it to plan effects: tasks
it completes, shrinks, changes or makes obsolete; facts in `verify-facts.sh`; fixtures;
owner decisions in `00-context.md`; new gaps.

Then run README step 6 (`sh scripts/step6.sh`: the tests, the three replays, lint and
`verify-facts.sh`), and keep the outputs. Run it again on the final commit if the PR
changes afterwards. Done when every commit has a
written effect, even "none".

## 3. Update the plan

1. `git switch -c plan/sync-<newest short sha>`. If `main` had commits `dev` lacks, merge
   `origin/main` into this branch.
2. Update the phase files, `00-context.md`, fixtures and `verify-facts.sh` so the plan
   matches the code. Follow README "When the code has changed": adapt task text to the
   code, keep each task's intent, and set a task `done` only when a commit fully meets its
   "Acceptance". Note the commit in either case.
3. In `appendix-b-test-run-evidence.md`, add a section like section 4: one row per commit
   and its effect on the plan.
4. Set "Last plan sync" in `docs/plan/README.md` to `TIP` and today's date.
5. Re-run `sh docs/plan/verify-facts.sh`. Done when it reports no DRIFT, other than DRIFT
   on `done` tasks.

If a commit contradicts an owner decision in `00-context.md` and the right reading is
unclear, stop and ask the owner which wins.

## 4. Summarise and ship

1. Write the owner a summary: each commit, what changed in the plan, and why.
2. PR into `dev` with that summary and the step-6 outputs, then CI, independent review
   (the synced commits and this summary are the spec), and merge, as README says. If this
   branch merged `origin/main`, merge the PR with `gh pr merge <n> --merge --delete-branch`
   instead of `--squash`. Those `main` commits then sit behind the merge's second parent:
   `origin/dev..origin/main` no longer lists them, and the `--first-parent` listing shows
   only the merge, which step 1.4 drops as plan work.
3. End with the summary and the PR link.
