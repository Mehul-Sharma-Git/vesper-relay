---
title: Backend security baseline (checklist)
tags: [security, go, http, checklist, baseline]
last_checked: 2026-12-05
sources: [https://pkg.go.dev/net/http, https://go.dev/doc/go1.25, https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html, https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html, https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html, https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html, https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Sec-Fetch-Site, https://developer.mozilla.org/en-US/docs/Web/HTTP/Cookies, https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS]
licence: Our own words; no third-party text quoted
---
# Backend security baseline

The checklist every backend job meets. The backend engineer works through it before handing
off, and the reviewer of a backend job checks the candidate against every item (Vesper puts the
item list in the review prompt). At skip depth it is lighter: check the items the changed code
reaches, never none. At focused and full depth the whole service meets every item.

Each item says what to look for in the code, the repro that proves it is missing (a blocker
needs one), and the fix. The examples are Go; the rules hold in any language.

## SB-01 Server timeouts

Look for: `http.ListenAndServe` or an `http.Server` without `ReadHeaderTimeout`, `ReadTimeout`,
`WriteTimeout` and `IdleTimeout`. Without them a client that sends its headers one byte a
minute holds a connection for ever, and a few hundred such clients exhaust the service.

Repro: open a connection and send a partial request line slowly (`slowloris`, or a socket that
writes one header byte every 10 s); the server keeps it open past any sane limit.

Fix: an `http.Server` with all four timeouts (for example 5 s, 10 s, 15 s, 60 s) and
`MaxHeaderBytes`; outgoing `http.Client`s get a `Timeout` too, and every database call takes the
request's context.

## SB-02 Request body size limit

Look for: a handler that reads `r.Body` (`json.NewDecoder(r.Body)`, `io.ReadAll(r.Body)`,
`r.ParseForm`, `r.ParseMultipartForm`) with no `http.MaxBytesReader` in front of it. Without a
limit one request can make the service read and hold as much as the client sends.

Repro: POST a body well over the expected size (for example 2 MiB of JSON to an endpoint whose
largest valid body is a few KB) and show it is read in full and answered with 2xx, 400 or 422
instead of 413.

Fix: `r.Body = http.MaxBytesReader(w, r.Body, limit)` before reading, with the limit the largest
valid body plus a margin, and answer 413 when the decode error is a `*http.MaxBytesError`. Uploads
get their own, larger limit and a type check.

## SB-03 Cross-site request forgery: Origin and Sec-Fetch-Site

Look for: state-changing handlers (POST, PUT, PATCH, DELETE) on a service that authenticates by
cookie, with no check of where the request came from. Another site can make the browser send the
request with the user's cookie.

Repro: send the state-changing request with `Origin: https://evil.example` (and
`Sec-Fetch-Site: cross-site`) and the session cookie; it succeeds.

Fix: refuse a state-changing request whose `Sec-Fetch-Site` is `cross-site` or `same-site` from
an origin not on the allow-list, and, when the header is absent, one whose `Origin` is neither
the service's own nor on the allow-list (Go 1.25+ ships `http.CrossOriginProtection`, which does
this). Never change state on GET. `SameSite` cookies (SB-04) are defence in depth, not the check.

## SB-04 Cookie flags

Look for: session or auth cookies set without `HttpOnly`, `Secure` and `SameSite`, with a broad
`Domain`, or with no expiry.

Repro: sign in and read the `Set-Cookie` header: a missing flag is the evidence; `document.cookie`
in the browser shows a session cookie that lacks `HttpOnly`.

Fix: `HttpOnly`, `Secure`, `SameSite=Lax` (or `Strict`), `Path=/`, a `MaxAge`, no `Domain` (or the
`__Host-` name prefix, which requires that); rotate the session ID at sign-in and clear it at
sign-out.

## SB-05 Password hashing

Look for: passwords stored in plain text, encrypted, or hashed with a fast hash (MD5, SHA-1,
SHA-256, even salted); a comparison with `==` instead of a constant-time compare.

Repro: create an account and read the stored value: anything other than a bcrypt or argon2id
string is the evidence.

Fix: argon2id (memory 19 MiB or more, 2 iterations, 1 thread as a floor) or bcrypt (cost 12 or
more), through `golang.org/x/crypto` once the spec approves it; compare with the library's verify
function; cap the password length the hash sees (bcrypt reads only 72 bytes).

## SB-06 Rate limiting

Look for: sign-in, sign-up, password reset, one-time codes and expensive endpoints with no limit
per client or per account.

Repro: send 100 failed sign-ins for one account in a few seconds; none is refused with 429.

Fix: a token bucket per client IP and per account (`golang.org/x/time/rate` when approved, or a
small mutex-guarded map with expiry); answer 429 with `Retry-After`; take the client IP from the
proxy header only when the proxy is trusted and named in the config.

## SB-07 Security headers

Look for: responses without `Content-Security-Policy`, `X-Content-Type-Options: nosniff`,
`Referrer-Policy` and a frame policy; JSON served with a text or HTML content type.

Repro: `curl -i` any endpoint and list the missing headers.

Fix: one middleware that sets, on every response: `Content-Security-Policy: default-src 'none';
frame-ancestors 'none'` for an API (the site's own policy for HTML), `X-Content-Type-Options:
nosniff`, `Referrer-Policy: no-referrer` (or `strict-origin-when-cross-origin`),
`Cache-Control: no-store` on personal data, and `Strict-Transport-Security` once served over HTTPS
only.

## SB-08 CORS allow-list

Look for: `Access-Control-Allow-Origin: *` on an API that uses cookies or tokens, or the request's
`Origin` echoed back as allowed whatever it is, especially with `Access-Control-Allow-Credentials:
true`.

Repro: send a request with `Origin: https://evil.example`; the response allows it.

Fix: a CORS allow-list of the named origins from the config (the frontend's), the exact origin
echoed only when it is on the list, `Vary: Origin`, and no CORS at all when the app and the API
share an origin.

## SB-09 Secrets from the environment only

Look for: keys, passwords, tokens or connection strings in the source, in committed config files,
in test fixtures that mirror production, in logs, or sent to the client.

Repro: grep the tree for the secret's name or a value shape (`sk_`, `-----BEGIN`, `postgres://`
with a password); or trigger the log line and show the value in it.

Fix: read secrets from the environment at start (`os.LookupEnv`), fail at once when a required
one is missing, never log them or the config struct that holds them, and keep an example file
with placeholder values only.

## SB-10 No detailed errors to clients

Look for: error responses that carry `err.Error()`, SQL or driver messages, file paths, stack
traces or the internal type of the failure; a panic that reaches the client as a 500 with its
message.

Repro: send input that makes the database or parser fail (a malformed ID, a duplicate key) and
show the internal message in the response.

Fix: the public error shape from api-standards.md (a stable code, a safe message and the request
ID), the detail logged server side with the same request ID, and a recover middleware that
answers 500 with that shape.
