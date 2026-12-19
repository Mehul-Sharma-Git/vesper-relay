# GO_DARWIN broken variant

Promise it breaks: the server builds for the owner's Mac (macOS, arm64), not only for Linux.

Change: adds a package to server/ that compiles on Linux and fails on any other GOOS (an undefined name behind `//go:build !linux`). Written by the planner during P4-G after the second critique; against the seed (no server/ yet) the base fails too, so expect inconclusive until a known-good build exists.
