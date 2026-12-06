---
title: Library rubric
tags: [library, dependency, licence, maintenance, security, size, lock-in, rubric, template]
last_checked: 2026-12-06
sources: [https://securityscorecards.dev/, https://osv.dev/, https://spdx.org/licenses/, https://bundlephobia.com/]
licence: Our own words
---
# Library rubric

Before a plan adds a library the default stack does not already name (00-context.md, "Default
stack"), score it here and put the table in the options memo or a decision record. The
standard library and the default stack come first; a new dependency must earn its place.

| Criterion | Good | Warning | Stop |
| --- | --- | --- | --- |
| Maturity | Stable major version, used by many projects | Pre-1.0 or one large user | Experimental, or abandoned forks |
| Maintenance | Release in the last 6 months, issues answered | No release for a year | Archived, or the maintainer asks for a replacement |
| Licence | MIT, BSD, Apache-2.0, ISC | MPL-2.0, LGPL (check how it links) | GPL or AGPL in a closed product, no licence, custom terms |
| Size | Small and tree-shakeable (frontend), few transitive dependencies | Pulls in a framework of its own | Doubles the bundle or the module graph |
| Security history | Advisories fixed quickly; an OpenSSF Scorecard you can read | Slow fixes | Open critical advisory (osv.dev) |
| Lock-in | Plain interfaces, easy to wrap and replace | Its types spread through the code | Owns your data format or your hosting |

Check each with a source: the repository (last release, open issues), the licence file
(SPDX id), osv.dev or `govulncheck`/`pnpm audit` for advisories, and the bundle or module size.
Record the date checked. One "Stop" rules a library out; two "Warning"s need a reason in the
plan. Wrap a library that scores any "Warning" on lock-in behind a small interface the
project owns.
