# GO_TEST broken variant

Promise it breaks: Go tests pass under the race detector (R9; C10).

Change: files/server/ is a minimal module whose addAll increments a shared counter from two goroutines without a lock, and a test of it that passes without -race.

Evidence: [verified] `go -C server test ./...` passes; GO_TEST (`-race`) fails with WARNING: DATA RACE. GO_FMT, GO_VET, GO_STATICCHECK and GO_LINT exit 0.
