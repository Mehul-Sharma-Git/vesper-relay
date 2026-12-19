# SITE_CHECK: broken variant

Promise broken: The project type-checks under astro check (R5).

Change: Declares `cn()` as returning `number` while it returns a string: valid JavaScript the bundler builds, a TypeScript error `astro check` must report.

Evidence: Not run here: no node_modules (no network). Conclusive against the seed if the seed's own `pnpm run check` passes [assumed].
