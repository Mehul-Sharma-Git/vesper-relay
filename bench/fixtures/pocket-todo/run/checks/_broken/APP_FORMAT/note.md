# APP_FORMAT broken variant

Promise it breaks: Every file is Prettier-formatted (R9).

Change: change.patch re-indents one line of src/lib/utils.ts to four spaces. It still type-checks and lints.

Evidence: [inferred] prettier --check reports the file; not run here.
