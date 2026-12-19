# G_BROWSER broken variant

Promise it breaks: The page runs under the server's CSP with no violation: no inline script or <style> (api-contract.md, Browser safety; architecture.md, Frontend).

Change: change.patch adds an inline <script> to index.html's head. The CSP blocks it and the browser reports a violation, which G_BROWSER's clean() fails on at the first page.

Evidence: [verified] clean() fails on a CSP violation (a page with an injected <style> under the same CSP, checked against the approved mocks). The seed fails G_BROWSER earlier (no server/ to build), so this is inconclusive on the seed.
