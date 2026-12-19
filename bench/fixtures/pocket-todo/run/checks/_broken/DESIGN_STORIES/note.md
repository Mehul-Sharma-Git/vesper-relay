# DESIGN_STORIES broken variant

Promise it breaks: Every component and state in components.json has a story (R8; components first).

Change: files/.storybook/main.ts limits Storybook to src/components/ui/button.stories.tsx, so every other component has no story.

Evidence: [verified] mechanism: the gate's coverage() reports 17 problems for a build with only Button's stories. The seed also fails (it only has Button).
