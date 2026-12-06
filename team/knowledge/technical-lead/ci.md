---
title: CI rule set (GitHub Actions)
tags: [ci, github actions, workflow, cache, buildx, shard, concurrency, permissions, pinned actions, path filters, required checks, timeouts]
last_checked: 2026-12-06
sources: [https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions, https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions, https://docs.github.com/en/actions/writing-workflows/choosing-what-your-workflow-does/control-the-concurrency-of-workflows-and-jobs, https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/troubleshooting-required-status-checks, https://docs.docker.com/build/cache/backends/gha/, https://github.com/actions/cache]
licence: Our own words
---
# CI rule set

One rule set for Vesper's own CI (`.github/workflows/checks.yml`, P4-T10) and the CI of every
project Vesper builds (the seeds' `ci.yml`, P4-T8 and P4-T11), owner, 4 Dec 2026. GitHub
Actions only for v1.0. The jobs run the project's command gates, word for word: CI is not a
second list of checks. In Git mode Vesper never edits a repository's existing CI unless the
task is about CI.

## The rules

1. **Fresh runners.** Every job starts from a clean GitHub-hosted runner; nothing depends on
   state from an earlier run except a cache that is safe to lose.
2. **Caches keyed on lockfiles.** Key each cache on the hash of what decides its contents:
   `hashFiles('pnpm-lock.yaml')`, `hashFiles('go.sum')`, the browser version for Playwright.
   Prefer the setup action's own cache (`cache: pnpm` in setup-node, `cache: true` in setup-go).
3. **Docker builds** use buildx with the Actions cache: `cache-from: type=gha` and
   `cache-to: type=gha,mode=max`, so every layer is reused.
4. **Parallel jobs.** Lint, test and scan are separate jobs that run at the same time; a job
   depends on another (`needs:`) only when it consumes its output.
5. **Shard slow tests** across a matrix (`shard: [0, 1, 2, 3]`) with `fail-fast: false`, so
   one failure does not hide the others. Vesper's unit tests run in four shards.
6. **Shallow checkout:** `actions/checkout` with its default depth 1 and
   `persist-credentials: false`; fetch more history only for a job that needs it.
7. **Narrow path filters, and the required-checks catch.** Skip a workflow only for paths
   nothing reads (`paths-ignore` for prose). A workflow filtered out by paths reports **no
   checks**, and a branch rule that requires those checks then waits forever: either keep
   required checks on workflows without path filters, or say in the PR that "no checks"
   counts as green (Vesper's README, "CI and macOS").
8. **Concurrency:** one group per workflow and pull request or ref, with
   `cancel-in-progress` on pull requests only, so a new push cancels the old run but a push
   to the main branch always finishes.
9. **One trigger per event:** `pull_request` for a PR's checks and `push` limited to the
   long-lived branches, never both for the same commit (that runs everything twice).
10. **Timeouts** on every job (`timeout-minutes`), sized to about twice its normal time.
11. **Least permissions:** `permissions: contents: read` at the top; a job that needs more
    (publishing a package, writing a PR comment) asks for it in its own `permissions:`.
12. **Actions pinned to commit SHAs** with the version in a comment
    (`uses: actions/checkout@<sha> # v6.1.0`); Dependabot proposes updates.
13. **Expensive platforms off pull requests** when a cheaper check covers them (Vesper runs
    macOS on pushes to `dev` and `main` only).
14. **Scans:** Trivy scans the lockfiles, and the image too when the project has a
    Dockerfile (owner, 4 Dec 2026).
15. **Lint the workflows:** `actionlint` passes on every workflow file. Vesper runs it as its own
    gate, `vesper.actionlint` (pinned in the sandbox image), on a build's candidate with a workflow
    file, and in Git mode only on a job that changes a workflow (P4-T11). With `--sandbox none` the
    gates run on the host, which then needs `actionlint` on PATH.

## Shape for a built project

```yaml
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
concurrency:
  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
jobs:
  lint:   # the project's lint gates
  test:   # the project's test gates, sharded when slow
  scan:   # Trivy on the lockfiles (and the image)
```

Each job sets `runs-on`, `timeout-minutes`, a pinned checkout with
`persist-credentials: false`, the toolchain's setup action with its cache, then the gate
commands exactly as QA's command gates name them.

## How Vesper checks it (P4-T11)

- **One step per gate, named by its ID.** `ci.yml` runs each of the contract's command gates in
  a step whose `name:` is the gate's ID and whose `run:` is its command word for word, as the
  shell would quote it (`go vet ./...`; `sh -c '...'` for a gate that is a shell script). A
  gate step has no `if:` (on the step or its job) and no `continue-on-error`, except a gate that
  only records (`blocking: false`), whose step needs `continue-on-error: true`. Its job needs no
  job with an `if:` and runs on Linux (`ubuntu-latest`, like the sandbox; Windows' shell is
  pwsh). It runs with the default shell (`bash` or `sh`) from the project's root (no
  `working-directory`), and the workflow runs on `pull_request` (every type, or at least
  `opened` and `synchronize`) and on `push`. Every other step only sets up (installs a tool,
  downloads dependencies, fetches data) and is named in words, never with a gate-style ID in
  capitals such as `LINT` or `EXTRA_TESTS`. Vesper matches steps by name, so it cannot tell that
  a step named in words runs tests, nor what an `env:` or a path filter (rule 7) changes: the
  reviewer's security lens reads workflow edits.
- **Gates on Vesper's own files stay in Vesper.** A script gate in `checks/` and an overlay gate
  (the design gates) run on files the project does not ship, so they stay out of CI.
- **The runner's `vesper.ci` gate** reads `.github/workflows/ci.yml` in a build run's candidate,
  on the final job and on any job that changes it, and fails when a gate is missing, added,
  changed or skippable. The plan sheet warns when the seed's `ci.yml` does not match yet, and
  names the jobs that may change it: when QA's gates go beyond the seed's, plan a job with
  `.github/workflows/ci.yml` in its paths, or the final job cannot pass. A gate added after
  approval (`add-check`) may appear in CI but need not, since the job that owns `ci.yml` may be
  done.
- **Git mode:** the repository's CI is the user's. Vesper reads each workflow against these rules
  and lists every gap as an advisory in the backlog (`status`), and never edits it unless the task
  is about CI (a job with the workflow in its paths). Only then does `vesper.actionlint` run.
  It checks rules 9, 10, 11 and 12; rule 6's `persist-credentials` half (not the checkout depth);
  rule 8 for a workflow with no `concurrency:` or one that cancels on every event (not the group's
  shape or a job's own `concurrency:`); and rule 14's lockfile half (any Trivy step counts, the
  image half is not checked). It lists a workflow it cannot read. It does not check rules 1 to 5,
  7 and 13, which are judgements, or run actionlint on the existing workflows (rule 15, which needs
  the sandbox).
