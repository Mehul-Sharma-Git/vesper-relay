# API

A Go HTTP service on the standard library, started from Vesper's `go-api` seed.

| Path | Holds |
| --- | --- |
| `cmd/api/main.go` | Reads `PORT`, builds the server with timeouts, serves, and shuts down on SIGTERM |
| `internal/server/` | Routes, request IDs, request logs (`slog`), security headers, the cross-origin check |
| `api/openapi.yaml` | The contract; change it first |
| `migrations/` | Numbered up and down SQL files |

`GET /healthz` answers while the process runs; `GET /readyz` answers 200 only while the server
takes traffic (it turns 503 when shutdown begins).

## Checks

`make setup` downloads the modules and the Go vulnerability database (the only step that needs
the network), then `make check` runs every quality gate: `fmt`, `vet`, `staticcheck`, `lint`,
`vuln` and `test` (`go test -race`). Each target is one of Vesper's command gates, word for
word, and `.github/workflows/ci.yml` runs the same commands.

Run it with `go run ./cmd/api`.
