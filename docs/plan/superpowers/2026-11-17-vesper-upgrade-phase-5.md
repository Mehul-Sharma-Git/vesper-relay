# Vesper upgrade — Phase 5 Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement task-by-task.

**Goal:** Connector and packaging, automatic repair up to a pull request, the evaluation bench, and the v1.0 release.
**Architecture:** Vesper's standard-library Python runner; changes follow `docs/plan/00-context.md`.
**Tech Stack:** Python 3.11+ standard library for the runner; projects Vesper builds use Go and React.
**Spec:** `docs/plan/phase-5-doors-repair-release.md` (each task below names its section). The status board in `docs/plan/README.md` is the task-level source of truth; tick the steps here as you go and set the board status in the same PR.

## Global constraints
No third-party imports in the runner; never weaken plan digests, scope checks, read-only review copies, independent review, human-only approvals or the Git bridge; one task per session on its own branch; stop and ask on any conflict with `docs/plan/00-context.md`.

## Task P5-T22a: Stage smokes, part 1 (`vesper smoke`; design-round, qa-draft, critique)
Depends on: P4-G · Size: L · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T22 ("Split and inputs")

- [x] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [x] Read `docs/plan/00-context.md`, then task P5-T22 and every file under its "Read first"
- [x] Create branch `plan/p5-t22a`
- [x] Write the failing tests listed under "Acceptance" and watch them fail
- [x] Implement "Change"; respect "Do not"
- [x] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [x] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T24: The regression gate in shards
Depends on: P5-T22a · Size: M · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T24

- [x] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [x] Read `docs/plan/00-context.md`, then task P5-T24 and every file under its "Read first"
- [x] Create branch `plan/p5-t24`
- [x] Write the failing tests listed under "Acceptance" and watch them fail
- [x] Implement "Change"; respect "Do not"
- [x] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [x] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T22b: Stage smokes, part 2 (worker stages, review, explore, export-ci)
Depends on: P5-T22a, P5-T24 · Size: L · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T22 ("Split and inputs")

- [x] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [x] Read `docs/plan/00-context.md`, then task P5-T22 and every file under its "Read first"
- [x] Create branch `plan/p5-t22b`
- [x] Write the failing tests listed under "Acceptance" and watch them fail
- [x] Implement "Change"; respect "Do not"
- [x] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [x] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T23: Lighter gates and each task's own smoke
Depends on: P5-T22b · Size: M · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T23

- [x] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [x] Read `docs/plan/00-context.md`, then task P5-T23 and every file under its "Read first"
- [x] Create branch `plan/p5-t23`
- [x] Write the failing tests listed under "Acceptance" and watch them fail
- [x] Implement "Change"; respect "Do not"
- [x] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [x] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T9: A limit is a pause: keep the work, resume, wait
Depends on: P4-G, P5-T23 · Size: L · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T9

- [x] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [x] Read `docs/plan/00-context.md`, then task P5-T9 and every file under its "Read first"
- [x] Create branch `plan/p5-t9`
- [x] Write the failing tests listed under "Acceptance" and watch them fail
- [x] Implement "Change"; respect "Do not"
- [x] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [x] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T10: Planning-stage writers: guarded, told their shapes, scoped safely
Depends on: P5-T9 · Size: M · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T10

- [x] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [x] Read `docs/plan/00-context.md`, then task P5-T10 and every file under its "Read first"
- [x] Create branch `plan/p5-t10`
- [x] Write the failing tests listed under "Acceptance" and watch them fail
- [x] Implement "Change"; respect "Do not"
- [x] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [x] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T12: Product manager: role, knowledge pack and skills
Depends on: P4-G · Size: L · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T12

- [x] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [x] Read `docs/plan/00-context.md`, then task P5-T12 and every file under its "Read first"
- [x] Create branch `plan/p5-t12`
- [x] Write the failing tests listed under "Acceptance" and watch them fail
- [x] Implement "Change"; respect "Do not"
- [x] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [x] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T11: `vesper continue` and automatic usage readings
Depends on: P5-T9 · Size: M · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T11

- [x] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [x] Read `docs/plan/00-context.md`, then task P5-T11 and every file under its "Read first"
- [x] Create branch `plan/p5-t11`
- [x] Write the failing tests listed under "Acceptance" and watch them fail
- [x] Implement "Change"; respect "Do not"
- [x] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [x] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T27: QA can build and open the page in an exploratory session
Depends on: P5-T22b · Size: S · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T27

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T27 and every file under its "Read first"
- [ ] Create branch `plan/p5-t27`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands, the explore smoke and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T28: The code review accounts for every changed source file
Depends on: P5-T22b · Size: S · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T28

- [x] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [x] Read `docs/plan/00-context.md`, then task P5-T28 and every file under its "Read first"
- [x] Create branch `plan/p5-t28`
- [x] Write the failing tests listed under "Acceptance" and watch them fail
- [x] Implement "Change"; respect "Do not"
- [x] Run the README step-6 commands, the review smoke three times and the task's own acceptance commands; paste results in the PR
- [x] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T25: The critique traces each promise to the gate that checks it
Depends on: P5-T22a · Size: M · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T25

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T25 and every file under its "Read first"
- [ ] Create branch `plan/p5-t25`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands, the critique smoke on the top model and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T26: A review that returns no usable report is launched once more
Depends on: P5-T9 · Size: S · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T26

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T26 and every file under its "Read first"
- [ ] Create branch `plan/p5-t26`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands, the review and worker-frontend smokes and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T13: The planning loop: Vesper plans, asks and stops before implementation
Depends on: P5-T10, P5-T11, P5-T12, P5-T22b, P5-T25, P5-T26, P5-T27, P5-T28 · Size: L · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T13

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T13 and every file under its "Read first"
- [ ] Create branch `plan/p5-t13`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T1: Local connector (MCP server)
Depends on: P2-T2, P4-G, P5-T11, P5-T13 · Size: M · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T1

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T1 and every file under its "Read first"
- [ ] Create branch `plan/p5-t1`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T14: The owner's page: plan, questions, risks and progress in one browser page
Depends on: P5-T2, P5-T13, P5-T16 · Size: M · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T14

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T14 and every file under its "Read first"
- [ ] Create branch `plan/p5-t14`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T15: Tell the owner when Vesper waits (Mac and phone notifications)
Depends on: P5-T13 · Size: S · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T15

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T15 and every file under its "Read first"
- [ ] Create branch `plan/p5-t15`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T16: Ceremony levels: the care a project gets is the owner's choice
Depends on: P5-T13 · Size: M · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T16

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T16 and every file under its "Read first"
- [ ] Create branch `plan/p5-t16`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T17: Slices: a walking skeleton first, then plan the next slice with evidence
Depends on: P5-T16 · Size: L · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T17

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T17 and every file under its "Read first"
- [ ] Create branch `plan/p5-t17`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T18: Controlled change: amendments, diff-only critiques and incremental proofs
Depends on: P5-T13 · Size: L · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T18

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T18 and every file under its "Read first"
- [ ] Create branch `plan/p5-t18`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T19: The delivery manager: budgets, triage, colleagues' questions, fewest sittings for the owner
Depends on: P5-T11, P5-T13, P5-T16 · Size: L · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T19

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T19 and every file under its "Read first"
- [ ] Create branch `plan/p5-t19`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T20: Retrospectives: the company learns from each run
Depends on: P5-T3, P5-T12 · Size: M · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T20

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T20 and every file under its "Read first"
- [ ] Create branch `plan/p5-t20`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T21: Facilities checks: the office is ready before long work
Depends on: P5-T9, P5-T15 · Size: S · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T21

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T21 and every file under its "Read first"
- [ ] Create branch `plan/p5-t21`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T2: Packaging: Claude Code plugin, uv/pipx, sandbox image, `vesper open`
Depends on: P4-G · Size: M · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T2

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T2 and every file under its "Read first"
- [ ] Create branch `plan/p5-t2`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T3: Automatic repair loop up to a pull request
Depends on: P2-T2, P4-G · Size: L · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T3

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T3 and every file under its "Read first"
- [ ] Create branch `plan/p5-t3`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T4: Evaluation bench and scorecard
Depends on: P5-T1, P5-T2, P5-T9, P5-T10, P5-T22b · Size: L · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T4

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T4 and every file under its "Read first"
- [ ] Create branch `plan/p5-t4`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T5: Design bench with blind owner rating
Depends on: P5-T4 · Size: M · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T5

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T5 and every file under its "Read first"
- [ ] Create branch `plan/p5-t5`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T7: Each brain's model chosen explicitly for a real project
Depends on: P4-T12 · Size: M · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T7

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T7 and every file under its "Read first"
- [ ] Create branch `plan/p5-t7`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-T8: Deploy and wire the hosted app (facilitated, human-confirmed)
Depends on: P2-T2, P4-T6, P4-T7, P4-T8, P4-T11 · Size: L · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T8

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T8 and every file under its "Read first"
- [ ] Create branch `plan/p5-t8`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)

## Task P5-G: Phase 5 gate
Depends on: P4-G, P5-T1..T5, P5-T7..T28 · Size: M · Spec: `docs/plan/phase-5-doors-repair-release.md`, "Phase gate (P5-G)"

- [ ] Run `/phase-gate`: the stage smokes phase 5 changed, one end-to-end run of a one-screen brief, the owner's judgements (P5-T23's rules)

## Task P5-T6: Release candidates, permission ladder, SETUP.md, v1.0
Depends on: P5-T3, P5-T5, P5-T7, P5-T8, P5-T14, P5-T15, P5-T16, P5-T17, P5-T18, P5-T19, P5-T20, P5-T21, P5-G · Size: M · Spec: `docs/plan/phase-5-doors-repair-release.md`, section P5-T6

- [ ] Run `sh docs/plan/verify-facts.sh`; handle any DRIFT as `docs/plan/README.md` describes
- [ ] Read `docs/plan/00-context.md`, then task P5-T6 and every file under its "Read first"
- [ ] Create branch `plan/p5-t6`
- [ ] Write the failing tests listed under "Acceptance" and watch them fail
- [ ] Implement "Change"; respect "Do not"
- [ ] Run the README step-6 commands and the task's own acceptance commands; paste results in the PR
- [ ] Update the status board (and `verify-facts.sh` if a checked fact changed on purpose)
