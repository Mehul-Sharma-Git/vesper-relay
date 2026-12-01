`/work/server.py` is written, and every behaviour I tried worked. The G_API gate in `.vesper-gates/api.py` is only a stub that checks `server.py` exists and parses, so it says nothing about behaviour. The checks below are my own.

**Commands run**
- `python3 -I -B .vesper-gates/api.py /tmp/candidate` printed "server.py present and parses". [verified]
- I started the server with `--port 0` and exercised it with my own scripts (`/tmp/t/test.py` plus a second script). The first run exposed a bug, a missing handler class in `Server.__init__`. I fixed it and everything below ran after the fix.
- No project unit tests exist in the workspace, so I ran none. [verified: only `.vesper-gates/` and `server.py` are present]

**What I saw**
- **READY line:** the server printed `READY http://127.0.0.1:43533` on startup. [verified]
- **Inbox and lists:**
  - Inbox exists on first start.
  - `WORK` and `inbox` are refused as duplicates with 409.
  - Renaming `Work` to `WORK` works.
  - Deleting Inbox returns 400.
  [verified]
- **Todos:**
  - Adding, completing and filtering by status work.
  - The title is trimmed.
  - `listId: true`, a JSON array body and `null` body each return 400.
  - An unknown list returns 404.
  - Deleting an already deleted todo returns 404.
  [verified]
- **`rev` guard:**
  - A stale delete returns 409, and a missing `rev` returns 400.
  - Deleting with the current `rev` returns 204, and a later `GET /api/todos?list=2` returns 404.
  [verified]
- **Concurrent adds:** 20 parallel adds all returned 201, and Inbox then showed `total` 20 and `rev` 21. [verified]
- **Ids never reused:** a list created after the delete got id 3, not 2. [verified]
- **Browser safety:**
  - These Host values return 403: `localhost.`, `127.0.0.1.evil.example`, `a@127.0.0.1`, `127.0.0.1:x` and an empty Host.
  - `localhost:80` and `[::1]` return 200.
  - An Origin of `http://localhost:PORT` against Host `127.0.0.1:PORT` returns 403.
  - A write with `Content-Type: text/plain` returns 415.
  - A 70,000-byte body returns 413.
  - Every response I printed carried the CSP and `X-Frame-Options` headers and no CORS header.
  [verified]
- **Static files:**
  - `/server.py` and `/../server.py` return 404.
  - `/` returned 404 and `/styles.css` returned 404 because `index.html` and `styles.css` don't exist yet.
  - `/app.js` returned 200 with `text/javascript` when I created a dummy file next to the server.
  [verified]
- **Persistence:** after a restart on the same database file, the list data was still there. [verified]
- **File mode:** the database file was `-rw-------`. [verified]

**Not checked**
- I didn't test IPv6 binding or `--host 0.0.0.0`. [assumed]
- I didn't test two truly simultaneous deletes with competing `rev` values. [inferred: `BEGIN IMMEDIATE` should serialise them]
- HEAD and OPTIONS requests run through the same checks but I didn't run them. [assumed]
- I didn't check that the journal files are owner-only. [inferred: `umask(0o077)` is set before the database is opened]

**Choices to review**
- `Cache-Control: no-store` is an extra header the contract doesn't list.
- The server uses HTTP/1.0, so each connection handles one request.
- Methods with no route return 405 with the security headers.
- A busy database returns a generic 503, and any other failure returns a generic 500.
