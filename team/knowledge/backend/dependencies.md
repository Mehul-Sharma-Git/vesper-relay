---
title: Go dependencies
tags: [go, dependencies, modules, govulncheck, licence, supply-chain]
last_checked: 2026-12-05
sources: [https://go.dev/ref/mod, https://go.dev/doc/security/vuln/, https://pkg.go.dev/golang.org/x/vuln/cmd/govulncheck, https://go.dev/doc/modules/managing-dependencies, https://opensource.org/licenses]
licence: Our own words; no third-party text quoted
---
# Go dependencies

Every module is code someone else can change under you. Add one only when it earns that.

## Standard library first

The standard library covers HTTP routing (`http.ServeMux` method and path patterns), JSON,
structured logging (`log/slog`), SQL (`database/sql`), crypto primitives, templates and tests.
Reach for a module only for what it does not do well: a database driver, password hashing
(`golang.org/x/crypto`), rate limiting (`golang.org/x/time/rate`), migrations. No web framework,
router, logging, assertion or dependency-injection library unless the plan's architecture names it
and says why.

## Only approved modules

The approved spec (the plan's architecture and decisions) lists the modules a job may add. A
module it lacks goes to the planner as a question, never into `go.mod` on your own. A module the
spec approves still needs, in the handoff: what it is for, its version, its licence, and why the
standard library was not enough.

## Pinned go.mod and go.sum

`go.mod` names exact versions and `go.sum` is committed; both change only through `go get
module@version` and `go mod tidy`, and the diff is reviewed. No `replace` directives pointing at
local paths, and no `latest` in instructions or scripts. Tools a project runs (linters, code
generators, mutation testing) are pinned too, with `tool` directives in `go.mod` (Go 1.24+) or an
exact `@version` in the setup step.

## govulncheck

`govulncheck ./...` reports known vulnerabilities in the modules and the Go version the code
actually calls into, from the Go vulnerability database. It is one of QA's Go gates. Fix a finding
by upgrading the module (or the Go toolchain) to the fixed version; when no fix exists, the finding
goes to the owner as a risk to decide, with the vulnerable call path from the report.

## Licence check

Only permissive licences (MIT, BSD-2-Clause, BSD-3-Clause, Apache-2.0, ISC) without asking. Any
other licence, a module with no licence, or a change of licence in an upgrade goes to the owner.
Check every module in the build list, not only the direct ones (`go list -m all` and each
module's licence file, or `go-licenses` when the plan approves it).

## Upgrades

Upgrade on purpose, one module at a time, with the tests and gates run after each; read the
release notes for a major version. Remove a module the code no longer uses (`go mod tidy`).
