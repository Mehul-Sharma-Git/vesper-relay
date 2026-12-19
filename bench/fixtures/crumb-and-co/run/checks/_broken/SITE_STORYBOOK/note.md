# SITE_STORYBOOK: broken variant

Promise broken: `pnpm run build-storybook` builds every story (R4, R5).

Change: Adds the build-storybook script and .storybook/main.ts, and a NoticePill story that imports `@/components/ui/badge`, which is never added. The Storybook build must fail.

Evidence: Inconclusive against the seed: the seed has no Storybook packages, so the build fails for that reason too. Re-prove against J_COMPONENTS's accepted output by adding only the badge story.
