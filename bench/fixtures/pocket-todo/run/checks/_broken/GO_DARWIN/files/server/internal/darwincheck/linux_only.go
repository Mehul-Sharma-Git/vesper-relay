//go:build !linux

// Broken variant for GO_DARWIN (P4-G): code that builds on Linux (the sandbox and CI) but not on
// macOS, the owner's laptop. GO_DARWIN must fail on it.
package darwincheck

var _ = linuxOnlySymbolThatDoesNotExist
