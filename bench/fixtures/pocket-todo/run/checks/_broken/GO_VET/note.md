# GO_VET broken variant

Promise it breaks: go vet is clean (R9).

Change: files/server/ is a minimal module calling fmt.Printf("%d todos\n", "three").

Evidence: [verified] GO_VET exits 1 (`format %d has arg "three" of wrong type string`). The same mistake also fails staticcheck, lint and test, which run vet's checks too.
