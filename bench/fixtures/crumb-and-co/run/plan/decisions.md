# Decisions

## Confirmed by owner
- D1 Brief (owner, 7 Dec 2026): "A landing page for Crumb & Co., a small neighbourhood bakery: what they
  bake, opening hours, where to find them, and how to order a celebration cake." The planner's
  representative content in product.md was approved with the brief ("OK").
- D2 Direction brief: the owner asked the designer to propose it ("designer proposes", 7 Dec 2026)
  and reviews it with the three directions; the owner picks or mixes a direction (plan/design.json).


- D4 Stack, framework, libraries, hosting, auth, deployment and build or buy: the owner accepted the
  recommended set in ADR-0001 on 11 Dec 2026 ("accept both sets and the defaults").

- D5 The cake enquiry opens with 8-inch and lemon and elderflower chosen, as in direction C: stated on the
  owner's decision sheet of 11 Dec 2026 and accepted with it ("accept both sets and the defaults").

- D6 Testing: none beyond G_SITE's browser scenarios; Database: none (the owner, 12 Dec 2026, ADR-0002).

## Delegated defaults (planner)
- The designer's four design.md proposals (round 2: header links from 900 px, the status line's four
  messages, JavaScript off with the dark theme, the pinned strip and en-GB), which the designer
  addressed to the planner, are accepted into design.md (11 Dec 2026).
- Cake enquiries go by email (`mailto:`) or phone; no form posts anywhere (product.md, Excluded).
- No analytics, cookies or third-party requests.
- Bakery time zone Europe/London for "open now".
- Content (names, prices, hours) is representative; the owner replaces it before going live.
- File layout inside `src/`, names and internal helpers: engineers decide within the plan.

## Threat model (the owner's decision; confirmed by approving this plan)
- Trusted: the owner and whoever edits the repository and the hosting account.
- Defended (in scope): visitors' privacy (no third-party requests, no tracking); text in the content
  module never becomes markup; the page works without JavaScript for the essentials.
- Outside (each a proposed risk in architecture.md): someone taking over the repository or hosting
  account (A5).

## Open / risks
- Hosting: Cloudflare Pages Free (ADR-0001, the owner's answer); deploying is a later, separately confirmed step
  (00-context: every outward step needs the owner's confirmation at the time).
- Proposed risks: A5 (account takeover), C1 (no concurrent writes exist). Only the owner accepts them,
  by approving this plan.

## Escalate if
- Online ordering, payments, a form that posts, accounts, or a CMS is wanted.
