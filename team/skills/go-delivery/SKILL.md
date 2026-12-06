---
name: go-delivery
description: Use when building or changing a Go service, handler, migration or module, the default backend stack.
---

# Go delivery

A Go HTTP service on the standard library: `net/http` with the method and
path patterns of `http.ServeMux`, `log/slog`, `encoding/json`,
`database/sql`. A module only when the approved spec lists it
(dependencies.md in the backend knowledge pack).

## Shape

| Path | Holds |
| --- | --- |
| `cmd/<name>/main.go` (or `main.go`) | Reads config from the environment, builds the server, runs it, shuts down on SIGTERM |
| `api/openapi.yaml` | The contract the frontend and QA generate from; changed first |
| `internal/<area>/` | Handlers, rules and storage, one package per area, named by what it does |
| `migrations/` | Numbered up and down SQL files (migrations.md) |

## The server

- Build an `http.Server` with `ReadHeaderTimeout`, `ReadTimeout`,
  `WriteTimeout`, `IdleTimeout` and `MaxHeaderBytes`; never the bare
  `http.ListenAndServe`, which has no timeouts.
- Wrap `r.Body` in `http.MaxBytesReader` in every handler that reads a
  body, before decoding, and answer 413 when it trips (`errors.As` finds
  a `*http.MaxBytesError` in the decode error). Decode JSON with
  `DisallowUnknownFields`, then validate every field.
- Check Origin and `Sec-Fetch-Site` on every state-changing request
  (Go 1.25+ has `http.CrossOriginProtection`), send the security headers,
  and allow CORS only for the named origins in the config.
- On SIGTERM (`signal.NotifyContext`), mark the service not ready, then
  `srv.Shutdown` with a deadline so requests in flight finish.
- Give every request an ID (reuse a sane incoming `X-Request-ID`, else make
  one), put it in the context, in every `slog` line about the request and
  in every error response.
- Pass `ctx` first, and use it for every database call and outgoing
  request (`http.NewRequestWithContext`, `QueryContext`) so a cancelled
  request stops its work. Give outgoing clients a timeout.

## Tests

Table-driven, one `t.Run` per named case, with `httptest.NewRecorder` or
`httptest.NewServer`: the valid request, each rejection (bad input,
oversized body, foreign Origin, another principal's ID) and each conflict.
Failure messages say what was called, with what, what came back and what
was wanted. Test storage against the real engine (a temporary SQLite file,
or Postgres in the sandbox), never a mock of the database. Run
`go test -race ./...`.

## Quality gates

QA is offered these as command gates; run all of them before handing off,
and report each command with its result:

| Gate | Command | Passes when |
| --- | --- | --- |
| GO_FMT | `gofmt -l .` | it prints nothing |
| GO_VET | `go vet ./...` | it exits 0 |
| GO_STATICCHECK | `staticcheck ./...` | it exits 0 |
| GO_LINT | `golangci-lint run` | it exits 0 (the project's `.golangci.yml`, if any) |
| GO_VULN | `govulncheck ./...` (the gate, with no network, reads the database build setup fetched: `govulncheck -db "file://$PWD/.vulndb" ./...`) | no known vulnerability reaches the code |
| GO_TEST | `go test -race ./...` | every test passes with the race detector |

Fix what a gate reports; do not silence it. A `//nolint` or
`//lint:ignore` needs a comment saying why, and the reviewer judges it.

Report the routes and their spec entries, the baseline items the change
touches (security-baseline.md, by ID), the commands and results, and any
module added with its approval.
