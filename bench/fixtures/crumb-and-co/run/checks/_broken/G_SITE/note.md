# G_SITE: broken variant

Promise broken: Open now is decided from the visitor's clock, not at build time; with JavaScript off there is no open-now line (R1, design.md States).

Change: Writes 'Open now, until 16:00' into the page's static HTML, the mistake of computing the status in the Astro frontmatter at build time.

Evidence: [verified] the same line added to the approved no-JS mock makes G_SITE fail with `JavaScript off at 375px: an open-now line is in the static HTML` (and at 1280). Inconclusive against the seed, which fails G_SITE throughout.
