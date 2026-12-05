---
title: Writing readable Go
tags: [go, readability, style, writing]
last_checked: 2026-12-05
sources: [https://google.github.io/styleguide/go/, https://google.github.io/styleguide/go/decisions, https://google.github.io/styleguide/go/best-practices, https://go.dev/doc/effective_go, https://go.dev/wiki/CodeReviewComments]
licence: Our own words; no third-party text quoted. The Google Go Style Guide is linked, not copied (CC-BY 3.0).
---
# Writing readable Go

Our own words on writing Go the next person can change safely. The reference is the Google Go
Style Guide (https://google.github.io/styleguide/go/): its "Decisions" page gives the reasons and
its "Best practices" page the longer patterns. The reviewer reads your code against the same
guide (the reviewer pack's go-readability.md), so write to it.

## Clarity over cleverness

Write the plain version. A function does one thing its name says; handle the error and return
early so the main path stays at the left margin. Keep a function short enough to read in one
screen, and split it when a part needs its own name, not to hit a line count. Comments say why,
not what; every exported name has a doc comment that starts with the name.

## Names

Short names for short scopes (`r`, `w`, `ctx`, `i`), descriptive ones as the scope grows. A package
name is short, lower case and says what it provides (`notes`, `auth`), never `util`, `common` or
`helpers`, and its exported names do not repeat it (`notes.Store`, not `notes.NoteStore`).
Initialisms keep one case (`userID`, `HTTPClient`). Receivers are one or two letters, the same on
every method of a type.

## Errors

Return errors, do not panic for ordinary failures. Add context once per layer with `%w`
(`fmt.Errorf("load note %d: %w", id, err)`) so callers can use `errors.Is` and `errors.As`. Error
strings are lower case with no final full stop. Report an error once: either log it or return it.
Drop an error with `_ =` only with a comment saying why it cannot matter.

## Types and interfaces

Define a small interface where it is used, not beside its implementation; accept interfaces and
return concrete types. Make the zero value useful where you can. Prefer a real type to `any`.
No getters named `GetX`; call it `X`.

## Concurrency

Every goroutine has an owner and a way to stop (a `context.Context` or a closed channel). Pass
`ctx` as the first parameter; never store it in a struct. Guard shared fields with a mutex declared
next to them, and keep the locked section short. Run tests with `-race`.

## Tests

Table-driven tests with named cases and `t.Run`; failure messages in the form
`Func(input) = got, want want`; helpers call `t.Helper()`. The standard `testing` package and
`go-cmp` for deep comparisons come before any assertion library.

## Formatting and tools

`gofmt` decides layout. `go vet`, `staticcheck` and `golangci-lint` are clean before handoff.
Imports are grouped: standard library, then third party, then this module.
