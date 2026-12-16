# Design gates

Vesper's reusable design gates (P4-T3, P4-T4). For a build or design run with a frontend job (the
runs whose plan carries the designer's screens), `draft-checks` copies this folder into the run as
`checks/design-gates/` and adds six command gates to the contract. `J_COMPONENTS`, the components
job that runs before any page, gets `DESIGN_TOKENS` and `DESIGN_STORIES`; every other frontend job
(the pages) gets the other five, `DESIGN_TOKENS` included. With no page job, `J_COMPONENTS` gets all
six. Each one runs in the gate's copy of the candidate, with this folder laid over it as
`.vesper-design/`:

```sh
node .vesper-design/gate.ts tokens|antipatterns|a11y|motion|fidelity|stories
```

`prove-checks` also runs `node .vesper-design/gate.ts mocks` before approval: the `dom` rules on
each approved screen itself (with the project served at `/`, as for the candidate gates),
labelled `<screen> mock`. A screen that fails them blocks approval, since no candidate built to it
could pass; the designer changes the screen, or the rule is wrong (P4-G finding 97). It builds nothing:
a screen should link only its own files and `../fonts/`; a link into an unbuilt folder such as
`dist/` is a 404, and the screen is checked without it. A run with the design gates needs this
check before approval at every depth. Like the candidate gates, it checks the screens `config.json`
names.

Exit 0 passes, 1 fails (each problem on a `FAIL` line), 2 means the gate could not run. Node
runs the TypeScript directly (type stripping, Node 22.18 or later). Playwright and axe-core come
from the project's `node_modules`, else from the sandbox image's global install. Gates run with
no network.

| Check | Gate | Fails when |
| --- | --- | --- |
| `DESIGN_TOKENS` | `tokens` | A source file holds a raw colour (hex, `rgb()`, `hsl()`, `oklch()` and the other colour functions) or a raw px size (`0px` excepted, Tailwind arbitrary values such as `w-[13px]` included), outside the generated token and theme files in `token_files`. Tests, fixtures and stories are skipped, and so are comments |
| `DESIGN_ANTIPATTERNS` | `antipatterns` | Any machine rule in the designer's `anti-patterns.md` matches (`rules.json` is that file's rules): `source` and `share` rules on the source files, `dom` rules on each screen in the browser at the rule's widths, light and dark. A control (link, button, form field, label, summary or control role) is never a card for `AP-05`, nor is anything inside one other than a link. The stock shadcn theme fails here, its theme file included. Each rule must catch its own failing examples and pass its passing ones, or the gate refuses to run |
| `DESIGN_A11Y` | `a11y` | axe-core reports a WCAG 2.x A or AA violation on any screen, at each width in `widths`, light and dark |
| `DESIGN_MOTION` | `motion` | With `prefers-reduced-motion: reduce`, the page starts an animation or transition, on load or while scrolling, that the `reduced_motion` fallbacks in `motion.json` do not allow: a fallback that says fade or opacity allows opacity, one that says colour allows colour changes, each no longer than the duration it names (200 ms if none), and nothing repeats forever. A fallback of "none" allows nothing, and "no fade" or "without colour" allows nothing of that kind. An instant change (1 ms or less) is always allowed |
| `DESIGN_FIDELITY` | `fidelity` | A screen, at each width and theme, differs from its approved mock by more than its `threshold` share of pixels: both full-page screenshots drawn at a quarter size, then compared per pixel by colour distance (pixelmatch's YIQ measure, threshold 0.1). It saves `<screen>-<width>-<theme>-side-by-side.png` (mock left, candidate right), `-diff.png` and `fidelity.txt` to the gate's artifacts, which the designer reviews |
| `DESIGN_STORIES` | `stories` | Runs `storybook.build` (Storybook's static build), then reads `<storybook.out>/index.json` (Storybook 7 or later). It fails when a component in `components.json` has no story whose title ends in its name, when a state it lists (other than `default`) is named by none of that component's stories, when the build has no stories, or when a story, at each width and theme, does not render or has an axe-core WCAG 2.x A or AA violation. It saves `<story>-<width>-<theme>-story.png` and `stories.txt` (each story's title, name and id) to the gate's artifacts, which the designer reviews before any page job starts |

After the gates pass, the runner launches the designer as a blocking reviewer (lens `design`)
with those side-by-side and story screenshots, before the code reviewer. The `Review only:` entries in
`anti-patterns.md` are its to judge.

## Files

| File | What it holds |
| --- | --- |
| `gate.ts` | The command line: reads `config.json` and runs one gate |
| `source.ts` | Token compliance and the `source` and `share` rules |
| `browser.ts` | The static server, accessibility, reduced motion, fidelity, the `dom` rules and the stories |
| `rules.json` | The machine rules from `team/knowledge/designer/anti-patterns.md`; `draft-checks` rewrites it from the pack, and a test keeps this copy equal to it |
| `config.json` | Written by `draft-checks` when the run has none; QA finishes it (below) |
| `mocks/` | The approved screens from `plan/design/screens/`, copied by `draft-checks` |
| `fonts/` | The approved fonts from `plan/design/fonts/` (the screens link them as `../fonts/`), copied by `draft-checks` |
| `motion.json` | The approved `plan/design/motion.json`, copied by `draft-checks` |
| `components.json` | The approved `plan/design/components.json`, copied by `draft-checks` |

## config.json

```json
{
  "source": ["src"],
  "token_files": ["src/styles/tokens.css"],
  "build": ["pnpm", "build"],
  "serve": "dist",
  "dark_class": null,
  "widths": [375, 1280],
  "themes": ["light", "dark"],
  "settle_ms": 300,
  "screens": {"home": {"path": "/", "mock": "mocks/home.html", "threshold": 0.05}},
  "storybook": {"build": ["pnpm", "build-storybook"], "out": "storybook-static"}
}
```

- `source`: files and folders the source scans read (relative to the candidate root).
- `token_files`: the generated token and theme files, the only files allowed raw values.
- `build`: a command run before the browser gates (`null` when build setup already built the
  app into an ignored folder such as `dist`).
- `serve`: the folder served at `/`; a path without an extension falls back to `index.html`.
  This folder is served at `/__vesper/`: the mocks at `/__vesper/mocks/`, so the `../fonts/` they
  link reaches `fonts/` (the approved `plan/design/fonts`), never the candidate's `/fonts/`. The
  path `/__vesper/` is reserved: an app's own files under it are not served to the gates.
- `dark_class`: a class set on `<html>` for the dark theme, for apps that switch with a class
  rather than `prefers-color-scheme` (shadcn's `dark`).
- `screens`: each approved screen, the path the app serves it at, its mock, and its fidelity
  threshold (a share from 0 to 1). A screen whose content depends on the time (an "open now"
  line, today's date) names the instant its mock shows as `clock`, an ISO 8601 time with its UTC
  offset (`"2026-06-11T10:40:00+01:00"`): every browser gate fixes the page's `Date` there for that
  screen, mock and candidate alike (P4-G finding 98). The clock fixes the instant only; a page that
  reads local time (`getHours()` rather than `Intl` with an explicit zone) also needs `timezone`,
  the IANA zone the mock was drawn in (`"Europe/London"`), else it reads the gate's own zone.
- `storybook`: for `DESIGN_STORIES`, the command that builds Storybook statically (`null` when
  build setup already built it) and the folder it writes. The stories gate uses `widths`,
  `themes`, `dark_class` and `settle_ms` too, and needs no `screens`.
