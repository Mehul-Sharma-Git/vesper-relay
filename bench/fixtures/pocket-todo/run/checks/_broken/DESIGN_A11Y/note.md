# DESIGN_A11Y broken variant

Promise it breaks: No axe-core WCAG 2.x A/AA violation on any screen at 375 and 1280 px, light and dark (R8).

Change: files/.storybook/preview.ts wraps every story with an extra text input that has no label (the screens are page stories, config.json).

Evidence: [verified] mechanism: the gate's a11y() on the approved main mock served as storybook-static/iframe.html passes, and with an unlabelled input added fails with `label (critical)`. Not run through a real Storybook build (offline).

Planner's fix during P4-G (finding 89): against the seed the gate passed on the broken copy too,
because the seed has no `screens-*` stories, so the gate opened an empty story and the wrapper had
nothing to wrap. The variant now also adds `src/screens/Main.stories.tsx` (story id
`screens-main--default`, a plain accessible page), so the wrapper's fault reaches a screen the gate
opens. The seed base still passes vacuously, which is the finding.
