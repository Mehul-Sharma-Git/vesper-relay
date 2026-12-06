# Every target runs one of Vesper's Go quality gates word for word (GO_GATES in Vesper's
# builder/qa.py); CI runs the same commands. `make setup` is the build step: it downloads the
# modules and the Go vulnerability database that `make vuln` reads offline.
.PHONY: setup check fmt vet staticcheck lint vuln test

check: fmt vet staticcheck lint vuln test

setup:
	go mod download
	sh -c 'rm -rf .vulndb && mkdir .vulndb && curl -fsSL --retry 3 https://vuln.go.dev/vulndb.zip -o .vulndb/vulndb.zip && python3 -m zipfile -e .vulndb/vulndb.zip .vulndb && rm .vulndb/vulndb.zip'

# GO_FMT: gofmt -l . prints nothing
fmt:
	sh -c 'unformatted=$$(gofmt -l .) || exit 1; [ -z "$$unformatted" ] && exit 0; printf "gofmt would change:\n%s\n" "$$unformatted"; exit 1'

# GO_VET: go vet is clean
vet:
	go vet ./...

# GO_STATICCHECK: staticcheck is clean
staticcheck:
	staticcheck ./...

# GO_LINT: golangci-lint is clean
lint:
	golangci-lint run

# GO_VULN: No known vulnerability reaches the code (the database build setup fetched)
vuln:
	sh -c 'govulncheck -db "file://$$PWD/.vulndb" ./...'

# GO_TEST: Every Go test passes with the race detector
test:
	go test -race ./...
