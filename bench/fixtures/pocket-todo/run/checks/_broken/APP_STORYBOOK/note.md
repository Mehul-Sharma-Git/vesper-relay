# APP_STORYBOOK broken variant

Promise it breaks: Storybook builds statically (R8).

Change: change.patch makes .storybook/preview.ts import ../src/styles/missing.css, which does not exist. The app build is untouched.

Evidence: [inferred] storybook build fails to resolve the import; not run here.
