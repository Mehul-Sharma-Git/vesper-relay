# APP_TYPES broken variant

Promise it breaks: The app type-checks under TypeScript strict (R9).

Change: change.patch adds `export const LIST_NAME_MAX: number = "40";` to src/lib/utils.ts: a string where a number is declared.

Evidence: [inferred] tsc reports TS2322; not run here (no node_modules offline).
