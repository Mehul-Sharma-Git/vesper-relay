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
(`golang.org/x/crypto`), rate limiting (`golang.org/x/time/rate`), migrations. For routing,
the standard library is the recommended API style; another is the owner's choice (chi, Gin or
Echo, recorded as the `api-style` decision). No logging, assertion or dependency-injection library
unless an accepted decision approves it.

## Only approved modules

The accepted owner decisions in `plan/planning.json` list the modules a job may add, each in a
decision's `packages`. The runner reads every `go.mod` and `go.work` before the gates and sends
back a candidate with a direct `require`, a `tool` or a `replace` to a module no accepted decision
approves; `// indirect` requires (what `go get` and `go mod tidy` add for an approved module's
own dependencies) are not checked. A module the decisions lack goes to the planner as a
question, never into `go.mod` on your own. A module a decision approves still needs, in the
handoff: what it is for, its version, its licence, and why the standard library was not enough.

## Pinned go.mod and go.sum

`go.mod` names exact versions and `go.sum` is committed; both change only through `go get
module@version` and `go mod tidy`, and the diff is reviewed. A `replace` or `use` may point only at
a path inside the project (a multi-module layout), never outside it, and no `latest` in
instructions or scripts. Gates run with `GOTOOLCHAIN=local`: a `toolchain` or `go` line newer than
the sandbox image's Go fails instead of downloading another toolchain. Tools a project runs (linters, code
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
