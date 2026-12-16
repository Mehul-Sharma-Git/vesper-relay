# GO_LINT broken variant

Promise it breaks: golangci-lint is clean (R9).

Change: files/server/ is a minimal module that ignores the error from os.Remove.

Evidence: [verified] GO_LINT exits 1 (errcheck: 1); GO_FMT, GO_VET, GO_STATICCHECK and GO_TEST exit 0.
