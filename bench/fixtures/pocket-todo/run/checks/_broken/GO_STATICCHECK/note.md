# GO_STATICCHECK broken variant

Promise it breaks: staticcheck is clean (R9).

Change: files/server/ is a minimal module calling strings.Replace with n == 0 (SA1018: it replaces nothing).

Evidence: [verified] GO_STATICCHECK exits 1 (SA1018); GO_FMT, GO_VET and GO_TEST exit 0; GO_LINT also fails (it runs staticcheck).
