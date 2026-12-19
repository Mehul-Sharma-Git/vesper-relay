# DESIGN_STORIES: broken variant

Promise broken: Every component and state in components.json has a story (R4).

Change: Sets up Storybook with a Button story for primary and outline only: no story for the hover, focus-visible or external states, and no story for the other 21 components.

Evidence: Inconclusive against the seed (no Storybook packages). Re-prove against J_COMPONENTS's output by deleting only the Button `External` story: the coverage check must report `Button: no story shows state external`.
