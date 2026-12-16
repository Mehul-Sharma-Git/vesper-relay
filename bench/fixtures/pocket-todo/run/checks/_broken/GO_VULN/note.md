# GO_VULN broken variant

Promise it breaks: No known vulnerability reaches the code (R9; A14).

Change: files/server/ requires golang.org/x/text v0.3.6, vendored as a minimal stand-in of package language (so no download and no go.sum are needed), and main calls language.Parse, which GO-2021-0113 names (fixed in v0.3.7). build setup skips `go mod download` when server/vendor exists.

Evidence: [verified] mechanism: with a local database holding one OSV entry shaped like GO-2021-0113, the GO_VULN command exits 3 and traces main -> language.Parse; with the call removed it exits 0. The other five Go gates exit 0 on this copy. [assumed] that the real vuln.go.dev entry GO-2021-0113 lists language.Parse for x/text < 0.3.7 (from memory; no network here).
