# Test strategy: Pocket Todo P4-G (QA)

Builders own unit tests (Vitest and Testing Library in `src/`, Go tests in `server/`), and the
project's own commands run them (APP_TEST, GO_TEST). QA owns the contract and integration checks
(G_API), the end-to-end journeys in a real browser (G_BROWSER), and the design gates' configuration.
The failure-path matrix is `plan/acceptance.md` (70 rows; the same rows are in `planning.json`
`failure_paths`). Every check has a broken variant in `checks/_broken/<CHECK_ID>/`.

## Risks, levels and checks

| Risk | Level | Check |
|---|---|---|
| A stale list delete from one device removes todos another device just added (C1) | contract (revision rules, 25 racing rounds) + end-to-end (dialog open while another device adds) | G_API, G_BROWSER |
| Another website writes through the owner's browser: cross-site form or fetch, DNS rebinding (A2, A3) | contract: every route and method with foreign or malformed Host and Origin, wrong media types; a refusal changes nothing | G_API |
| Another website reads the JSON or frames the page (A4, A5) | contract: exactly one CSP, DENY and nosniff on every reply the app writes, no CORS | G_API |
| The static handler serves something outside the built app: dot-files, a symlink out, `..`, the database, a directory listing, `/api/*` falling through (A7) | integration: the server on a fixture `--static` folder the gate controls | G_API |
| An oversized, malformed or stalled body crashes or holds the server; a limit that trusts Content-Length (A8) | contract: 64,000 / 65,537 bytes, chunked 70 KB, framing, malformed JSON, a stalled client while another writes | G_API |
| Wrong types coerced, names not unique under full case folding, limits counted in bytes (R1, R2) | contract | G_API |
| Data lost on restart, todos orphaned, ids reused (R3, C3) | integration: restart on the same file, the SQLite file read directly | G_API |
| The database readable by other accounts (A10); titles or names written to the log | integration: file modes at start, after writes, after a 644 restart; all server output read | G_API |
| The server binds every interface by default (A1) | integration: default address, `--addr 127.0.0.1:0` and `0.0.0.0:0` against 127.0.0.2 | G_API |
| Simultaneous writes fail (SQLITE_BUSY) or lose revision updates (C10) | contract: 20 parallel adds; 20 mixed writes; unit: race detector | G_API, GO_TEST |
| The UI fits 375px but scrolls sideways or hides controls at 320px; the 720px breakpoint is wrong | end-to-end at 320x740, 719, 720 and 1280 | G_BROWSER |
| A title or name with markup runs script (A6) | end-to-end: markup in a title and a list name on every surface | G_BROWSER |
| A Radix primitive injects a `<style>` the CSP blocks, so a menu or dialog breaks only in the served app | end-to-end under the server's real CSP: any violation, script error or `<style>` element fails | G_BROWSER |
| The served app wraps the page in the seed's Layout (header, Main nav, Sign up link, a centred column) or never turns dark, while the design gates, which open Storybook stories, pass | end-to-end on the served app at 375 and 1280 px, light and dark | G_BROWSER |
| A two-device conflict loses the draft or the typed name, or is not announced (C2, C4, C9) | end-to-end: "another device" is this script calling the API; announcements read from a recorder, not the DOM React owns | G_BROWSER |
| An older reply renders under a newer choice (C7) | end-to-end: a held reply released after switching list or filter | G_BROWSER |
| A double click on Add creates two todos; a failed Add is retried or clears the draft | end-to-end: POST held, Add double-clicked and Enter pressed; POST aborted | G_BROWSER |
| Keyboard: focus lost after rename, dialog or menu; the dialog is not modal | end-to-end, keyboard only: Tab, Enter, Escape, Shift+Tab, with the focused element asserted | G_BROWSER |
| Colours and sizes outside the tokens; the stock shadcn look | static scan of `src/` and `index.html` | DESIGN_TOKENS, DESIGN_ANTIPATTERNS |
| A component or state built without a story, or a story with an accessibility violation | component (Storybook) at 375/1280, light/dark | DESIGN_STORIES |
| Screens inaccessible, animating under reduced motion, or drifting from the mocks | component (page stories `Screens/<name>`) at 375/1280, light/dark | DESIGN_A11Y, DESIGN_MOTION, DESIGN_FIDELITY |
| Hand-edited theme; type, lint, format, unit, build, Storybook, e2e failures | the project's own commands | APP_THEME, APP_TYPES, APP_LINT, APP_FORMAT, APP_TEST, APP_BUILD, APP_STORYBOOK, APP_E2E |
| Go code unformatted, a vet, staticcheck or lint finding, a known vulnerability reachable, a data race (A14) | static analysis and unit tests of `server/` | GO_FMT, GO_VET, GO_STATICCHECK, GO_LINT, GO_VULN, GO_TEST |

## Decisions in this draft

- **Go gates run only for J_API.** J_COMPONENTS and J_UI write no Go (their paths have no
  `server/`), and J_COMPONENTS runs before `server/` exists. Each command runs inside `server/`
  (its own module, so the Go tools never walk `node_modules/`). The build setup's Go steps do
  nothing without `server/go.mod`, skip `go mod download` for a vendored module, and keep the
  vulnerability database in `.vulndb/` (ignored); GO_VULN reads it with `govulncheck -C server`.
- **G_API builds the server from the candidate** with no network (`GOPROXY=off`,
  `GOTOOLCHAIN=local`) and serves a static fixture it controls, not the frontend build, so J_API's
  verdict depends only on J_API's code (plan/acceptance.md, Corrections, item 5). It still checks
  the app routes, types and missing-folder behaviour the built app relies on.
- **G_BROWSER builds the real app** (`pnpm run build`) and serves it with the candidate's server,
  so the CSP is the one the owner gets.
- **The design gates open page stories, not the served app.** The gates serve a static folder
  with no API, so the app cannot reach the mocked states there. `config.json` points each screen
  at `/iframe.html?id=screens-<name>--default` in `storybook-static`, and J_UI's goal now asks for
  those stories from fixture data. Dark mode follows `prefers-color-scheme` (`dark_class` null),
  and J_COMPONENTS's goal now asks Storybook to follow it; the seed's decorator forced light.
- **The mocks' fonts.** The approved `notebook.css` imports `../fonts/fonts.css`, which lies
  outside the folder the gates serve, so every mock rendered in fallback fonts (verified: 404,
  no font loaded). The fonts are copied into `design-gates/mocks/fonts/` and the import repointed;
  nothing else in the mocks changed.

## Limits of this draft

- **Not run here:** G_BROWSER end to end, every APP_* check, DESIGN_STORIES, and the browser
  design gates through a real Storybook build. This environment has no network, no pnpm store
  and no Go module cache. G_API was run in full against a stand-in Go server on the standard
  library (it passes; three wrong variants fail on the intended assertion). G_BROWSER's helpers
  were run against the approved mocks under the real CSP. The browser design gates' mechanisms
  were run against the mocks served as `storybook-static/iframe.html` with my screen paths.
- **prove-checks runs against the seed** (no known-good build): every check that needs `server/`
  or the pages fails on the seed and is reported inconclusive, as qa-handoff.md expects.
- **Depth:** the plan states no depth. These checks meet `focused` (a broken variant per check).
  Not added for `full`: Firefox and WebKit, a load test, a baseline security scan, Core Web Vitals,
  and mutation testing (Gremlins needs a `go tool` pin in `server/go.mod`; StrykerJS is a dev
  dependency no accepted decision approves, so the runner's dependency check would refuse it).
- **G_BROWSER runs light mode only**; dark mode is covered by the design gates' stories, not by
  a journey.
- **GO_LINT reads any `.golangci.yml` J_API commits**, so a config could switch linters off; the
  code reviewer should treat such a file as a gate change.
- **C7 for filters** is exercised only if the UI requests `status=active` from the server; a UI
  that filters the list it already has cannot show a stale filter reply, and the gate prints that
  the probe did not arise instead of reporting it passed.
- **An automated accessibility scan is not an accessibility verdict**: axe and the keyboard probes
  in G_BROWSER do not replace a screen-reader pass, which no gate makes.
