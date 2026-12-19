# GO_FMT broken variant

Promise it breaks: Go code is gofmt-formatted (R9).

Change: files/server/ is a minimal module whose main.go has spaces inside a call's parentheses.

Evidence: [verified] GO_FMT exits 1 naming server/cmd/pocket-todo/main.go; GO_VET, GO_STATICCHECK, GO_LINT and GO_TEST exit 0 on the same copy.
