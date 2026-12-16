# G_API broken variant

Promise it breaks: Writes another website sends are refused: Origin must equal http:// + Host exactly (R6, A2).

Change: files/server/ is a stand-in Pocket Todo server on Go's standard library (data in memory, mirrored to the SQLite file through python3; no modules). It passed G_API in full before one change: the Origin check compares by prefix, so Origin http://HOST.evil.example is let through.

Evidence: [verified] G_API fails on this copy: `AssertionError: POST /api/lists 'http://127.0.0.1:PORT.evil.example'`. With only that line restored (exact match), the same copy passes G_API in full. The seed fails G_API (no server/), so prove-checks reports this check inconclusive on the seed, as qa-handoff.md item 4 expects.
