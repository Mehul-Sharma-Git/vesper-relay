# Acceptance: failure-path matrix (QA)

P4-G: the Go server in `server/` (architecture.md) and the built Vite app. Rows carried over from the
Python Pocket Todo (P1-G to P3-G) where the contract is unchanged; A7, the framing rows and the UI rows
rewritten for the Go static handler and the Notebook design (plan/design.md, plan/design/screens/).
planning.json `failure_paths` holds the same rows.

Each row: a requirement or an item from architecture.md (A = reachability, C = concurrent change), the
scenario, the gate assertion, and the wrong build it catches. Items proposed as risks in architecture.md
(A9, A11-A14, C5, C6, C8) have no row; the owner accepts them by approving the plan.

## Corrections for the owner (Go's net/http)

Checked against Go 1.27's net/http with a stand-in server (QA, draft-checks). These change what the
P1-G to P3-G gate asked; approving the plan accepts them.

1. **Host refusals Go makes itself.** With no `Host`, two `Host` headers, or `Host: a@127.0.0.1`, Go's
   parser answers 400 before any handler runs. The contract says 403. G_API accepts 400 or 403 for
   exactly these three; every other bad Host must get the app's 403. Effect on coverage: none (the
   request is refused and changes nothing).
2. **Replies the parser writes** (a bad request line or version, a header over 1 MB) carry no CSP,
   X-Frame-Options or nosniff: net/http writes them without calling the app. G_API asks only for a
   framed 4xx or 5xx. Effect: a browser never renders these as the app's page (text/plain, no app
   content); the headers are still required on every reply the app writes, errors included.
3. **Chunked bodies** are valid HTTP/1.1 and Go reads them; the Python gate wanted a 4xx. G_API now
   wants 413 for a chunked body over 64 KB (proves the limit is MaxBytesReader, not a Content-Length
   check) and a small one read whole or refused. A 30-digit Content-Length is refused by Go's
   parser with 400; 400 or 413 is accepted.
4. **A lone surrogate** in a JSON string is decoded by Go as U+FFFD; G_API accepts 201 or 400 and
   only refuses a 5xx.
5. **The static folder**: G_API serves a fixture it controls (dot-files, a symlink out, the database
   beside `dist/`, a file under `dist/api/`) instead of `pnpm run build`, so J_API's verdict does not
   depend on J_UI's frontend and A7 is judged on its rules. G_BROWSER serves the real build.

| Item | Scenario | Assertion | Wrong build it catches | Gate |
|---|---|---|---|---|
| R1 | Create "Work", then "work", "École", then "école" and "ÉCOLE" | 201, 409, 201, 409, 409 | No uniqueness, or one that compares bytes | G_API |
| R1 | Rename "House" to "HOUSE" | 200, name "HOUSE" | A uniqueness check that collides with the list's own row | G_API |
| R1 | Rename or delete Inbox | 400 | Inbox unprotected | G_API |
| R1 | Create "Straße" then "STRASSE"; create "inbox" and "INBOX"; rename a list to "Inbox"; add "apple" to Home and Work | 409 each; lists ordered Inbox, apple, Home, Work | strings.ToLower or EqualFold instead of cases.Fold, an Inbox stored unfolded, or sorting by the typed name | G_API |
| R1, R2 | A 40-character name, 40 "é" (80 bytes), a 200-character title, a rename to "  Spaced  " and to 41 characters; names and titles with quotes, apostrophes and SQL-looking text | accepted, accepted, accepted, trimmed, 400; every text round-trips exactly | Exclusive limits, a byte count (len) instead of characters, a rename that skips the create rules, or SQL built from strings | G_API |
| R1, C1 | Delete "Work" with no rev, rev=one, rev=-1, rev= (empty), an old rev, then the current rev | 400, 400, 400, 400, 409 (list and todos still there), 204 | A delete with no guard, a signed or lenient rev parse, or a guard on name and count | G_API |
| C1 | Note rev, delete one todo and add another (same count), delete with the old rev | 409 | A guard on the todo count instead of a revision | G_API |
| C1 | Complete, reopen, and re-send the same done value; each time delete with the rev from before | rev rises each time; 409 each time | A revision that ignores completion or a no-op PATCH | G_API |
| C1 | Delete one todo alone; then a duplicate rename, a blank name, a bad done, a blank title and a repeat delete | the delete raises rev; the refused writes change no record and no rev | A delete that skips the revision, or a refused write that bumps it | G_API |
| R1, C1 | Read the revisions around each change | Inbox and a new list start at 1; each add, PATCH, todo delete and rename adds exactly 1; a PATCH's done value is stored | A revision starting at 0, raised twice, or a PATCH that is not saved | G_API |
| R7, C1, C9 | 25 rounds each: an add racing a delete that carries the revision from before it; two devices creating one name in two casings | never 201 and 204 together, no orphan rows; one 201 and one 409 | A revision read before BEGIN IMMEDIATE, or a name check outside the transaction | G_API |
| R2 | Add, complete, filter, delete todos; empty and long titles | statuses and lists as in the contract | Missing validation or filters | G_API |
| R2 | Wrong types: title 5, null or []; listId true, "1", null, 1.5 or missing; done 1, null or "true"; a body that is an array, a number or null | 400 each, nothing created or changed | Decoding into Go structs that coerce or default (a missing done is false; a float truncates) | G_API |
| R2 | Every list and todo in every reply; a 204 reply | the contract's fields and types (done is true or false); an empty body | Rows missing fields, or done as 0 and 1 | G_API |
| R2, A8 | Malformed ids and parameters (abc, 30 digits, (1)OR(inbox=0), -1, 1e3, no list, unknown routes, PUT); bodies that are empty, invalid UTF-8, nested 20,000 deep, a 5,000-digit integer, cut JSON, two JSON values; two Content-Length values, a short body, a negative length; a fragment or a malformed request target | a 4xx each, never a 5xx; nothing changed | A 500 on input the contract calls wrong, a short body taken as complete, or a decoder that ignores trailing data | G_API |
| R2, A8 | A lone surrogate in a name or title (Go's decoder reads it as U+FFFD) | 201 or 400, never a 5xx | A crash on text Go decodes leniently | G_API |
| R3 | Delete a list with a todo, then restart the server | its todos are gone; the rest survives | No cascade (foreign_keys off on a pooled connection), or data kept only in memory | G_API |
| R3, C3 | Delete a list, then read the database file; leave a populated list, retire the highest ids and restart | no orphan rows; lists, todos, ids and revisions unchanged; new ids above the retired ones | Todos hidden instead of deleted, or ids without AUTOINCREMENT | G_API |
| C3 | Delete the newest list and todo, then create new ones | new ids are larger than the deleted ones | Ids reused after a delete | G_API |
| R6, A7 | --static is a fixture: GET and HEAD of dot-files (/.env, /assets/.secret.js, /.well-known/), a symlink out and a symlinked folder, /assets and /assets/ (a listing), ../ and encoded ../ (%2e%2e, ..%2f) to a file and to the database beside dist, /api/fixture.txt (a file under dist/api), /go.mod, /server/go.mod, /lists/1/extra, /lists/, a missing file | 404 each and no byte of a file outside the rules; /api/lists is still the API | http.FileServer or http.Dir (serves dot-files and listings, follows symlinks), ServeMux's 301 for a non-clean path, or /api/* falling through to a file | G_API |
| A7 | GET and HEAD of /, /lists/1, /lists/99999, the built JS, CSS, SVG and woff2 files; HEAD of them with a foreign Host; a missing --static folder | 200 with index.html (the same reply for the app routes) and the right type for each file; 403; 404 for app paths while the API still works | A handler that misses the app routes, serves the wrong type, skips the Host check on HEAD, or crashes without dist | G_API |
| R6, A8 | A 70 KB body on all four body routes; a chunked 70 KB body | 413 each, nothing changed | No limit, one on some routes, or a limit that trusts Content-Length (chunked bodies have none) | G_API |
| A8 | A 64,000-byte body, a 65,537-byte body and a 30-digit Content-Length; a small chunked body; a request stalled mid-body while another device reads and writes | 201, 413, 400 or 413; 201 read whole or a 4xx; the other device is served and its write saved | A limit off by a few bytes, a server without read timeouts, or a write lock held while a body is read | G_API |
| R6, A3 | On every route and method (GET /, /lists/{id}, an asset, /health, both lists, both todo collections; POST, PATCH, DELETE of lists and todos): Host evil.example, localhost.evil.example, LOCALHOST.evil.example, 127.0.0.1.evil.example:PORT, 127.0.0.1:PORT.evil.example, 1.2.3.4.evil.example, localhost.:PORT, 127.0.0.1:x, a@127.0.0.1, empty, missing, or two Host headers | 403 each; Go's own parser answers 400 for a@127.0.0.1, a missing Host and two Host headers before any handler, which is accepted as the refusal | No Host check, a prefix or unanchored match, or a case-insensitive one | G_API |
| A3 | Host localhost, localhost:PORT, 127.0.0.1:PORT, [::1], [::1]:PORT | served | A Host check that refuses legitimate addresses | G_API |
| A3 | Host 1.2.3.4.5, 256.1.1.1, 1.2.3, 999.0.0.1:PORT, [1::2::3], [::1, [::g], ::1, 127.0.0.1:PORT:PORT, 0x7f.0.0.1; OPTIONS, PUT, TRACE, FOO-BAR, get and HEAD with a foreign or no Host; a malformed header line before a second Host | 403 each (400 from Go's parser for no Host); a 4xx for the hidden second Host | Digit-shaped text taken as an address, net.ParseIP accepting an unbracketed IPv6, or a check only in the known handlers | G_API |
| A1, A3 | Host 192.168.1.20:8080, 192.168.1.20, localhost:000080 or [fe80::1]:PORT; a write with that LAN Host and its Origin | served; 201 | A Host check that allows only loopback names, which breaks the phone | G_API |
| R6, A2 | On all six write routes, Origin http://evil.example, null, https://HOST, http://127.0.0.1:OTHER, http://localhost:PORT (Host is 127.0.0.1:PORT), http://HOST.evil.example, http://HOST/, HTTP://HOST, http://HOST:PORT | 403, nothing changed | No Origin check, or one that compares the host name only, a prefix, or case-insensitively | G_API |
| R6, A2 | On all four body routes, text/plain, form, multipart, application/jsonx, text/json or no Content-Type | 415, nothing changed | A server that parses any body as JSON, a prefix match on the media type, or a check on some routes | G_API |
| A2 | Writes from the app's own origin, JSON with charset | succeed | An Origin check that blocks the app itself | G_API |
| A2 | Two Origin headers, the app's own then a foreign one, on all six write routes | 403 | An Origin check that reads only the first header (Header.Get) | G_API |
| R6, A4 | A request with a foreign Origin | no Access-Control-Allow-Origin in the reply | A server that sends CORS headers | G_API |
| R6, A5 | /, /api/lists, a 404, and refused 400, 403, 413 and 415 replies | CSP with frame-ancestors 'none', X-Frame-Options: DENY, nosniff; JSON replies typed application/json | Headers set only on success paths | G_API |
| A4, A5 | Every reply the app writes: assets, app routes, reads, 201, 200, 204, 400, 403, 404, 409, 413, 415, a preflight, PUT and an unknown method | one CSP of exactly default-src 'self'; frame-ancestors 'none', one DENY, one nosniff, no Access-Control-*; every 4xx a JSON {"error"} (405 included) | Headers added only in the app's handlers, a CSP with an extra source, or ServeMux's plain-text 404 and 405 | G_API |
| A8 | Replies Go's HTTP parser writes itself: a bad request line or version, HTTP/0.9, a 1.1 MB header | framed HTTP with a 4xx or 5xx status (net/http writes these without the app's headers: accepted, see Corrections) | A server that drops the connection or answers garbage | G_API |
| A10 | Start the server on a new database | the database and any journal files have no group or other permissions | A database file created with the default umask | G_API |
| A10 | Write, then restart on the database with its mode set to 644 | the database and journals stay owner-only; the server makes the existing file owner-only | A umask that covers only new files | G_API |
| A1 | Start with --addr 127.0.0.1:0, with no --addr (the default 127.0.0.1:8742), then with --addr 0.0.0.0:0, where 127.0.0.2 is loopback (Linux) | READY names 127.0.0.1 and 127.0.0.2 is refused for the first two; reachable with 0.0.0.0 | A server that binds every interface by default, or ignores --addr | G_API |
| R7, C10 | 20 adds to one list at the same moment; then 10 ticks, 9 adds and a rename at once | all succeed, rev up by exactly 20 each time | No busy timeout or no _txlock=immediate (SQLITE_BUSY), or lost revision updates | G_API |
| C10 | Go unit tests of the store and handlers under the race detector | no data race | Shared state without a lock in the server | GO_TEST |
| A10 | A sentinel list name and todo title created, refused as a duplicate and sent to an unknown list; all server output read | neither text, nor any other title or name the gate used, appears in standard output or error | Request bodies or names logged (architecture.md, Launch) | G_API |
| R5 | Phone at 320x740 in a real browser | labels visible; the menu starts closed and opens from the keyboard; Escape closes it and focuses the toggle; a visible focus ring; 44px targets; the toggle's accessible name is 'List: Inbox'; requests only to the app | Hidden labels, outline: none, small targets, a toggle named only by its text, or assets loaded from elsewhere | G_BROWSER |
| R5, A6 | Every page and state the journeys reach, menu and dialog open, under the server's real CSP | no CSP violation, no uncaught script error, no <style> element | A Radix Dialog, Sheet or Popover (scroll lock injects <style>), an inline script, or a crash | G_BROWSER |
| R5 | Phone at 320x740: add, complete, filter (aria-pressed), add, choose, rename and delete lists (cancel first), Escape | each visible effect, no horizontal scroll | A layout that only fits 375px, or a broken journey | G_BROWSER |
| R5 | Phone: an empty title | #new-todo aria-invalid with aria-describedby pointing at 'Type a todo first.', the same in the status region, nothing sent; typing clears it | A disabled Add with no message, or an error shown in colour only | G_BROWSER |
| R5 | Phone: Add double-clicked and Enter pressed while the POST is held | one POST, one todo | A double submit (no busy state on Add) | G_BROWSER |
| R5 | Phone: Add while the network fails; Enter in New list; Add list; Inbox current; a 40-character name | the draft kept, 'not saved' announced and one POST only; the list added; the menu, the current list and focus in an empty #new-list stay; no Rename list; no horizontal scroll | A draft cleared or retried on failure, Add list that switches lists, or a long name that overflows | G_BROWSER |
| R5 | Phone: Rename list, then Escape; Rename list, a new name, Enter or Save | 'List name' field focused, prefilled and selected; Escape sends nothing and returns focus to Rename list; Enter or Save renames | A rename that saves on Escape, opens unselected or loses focus | G_BROWSER |
| R5 | Phone and laptop: Delete list, from the mouse and from the keyboard | a native modal dialog (dialog:modal, alertdialog) naming the list and its count, focus on Cancel, Tab and Shift+Tab move between its two buttons; Escape or Cancel sends nothing and returns focus to Delete list; accept deletes and makes Inbox current | window.confirm, a div that is not modal, focus left behind the dialog, or Cancel that deletes | G_BROWSER |
| R5 | Widths 719 and 720 | the toggle below 720px, the sidebar from 720px | A breakpoint other than design.md's 720px | G_BROWSER |
| R5 | Laptop at 1280x800: choose a list in the sidebar, reload, add and complete a todo there; open /lists/99999 | each visible effect; the URL is /lists/{id} and a reload keeps the list; 'not found' for an unknown id | A sidebar that cannot switch lists, a current list kept only in memory, or a blank page for an unknown id | G_BROWSER |
| R5 | Laptop: Active and Done filters, reopen and delete a todo, rename the list, delete it (cancel, then accept) | each visible effect and the server's state; no dialog for a todo delete; focus back on Rename list after a save | Laptop styles that hide filters or list actions, or a save shown but not sent | G_BROWSER |
| R5, A6 | Add a todo titled <img src=x onerror="window.__xss=1"> and a list named <b>Bold</b> | both shown as text; window.__xss stays undefined | Rendering with dangerouslySetInnerHTML | G_BROWSER |
| R5, A6 | Rename a list to <img src=x onerror=window.__xss=2> and choose it | text in the picker, toggle, h1 and status; no element parsed from it | One surface built from markup | G_BROWSER |
| R7, C1, R5 | While the delete dialog is open, another device adds a todo; accept | the DELETE is sent and gets 409; 'another device' announced; the list stays; the next dialog shows 2 todos | A UI that sends no guard, ignores the 409, or quietly gives up | G_BROWSER |
| R5, C1 | Open the delete dialog under the Active filter, with the list's one todo done | the dialog says 1 todo | A count of the visible rows | G_BROWSER |
| R7, C2 | Another device deletes the current list; type a title and press Add | Inbox becomes current, the title is still in the field, 'another device' announced, no todo posted | A UI that loses the draft or posts it to another list | G_BROWSER |
| R7, C4 | Another device deletes a todo; click its checkbox | the todo disappears and 'another device' is announced | A UI that ignores a 404 and keeps a dead todo | G_BROWSER |
| R7, C4 | Another device deletes a todo and adds another; click the first one's Delete | it disappears, 'another device' is announced and the new todo shows | A 404 on Delete taken as success, or a recovery that removes the row without reloading | G_BROWSER |
| R7, C7 | Hold Inbox's todo reply, switch to another list, then release it | only the current list's todos show | A UI that renders whichever reply arrives last | G_BROWSER |
| C7 | Hold the Active reply, choose Done, then release it (a UI that filters locally sends none: the gate says so) | only done todos show; Done stays pressed | A UI that renders whichever filter reply arrives last | G_BROWSER |
| C9 | Another device deletes the current list; then Rename list, or Delete list | Inbox becomes current; 'another device' announced; the typed rename kept | A UI that ignores a 404 on list actions | G_BROWSER |
| C9 | Another device creates "Garage"; this device adds a list named "garage" | 'already' announced; the name stays in #new-list | A UI that drops a 409 or the typed name | G_BROWSER |
| C9 | Another device deletes a list still in the picker; choose it. Another device deletes the current list; tick its todo | Inbox current, 'another device' announced, Inbox's todos show | A UI that ignores a 404 when choosing a list, or on a todo in a deleted list | G_BROWSER |
| C9 | Rename to a name another device just took | 'already' announced; the typed name stays in #rename-list | A rename that drops the typed text | G_BROWSER |
| R8 | Every source file under src/ and index.html, outside src/styles/theme.css | no raw colour or px | A hex, rgb() or [13px] value in a component or page | DESIGN_TOKENS |
| R8 | Every component and state in components.json, as Storybook stories at 375 and 1280 px, light and dark | a story for each; each renders with no axe violation | A component built only inside a page, a state with no story, or a dark theme Storybook never shows | DESIGN_STORIES |
| R8 | The nine screens (page stories Screens/<name>) at 375 and 1280 px, light and dark | no axe violation; under reduced motion only motion.json's fallbacks; within 5% of the mock; none of anti-patterns.md's machine rules | An unlabelled control, motion that ignores reduced motion, a page that departs from its mock, or the stock shadcn look | DESIGN_A11Y, DESIGN_MOTION, DESIGN_FIDELITY, DESIGN_ANTIPATTERNS |
| R9 | The project's commands: theme check, types, lint, format, unit tests, build, Storybook build, end-to-end | each exits 0 | A change that passes review but breaks the project's own gates | APP_THEME, APP_TYPES, APP_LINT, APP_FORMAT, APP_TEST, APP_BUILD, APP_STORYBOOK, APP_E2E |
| R9, A14 | The Go module in server/: gofmt, go vet, staticcheck, golangci-lint, govulncheck against the fetched database, go test -race | each clean | Unformatted code, a vet or lint finding, a reachable known vulnerability, or a race | GO_FMT, GO_VET, GO_STATICCHECK, GO_LINT, GO_VULN, GO_TEST |
| R3 | --db on a Python-era database, another SQLite file and a text file; then a missing and an empty file | non-zero exit, no READY, the file named and unchanged for the first three; the last two start and serve (G_API) | adopting any file with CREATE TABLE IF NOT EXISTS, or failing on an empty file |
| R3 | The server run from server/ with no --static beside a dist/ folder | GET / and /lists/1 serve dist/index.html (G_API) | a wrong --static default |
| C8 | A second server on a database a running server holds | the second exits non-zero, no READY; the first still serves and writes (G_API) | no lock, or a lock that does not exclude another process |
| R3 | --db on another tool's goose database and on one with a newer goose version | refused, file unchanged (G_API) | accepting any goose table |
| R5 | Source uses an API that needs a secure context | G_BROWSER and APP_LINT fail | an app that breaks on the phone's plain-http address |
| R5, C6 | Each write held in flight and repeated (tick, Add list, Save, the dialog's Delete) | one request each; no false 'another device' (G_BROWSER) | a busy state on Add only |
| R5 | Add and a rename answered with 500 | 'Not saved', text kept, sent once, never 'another device' (G_BROWSER) | a 5xx treated as a conflict or retried |
| C1 | Another device adds a todo while the delete dialog is open; focus, visibility and online events fire | the dialog keeps its count; DELETE gets 409 (G_BROWSER) | a rev read from a cache refetched on focus |
| R3 | --db on another goose app's database with versions 0, 1, 2 and no identity mark | refused, unchanged; the app's file has application_id 0x50544F44 (G_API) | trusting look-alike goose versions |
| R5 | After a save, a refused stale delete and a 500, 6 s with no input | #status still shows each message (G_BROWSER) | a toast that fades |
| R2, R5 | A tick and a todo Delete with no reply, then a 500 | server's state shown, row stays, 'Not saved', one request each (G_BROWSER) | an optimistic update never rolled back |
