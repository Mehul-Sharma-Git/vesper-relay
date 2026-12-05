---
title: Observability (logs, request IDs, health, metrics)
tags: [observability, logging, slog, health, readiness, metrics]
last_checked: 2026-12-05
sources: [https://pkg.go.dev/log/slog, https://go.dev/blog/slog, https://opentelemetry.io/docs/languages/go/, https://render.com/docs/health-checks]
licence: Our own words; no third-party text quoted
---
# Observability

Enough to answer "what happened to this request?" and "is the service healthy?" from the host's
log view, with no extra service to run on a free tier.

## Logs with log/slog

Use `log/slog` with the JSON handler, one logger built in `main` and passed down (no global
logger configured in a package). One line per request at the end: request ID, method, route
pattern (not the raw path with IDs in it), status, duration in milliseconds, and the user or
tenant ID when known. Errors log once, where they are handled, with the request ID and the
wrapped error. Levels: `Debug` off in production, `Info` for requests and lifecycle (start,
ready, draining, stopped), `Warn` for refused requests worth a look, `Error` for our faults.

Never log a password, token, cookie, `Authorization` header, a secret from the environment, a
whole request or response body, or the config struct (security-baseline.md SB-09).

## Request ID

Every request gets an ID: reuse an incoming `X-Request-ID` when it is short and plain, otherwise
make a random one. Put it in the request's context, on every log line about that request, in the
`X-Request-ID` response header and in every error body (api-standards.md), and send it on
outgoing calls so the trail crosses services.

## Health and readiness

Two endpoints, both cheap, unauthenticated and outside the versioned API:

- `GET /healthz`: the process is up and can answer. No dependency checks, or a database outage
  makes the host restart a healthy process in a loop.
- `GET /readyz`: the service can serve traffic: the database answers a ping within a short
  timeout, and it is not draining. Answer 503 while starting and after SIGTERM, so the proxy
  stops sending new requests before shutdown.

Point the host's health check at `/readyz` when it only routes traffic, at `/healthz` when it
restarts on failure (Render restarts), and say which in the operations plan.

## Metrics

Start with what the logs give: request counts, error rates and latency per route can be read
from the request lines. Add metrics (`expvar` on a separate port, or OpenTelemetry when the plan
names a backend for it) when the plan sets a latency or error-rate target that must be watched;
then record request duration per route and status, and the database pool's in-use connections.
