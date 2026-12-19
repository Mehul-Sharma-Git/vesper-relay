# ADR-0002: Unit testing and database for Crumb & Co.

Status: accepted
Date: 2026-12-12
Decided by: the owner (owner decision; two lines the first recommended set, ADR-0001, left out)
Supersedes: none

## Context
The plan critique (12 Dec 2026) found two owner decisions missing from ADR-0001: how the page's small
logic (the open-now status from the visitor's clock, the cake email link) is unit tested, and whether
the site keeps any data. G_SITE already drives both behaviours in a real browser at fixed clocks.
Library limits from team/knowledge/technical-lead/capabilities.md (checked 2026-12-07).

## Options
| Line | Option | Limits | For | Against |
| --- | --- | --- | --- | --- |
| Testing | **None: G_SITE's browser scenarios test the logic** (recommended) | Nothing added | The behaviour is tested where visitors see it (fixed clocks, the minute boundaries, the mailto encoding) | A logic slip is found by a browser run, not a fast unit test |
| Testing | Vitest (unit tests for the hours and mailto functions) | MIT, development only (`vitest`) | Fast feedback on the pure functions | One more package, a command gate and a CI step |
| Database | **None: the site keeps no data** (recommended) | Not applicable | Nothing to host, back up or secure | A future order form needs a new decision |
| Database | A hosted form backend later | Not chosen now | Ready for online orders | Out of scope (product.md) |

Recommendation: both lines as marked, because the page is static content plus two small browser
behaviours that G_SITE already drives, and the product keeps no data.

## Decision
The owner chose both recommended lines on 2026-12-12: Testing "None (Recommended)" (G_SITE's browser
scenarios test the logic) and Database "None (Recommended)" (the site keeps no data).

## Consequences
With Vitest, J_PAGE adds unit tests for the pure functions in `src/islands` and a command gate runs
them in CI. With none, G_SITE's clock and mailto scenarios stay the tests for that logic.
