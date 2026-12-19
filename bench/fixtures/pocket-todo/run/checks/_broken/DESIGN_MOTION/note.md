# DESIGN_MOTION broken variant

Promise it breaks: Under prefers-reduced-motion only motion.json's fallbacks run (R8).

Change: files/.storybook/preview.ts starts a script animation (Element.animate, translateY, infinite) on every story without checking prefers-reduced-motion; the stylesheet's reduce clamp cannot reach a Web Animation.

Evidence: [verified] mechanism: the gate's motion() fails on the same animation added to the approved main mock (`it repeats forever`) and passes without it.

Planner's fix during P4-G (finding 89): against the seed the gate passed on the broken copy too,
because the seed has no `screens-*` stories, so the gate opened an empty story and the wrapper had
nothing to wrap. The variant now also adds `src/screens/Main.stories.tsx` (story id
`screens-main--default`, a plain accessible page), so the wrapper's fault reaches a screen the gate
opens. The seed base still passes vacuously, which is the finding.
