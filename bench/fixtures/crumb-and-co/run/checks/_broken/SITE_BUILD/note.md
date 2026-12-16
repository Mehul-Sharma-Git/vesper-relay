# SITE_BUILD: broken variant

Promise broken: `pnpm run build` writes dist/ (R1, R5).

Change: index.astro imports `@/content/bakery`, which does not exist in the seed: the plausible mistake of a page wired to a content module that was never written.

Evidence: Not run here (no node_modules).


Planner's fix during P4-G: the first variant only imported the missing module, and the build dropped the
unused import before resolving it, so SITE_BUILD passed on it (prove-checks: passes_broken). The page now
uses the import (`{bakery.name}` in the h1), as a page wired to a content module would.
