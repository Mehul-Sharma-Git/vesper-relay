# Pocket Todo fixture

The real artifacts from the 9 Nov 2026 test run.

- `plan/`: the approved plan (contract, product, design, design.json, architecture,
  decisions, intake, wireframes HTML + PNG), updated for b7da4d1: `intake.json` carries
  `planning_version: 1`, `planning.json` declares `full` depth with the technical-lead
  architecture handoff, and `api-contract.md` is the canonical contract. On b7da4d1 it passes
  `review`, and `approve` correctly waits for a `review-plan` critique. When the technical-lead
  role file changes, update `architecture.revision` (`verify-facts.sh` checks it). P2-T5 moved
  it to planning manifest version 2 (`intake.json` `planning_version: 2`): `planning.json` now
  holds every full-depth section, taken from `architecture.md` (reachability A1–A13,
  concurrency C1–C10, the proposed risks A9, A11–A13, C5, C6, C8), `acceptance.md` (the
  failure-path rows) and `decisions.md` (threat model); its `estimate` is what `vesper
  estimate` printed with no brain configured. P4-T7 added the tech lead's templates:
  `architecture.md` holds `## Options memo` and `## Components`, and `plan/adr/` the decision
  records for the stack exception (0001) and the database (0002, the options the owner was
  shown: SQLite on the laptop, Neon, Supabase, Turso); `review` shows the hosting pack's
  local-disk warning for it, which ADR-0002 expects (never hosted). P4-T6 added the hosting
  record (0003: not hosted, with Render and Vercel shown) and `planning.json` `decisions`, which
  points the owner's stack, database and hosting decisions at ADR-0001 to ADR-0003 and names the
  jobs that depend on each. It predates P4-T2 (`plan/design/*`); add that
  when a task needs it.
- `checks/`: the three approved gates (`api.py`, `ui.py`, `browser.py`). `browser.py`
  needs Python Playwright and contains a hardcoded browser-path fallback that P1-T4
  makes unnecessary. `checks/_broken/` (P3-T3) holds one broken variant per gate, a patch
  against `reference/` with a `note.md`: G_API without the Origin check on writes (the CSRF
  hole `solution/` shipped with), G_UI without the "New todo" label, G_BROWSER rendering
  titles with `innerHTML`. `prove-checks --against reference` must report all three
  `proven`; regenerate a patch when `reference/` changes.
  P3-T3b folded P2-G's accepted findings in (`findings-triage.md`): G_API also checks the bind (with
  127.0.0.2, so on Linux only), every method and response path, the parser's own replies, malformed framing and
  bodies, exact revisions and row shapes, the stored data, racing writes and the documented deployment layout;
  G_UI local assets and no inline code; G_BROWSER labels, focus, touch targets, the 720px breakpoint, a failed Add,
  stale actions, markup on every surface, the filter reply race and the laptop's list actions.
- `solution/`: the app accepted and exported on 9 Nov (Go was not the stack then: this is
  stdlib Python + static files). It passed the 9 Nov checks only; it fails the checks
  revised during the P1-G gate (no `rev`, Host, Origin or security headers, ASCII-only
  case folding). Keep it as the app that really shipped with the CSRF hole (phase 3).
- `reference/`: a hand-written app that passes the current `checks/` (G_API, G_UI,
  G_BROWSER in the sandbox image, 19 Nov 2026). P3-T3b fixed what the folded-in checks found in it (finding 63). Use it as the known-good candidate for
  `prove-checks` (P3-T3); during P1-G each broken variant of it failed at the assertion
  `plan/acceptance.md` names for it. Update it with any change to `checks/`.
- `p2g-accepted-findings.json`: the 169 findings the owner accepted as risks in the four P2-G
  Pocket Todo runs (20 Nov runs 1 and 3, 21 Nov runs C and R1), exported from their backlogs
  for P3-T3b, which decided each one in `findings-triage.md` (check or risk) and folded the checks into the gates.
- `handoffs/`: the final messages of two launched Claude Code workers from the P3-G rerun
  (run G2): `j-api-grouped-claims.md` (claims grouped under a heading with the label on its own
  line; 5 of its 16 reached `review.json` as a bare label, finding 67) and `j-ui-inline-claims.md`
  (each label inside its line; all 8 arrived whole). P3-T1c's tests use them.
  `j-api-heading-claims.md` is J_API's first attempt from the P3-G second rerun (run G3): the
  label on a group's opening line ("[verified] Lists:") with the substance nested under it; 4 of
  its 11 claims reached `review.json` as the heading alone (finding 70). P3-T1d's tests use it.
- `reviewer-replies/`: raw Claude reviewer outputs (`--output-format json`) whose
  `result` has a sentence before a fenced JSON block, which the current parser rejects;
  `approved-report.json` is the unwrapped verdict that was accepted.
