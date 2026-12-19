# APP_LINT broken variant

Promise it breaks: ESLint (typescript-eslint strictTypeChecked) is clean (R9).

Change: change.patch adds a function that starts a promise and drops it (`Promise.resolve(cn());`). It type-checks and is formatted; only @typescript-eslint/no-floating-promises catches it.

Evidence: [inferred] from eslint.config.js (strictTypeChecked enables no-floating-promises); not run here.
