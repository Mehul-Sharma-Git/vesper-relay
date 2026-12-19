# Decisions

## Confirmed by owner
- D1 Audience: one person (the owner), using a phone browser and a laptop browser.
- D2 Data per todo: title and done state, plus user-defined lists/categories (e.g. Work, Home). Add, complete, delete, filter active/done.

- D3 Data lives on the owner's laptop (local server + SQLite); phone uses it over home Wi-Fi while the laptop is on. No hosting, no login.
- D4 Lists: each todo in exactly one list; an Inbox list always exists; lists can be renamed; deleting a list deletes its todos after confirmation.

- D5 Layout: the designer's direction the owner picks for P4-G (plan/design.json); the behaviours in design.md stay.
- D6 Scope for P4-G (owner, 7 Dec 2026): the same product as before, rebuilt with the `vite-app` seed and a Go API.


- D8 Stack, framework, libraries, auth, deployment, existing data and build or buy: the owner accepted
  the recommended set in ADR-0004 on 11 Dec 2026 ("accept both sets and the defaults"), with the designer's three detail
  questions at their defaults (below).

## Delegated defaults (planner)
- Design details the designer asked about (11 Dec 2026), the owner took the designer's defaults (11 Dec 2026): an empty title's message shows beside the field and in the status line; "Saved …" messages stay until the next action (errors and "another device" notices always stay); the 64 px list headline stays regular weight.
- Inbox cannot be deleted or renamed (it is the always-present list).
- Server listens on 127.0.0.1 by default; `--addr 0.0.0.0:PORT` exposes it to the home network for the phone. No login: anyone on that Wi-Fi can use it.
- Todo title 1-200 chars, list name 1-40 chars, list names unique ignoring case (Unicode case folding). Todos ordered oldest first.
- Open the app by `localhost` or the laptop's IP address (for example `http://192.168.1.20:8742`); other host names are refused. Other websites cannot read, change or frame the app (api-contract.md, Browser safety).
- A list delete only goes through if the list has not changed since the user confirmed it (its revision).
- Changes from two devices: the delete guard above; everything else is last write wins, and each device catches up on reload (architecture.md, Concurrent changes).
- Deleting a todo needs no confirmation; deleting a list does.
- File layout inside `src/` and `server/internal/`, names and internal helpers: engineers decide within the plan. The stack, framework and every library are the owner's (ADR-0004).

## Threat model (the owner's decision; confirmed by approving this plan)
- Trusted: the owner and the owner's own devices and browser; with `--addr 0.0.0.0:PORT`, every
  device on the home Wi-Fi (A9); programs and accounts on the laptop that use the loopback
  port (A11).
- Defended (in scope): other websites open in the owner's browser (cross-site writes, DNS
  rebinding, framing, reading); wrong, malformed or oversized input from any client; the
  owner's own devices changing the same data at once; other accounts reading the database
  file (A10).
- Outside (each a proposed risk in architecture.md): someone watching or flooding the home
  network (A12), other web content that used the same browser origin earlier (A13), hostile
  local programs using the port (A11), and anyone with physical access to the laptop.

## Open / risks
- No authentication on the home network (accepted for v1 by D3; revisit before any hosting). Other websites in the owner's browser are refused, but anyone on that Wi-Fi can still use the app.
- Phone access depends on the laptop being on and the OS firewall allowing the port.
- Risks proposed for v1, each with its reason in architecture.md: Wi-Fi devices (A9), local programs using the loopback port (A11), someone on the home network (A12), other content on the same browser origin (A13), two devices renaming or ticking the same thing (C5), a duplicate after a lost response (C6). Only the owner accepts them, by approving this plan.

## Escalate if
- Any need for accounts, hosting, sync conflict handling, or tags arises.
