# APP_BUILD broken variant

Promise it breaks: `pnpm run build` produces the app (R9).

Change: change.patch points index.html's entry script at /src/main.ts, a file that does not exist. tsc -b still passes; vite build fails to resolve the entry.

Evidence: [inferred] not run here.
