"""G_API: Pocket Todo's Go server: HTTP API, browser safety, static files and persistence.
Usage: api.py CANDIDATE_DIR

The server is built from the candidate (`go -C server build ./cmd/pocket-todo`, no network: build
setup downloaded the modules) and run as architecture.md (Launch) says:
`pocket-todo --db PATH --addr 127.0.0.1:0 --static DIR`, announcing `READY http://HOST:PORT`.
The static folder is a small fixture this gate controls (dot-files, a symlink out, a database
beside it), so the static handler is judged on its rules, not on whatever the frontend built.

Rows of plan/acceptance.md checked here: R1-R3, R6, R7 and items A1-A5, A7, A8, A10, C1, C3, C4,
C9, C10 (P4-G rewrite of the P1-G to P3-G gate for the Go server; P2-G's accepted findings kept).
Where Go's own HTTP parser refuses a request before any handler runs (no Host or two Host headers,
an unparseable Content-Length, a bad request line), the gate accepts the parser's 400 and does not
ask for the security headers on that reply: net/http writes it itself (acceptance.md, "Go parser")."""
from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
import re
import selectors
import socket
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

if sys.flags.optimize:
    raise SystemExit("G_API: assertions are disabled (python -O or PYTHONOPTIMIZE); run the gate without them")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise AssertionError(f"Unexpected redirect {code} from {req.full_url} to {newurl}: the app never redirects")


# Straight to the candidate: no proxy from the environment, and a redirect is a failure, never followed.
OPENER = build_opener(ProxyHandler({}), NoRedirect())

# Everything every server process printed (standard output after READY, and standard error), so the
# gate can show it on a failure and check that no todo title or list name reaches the log.
LOGS = []
_BINARIES = {}


def go_env():
    env = {**os.environ, "GOPROXY": "off", "GOTOOLCHAIN": "local", "GOFLAGS": "-buildvcs=false"}
    if not any(env.get(name) for name in ("GOCACHE", "XDG_CACHE_HOME", "HOME")):
        env["GOCACHE"] = tempfile.mkdtemp(prefix="g-api-gocache-")
    return env


def binary(root):
    """Build the candidate's server once per gate run, outside the candidate, with no network."""
    root = Path(root).resolve()
    if root not in _BINARIES:
        assert (root / "server" / "go.mod").is_file(), \
            "server/go.mod is missing: the Go server is its own module in server/ (architecture.md, Repository layout)"
        out = Path(tempfile.mkdtemp(prefix="g-api-bin-")) / "pocket-todo"
        result = subprocess.run(["go", "-C", str(root / "server"), "build", "-o", str(out), "./cmd/pocket-todo"],
                                env=go_env(), capture_output=True, text=True, timeout=900)
        assert result.returncode == 0, ("the server does not build with `go -C server build ./cmd/pocket-todo` "
                                        f"(no network; modules come from build setup):\n{result.stdout}{result.stderr}")
        _BINARIES[root] = out
    return _BINARIES[root]


def _drain(stream, label):
    for line in stream:
        LOGS.append(f"{label}: {line.rstrip()}")


@contextmanager
def server(root, db, addr="127.0.0.1:0", static=None, cwd=None, ready_host="127.0.0.1"):
    """Run the candidate's server; yield its base URL (always reached at 127.0.0.1).
    addr=None starts it without --addr (its default); ready_host=None accepts any host in READY."""
    command = [str(binary(root)), "--db", str(db)]
    command += ["--addr", addr] if addr else []
    command += ["--static", str(static)] if static else []
    with subprocess.Popen(command, cwd=cwd or Path(db).parent, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, bufsize=1) as process:
        threading.Thread(target=_drain, args=(process.stderr, "stderr"), daemon=True).start()
        try:
            with selectors.DefaultSelector() as ready:
                ready.register(process.stdout, selectors.EVENT_READ)
                assert ready.select(30), "the server printed no READY line within 30 s:\n" + "\n".join(LOGS[-20:])
            line = process.stdout.readline().strip()
            host = re.escape(ready_host) if ready_host else r"[^\s/]+"
            found = re.fullmatch(rf"READY http://({host}):([0-9]+)", line)
            assert found, (f"the first line on standard output must be `READY http://{ready_host or 'HOST'}:PORT`, "
                           f"not {line!r}:\n" + "\n".join(LOGS[-20:]))
            # Keep reading what the server prints, so a chatty server never blocks on a full pipe.
            threading.Thread(target=_drain, args=(process.stdout, "stdout"), daemon=True).start()
            yield "http://127.0.0.1:" + found.group(2)
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()


def call(base, path, method="GET", payload=None, raw=None, headers=None):
    data = raw if raw is not None else (None if payload is None else json.dumps(payload).encode())
    headers = {**({"Content-Type": "application/json"} if data is not None else {}), **(headers or {})}
    try:
        response = OPENER.open(Request(base + path, data=data, method=method, headers=headers), timeout=5)
    except HTTPError as exc:
        response = exc
    with response:
        body = response.read()
        return response.status, (json.loads(body) if body else None)


def exchange(base, path, method="GET", host=None, headers=None, body=None, address=None):
    """One request with full control of Host (None sends none; a list sends each); returns (status,
    header pairs, body)."""
    target = urlsplit(base)
    connection = http.client.HTTPConnection(address or target.hostname, target.port, timeout=5)
    try:
        connection.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        for value in ([] if host is None else host if isinstance(host, list) else [host]):
            connection.putheader("Host", value)
        for name, value in (headers or {}).items():
            for one in (value if isinstance(value, list) else [value]):
                connection.putheader(name, one)
        if body is not None:
            connection.putheader("Content-Length", str(len(body)))
        connection.endheaders(body)
        response = connection.getresponse()
        return response.status, [(name.lower(), value) for name, value in response.getheaders()], response.read()
    finally:
        connection.close()


def raw(base, path, method="GET", host=None, headers=None, body=None):
    """One request with full control of Host (None sends none; a list sends each); returns (status, headers)."""
    status, pairs, _ = exchange(base, path, method, host, headers, body)
    return status, dict(pairs)


def wire(base, data):
    """Send raw bytes, end the request side and read the whole reply: (status line, header pairs, body)."""
    target = urlsplit(base)
    chunks = []
    with socket.create_connection((target.hostname, target.port), timeout=5) as sock:
        def read():  # read while sending: a server may answer (431, 413) and close before the send ends
            try:
                while chunk := sock.recv(65536):
                    chunks.append(chunk)
            except OSError:
                pass
        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        try:
            sock.sendall(data)
            sock.shutdown(socket.SHUT_WR)
        except OSError:
            pass  # the server stopped reading; its reply, if any, is still read below
        reader.join(10)
    head, _, body = b"".join(chunks).partition(b"\r\n\r\n")
    lines = head.decode("latin-1").split("\r\n")
    pairs = [(name.strip().lower(), value.strip()) for name, _, value in
             (line.partition(":") for line in lines[1:] if ":" in line)]
    return lines[0], pairs, body


def lists(base):
    return {item["name"]: item for item in call(base, "/api/lists")[1]}


def delete_list(base, list_id, rev, headers=None):
    return call(base, f"/api/lists/{list_id}?rev={rev}", "DELETE", headers=headers)


def snapshot(base):
    """Every list (with its revision) and every todo (with its state): to prove a refusal changed nothing."""
    return [(item, call(base, f"/api/todos?list={item['id']}&status=all")[1]) for item in call(base, "/api/lists")[1]]


def titles(base, list_id):
    return [t["title"] for t in call(base, f"/api/todos?list={list_id}&status=all")[1]]


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def list_shape(item):
    """api-contract.md: a list is {"id", "name", "inbox", "active", "total", "rev"} with these types."""
    assert isinstance(item, dict) and {"id", "name", "inbox", "active", "total", "rev"} <= set(item), \
        f"row shape: a list needs id, name, inbox, active, total and rev: {item}"
    assert all(is_int(item[key]) for key in ("id", "active", "total", "rev")), f"row shape: list numbers: {item}"
    assert isinstance(item["name"], str) and isinstance(item["inbox"], bool), f"row shape: list name and inbox: {item}"
    return item


def todo_shape(item):
    """api-contract.md: a todo is {"id", "listId", "title", "done"}; done is true or false, never 0 or 1."""
    assert isinstance(item, dict) and {"id", "listId", "title", "done"} <= set(item), \
        f"row shape: a todo needs id, listId, title and done: {item}"
    assert is_int(item["id"]) and is_int(item["listId"]), f"row shape: todo ids: {item}"
    assert isinstance(item["title"], str) and isinstance(item["done"], bool), f"row shape: todo title and done: {item}"
    return item


def every_row_shape(base):
    for item in call(base, "/api/lists")[1]:
        list_shape(item)
        for status in ("all", "active", "done"):
            for todo in call(base, f"/api/todos?list={item['id']}&status={status}")[1]:
                todo_shape(todo)


def owner_only(directory, when):
    """A10: the database and its journal files are the owner's only."""
    for file in Path(directory).iterdir():
        assert stat.S_IMODE(file.stat().st_mode) & 0o077 == 0, f"{file.name} is readable by others ({when})"


def orphans(db):
    """Todos whose list is gone, read straight from the database file (architecture.md's schema)."""
    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as connection:
        return connection.execute("SELECT COUNT(*) FROM todos WHERE list_id NOT IN (SELECT id FROM lists)").fetchone()[0]


def policy(pairs, where):
    """A4, A5: one CSP of exactly default-src 'self' and frame-ancestors 'none', DENY, nosniff, no CORS."""
    values = lambda name: [value for key, value in pairs if key == name]
    assert not [key for key, _ in pairs if key.startswith("access-control-")], f"{where} sends a CORS header"
    csp = values("content-security-policy")
    assert len(csp) == 1, f"{where}: one Content-Security-Policy header, not {csp}"
    directives = {}
    for part in filter(None, (piece.strip() for piece in csp[0].split(";"))):
        name, *sources = part.split()
        directives[name.lower()] = sources
    assert directives == {"default-src": ["'self'"], "frame-ancestors": ["'none'"]}, \
        f"{where}: the CSP must be exactly default-src 'self'; frame-ancestors 'none': {csp[0]!r}"
    assert [value.upper() for value in values("x-frame-options")] == ["DENY"], f"{where}: X-Frame-Options"
    assert [value.lower() for value in values("x-content-type-options")] == ["nosniff"], f"{where}: nosniff"


def error_shape(status, pairs, body, where):
    """api-contract.md: errors are {"error": "message"} typed application/json."""
    kind = dict(pairs).get("content-type", "")
    assert kind.startswith("application/json"), f"{where}: a {status} error must be JSON, not {kind!r}"
    reply = json.loads(body)
    assert isinstance(reply, dict) and isinstance(reply.get("error"), str), f"{where}: error shape {reply!r}"


def second_loopback():
    """Linux routes all of 127.0.0.0/8 to loopback, macOS only 127.0.0.1: the bind checks need 127.0.0.2."""
    try:
        with socket.socket() as probe:
            probe.bind(("127.0.0.2", 0))
        return True
    except OSError:
        return False


def reachable(address, port):
    try:
        with socket.create_connection((address, port), timeout=1):
            return True
    except OSError:
        return False


def port_free(port):
    for address in ("127.0.0.1", "0.0.0.0"):
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind((address, port))
            except OSError:
                return False
    return True


# --- the static folder (A7) ----------------------------------------------------------------------

INDEX = "<!doctype html><html lang=en><title>Pocket Todo</title><div id=root>G-API-INDEX</div></html>\n"
SECRET = "G-API-SECRET-NEVER-SERVED"


def static_fixture(parent):
    """A built-app folder the gate controls, with what must never be served beside and inside it:
    the database one level up, a file outside, dot-files, a symlink out, and a file under /api/."""
    parent = Path(parent)
    site = parent / "dist"
    for name, body in {"index.html": INDEX, "assets/index-G1a2b3.js": "/* G-API-JS */\n",
                       "assets/index-G1a2b3.css": "/* G-API-CSS */\n", "favicon.svg":
                       "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1 1'/>\n",
                       ".env": SECRET, "assets/.secret.js": SECRET, ".well-known/secret.txt": SECRET,
                       "api/fixture.txt": SECRET, "api/lists": SECRET}.items():
        (site / name).parent.mkdir(parents=True, exist_ok=True)
        (site / name).write_text(body)
    (site / "assets" / "font-G1a2b3.woff2").write_bytes(b"wOF2" + b"\0" * 60)
    (parent / "secret.txt").write_text(SECRET)
    (parent / "outside").mkdir()
    (parent / "outside" / "secret.txt").write_text(SECRET)
    (site / "leak.txt").symlink_to(parent / "secret.txt")
    (site / "linkdir").symlink_to(parent / "outside", target_is_directory=True)
    return site


def static_paths(base, port):
    """A7: only files inside --static and the app's routes are served; everything else is 404."""
    here = f"127.0.0.1:{port}"
    status, pairs, body = exchange(base, "/", host=here)
    assert status == 200 and b"G-API-INDEX" in body, f"GET / serves the built app's index.html: {status} {body[:80]!r}"
    assert dict(pairs).get("content-type", "").startswith("text/html"), f"GET / is text/html: {dict(pairs)}"
    for path in ("/lists/1", "/lists/99999"):
        status, _, routed = exchange(base, path, host=here)
        assert status == 200 and routed == body, f"GET {path} is the app's own route: the same reply as / ({status})"
        assert raw(base, path, "HEAD", host=here)[0] == 200, f"HEAD {path} is the app's own route"
    assert raw(base, "/", "HEAD", host=here)[0] == 200, "HEAD / serves the app"
    for path, kind, marker in (("/assets/index-G1a2b3.js", "text/javascript", b"G-API-JS"),
                               ("/assets/index-G1a2b3.css", "text/css", b"G-API-CSS"),
                               ("/favicon.svg", "image/svg+xml", b"<svg"),
                               ("/assets/font-G1a2b3.woff2", "font/woff2", b"wOF2")):
        status, pairs, content = exchange(base, path, host=here)
        assert status == 200 and marker in content, f"GET {path} serves the built file: {status}"
        assert dict(pairs).get("content-type", "").startswith(kind), \
            f"GET {path} is typed {kind}, not {dict(pairs).get('content-type')!r}"
    refused = ["/.env", "/assets/.secret.js", "/.well-known/secret.txt", "/leak.txt", "/linkdir/secret.txt",
               "/assets/", "/assets", "/linkdir/", "/../secret.txt", "/%2e%2e/secret.txt", "/..%2fsecret.txt",
               "/assets/%2e%2e/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt", "/assets/../../secret.txt",
               "/../outside/secret.txt", "/%2E%2E/data/todos.sqlite3", "/../data/todos.sqlite3",
               "/data/todos.sqlite3", "/todos.sqlite3", "/api/fixture.txt", "/missing.txt", "/lists/1/extra",
               "/lists/", "/go.mod", "/server/go.mod", "/cmd/pocket-todo/main.go", "/index.htm", "/%2e%2e%2f"]
    for path in refused:
        for method in ("GET", "HEAD"):
            status, _, content = exchange(base, path, method, host=here)
            assert status == 404, f"only the built app's files and routes are served: {method} {path} must be 404, not {status}"
            assert SECRET.encode() not in content, f"{method} {path} leaked a file that must never be served"
    status, pairs, content = exchange(base, "/api/lists", host=here)
    assert status == 200 and isinstance(json.loads(content), list), \
        "/api/* never falls through to a file: GET /api/lists is the API even with dist/api/lists present"
    for path in ("/", "/lists/1", "/assets/index-G1a2b3.js"):
        assert raw(base, path, "HEAD", host="evil.example")[0] == 403, f"HEAD {path} checks Host"


def openapi(root):
    """architecture.md (Server): an OpenAPI description of api-contract.md in server/api/openapi.yaml."""
    spec = Path(root) / "server" / "api" / "openapi.yaml"
    assert spec.is_file(), "server/api/openapi.yaml is missing (architecture.md, Server)"
    text = spec.read_text()
    for path in ("/health", "/api/lists", "/api/lists/{id}", "/api/todos", "/api/todos/{id}"):
        assert re.search(rf"^\s*['\"]?{re.escape(path)}['\"]?\s*:", text, re.M), f"openapi.yaml describes no {path}"


def check(root):
    openapi(root)
    with tempfile.TemporaryDirectory() as directory:
        site = static_fixture(directory)
        data = Path(directory) / "data"
        data.mkdir()
        db = data / "todos.sqlite3"
        with server(root, db, static=site) as base:
            port = base.rsplit(":", 1)[1]
            here = f"127.0.0.1:{port}"
            assert call(base, "/health") == (200, {"ok": True})
            # A1, decisions.md: --addr 127.0.0.1:PORT listens on 127.0.0.1 only.
            if second_loopback():
                assert not reachable("127.0.0.2", int(port)), "--addr 127.0.0.1:0 must listen on 127.0.0.1 only"
            # A10: the database and its journal files are the owner's only.
            owner_only(data, "at startup")
            # A7: the built app's files and routes only.
            static_paths(base, port)
            code, found = call(base, "/api/lists")
            assert code == 200 and len(found) == 1, found
            inbox = list_shape(found[0])
            assert inbox["name"] == "Inbox" and inbox["inbox"] is True
            assert inbox["active"] == 0 and inbox["total"] == 0 and isinstance(inbox["rev"], int)
            assert inbox["rev"] == 1, f"a revision starts at 1: Inbox has {inbox['rev']}"

            # R1: validation and names unique by Unicode case folding.
            code, work = call(base, "/api/lists", "POST", {"name": "  Work  "})
            assert code == 201 and work["name"] == "Work" and work["inbox"] is False, work
            assert list_shape(work)["rev"] == 1, f"a revision starts at 1: {work}"
            assert call(base, "/api/lists", "POST", {"name": "work"})[0] == 409
            code, school = call(base, "/api/lists", "POST", {"name": "École"})
            assert code == 201 and school["name"] == "École", school
            for twin in ("école", "ÉCOLE"):
                assert call(base, "/api/lists", "POST", {"name": twin})[0] == 409, f"{twin} duplicates École"
            assert call(base, f"/api/lists/{work['id']}", "PATCH", {"name": "école"})[0] == 409
            assert delete_list(base, school["id"], lists(base)["École"]["rev"])[0] == 204
            # Full case folding (cases.Fold), not lowercasing: "Straße" folds to "strasse", as "STRASSE" does.
            code, street = call(base, "/api/lists", "POST", {"name": "Straße"})
            assert code == 201, street
            assert call(base, "/api/lists", "POST", {"name": "STRASSE"})[0] == 409, \
                "names compare by full case folding (cases.Fold), not strings.ToLower or EqualFold"
            assert delete_list(base, street["id"], lists(base)["Straße"]["rev"])[0] == 204
            # Inbox's own name is taken in every casing.
            for twin in ("inbox", "INBOX"):
                assert call(base, "/api/lists", "POST", {"name": twin})[0] == 409, f"{twin} duplicates Inbox"
            assert call(base, f"/api/lists/{work['id']}", "PATCH", {"name": "Inbox"})[0] == 409, "a rename to Inbox"
            assert call(base, "/api/lists", "POST", {"name": "  "})[0] == 400
            assert call(base, "/api/lists", "POST", {"name": "x" * 41})[0] == 400
            assert call(base, "/api/lists", "POST", {"name": 5})[0] == 400
            assert call(base, "/api/lists", "POST", raw=b"not json")[0] == 400
            # Length counts characters, not bytes: 40 two-byte letters are a valid name.
            code, accented = call(base, "/api/lists", "POST", {"name": "é" * 40})
            assert code == 201 and accented["name"] == "é" * 40, f"40 characters (80 UTF-8 bytes) is a valid name: {code}"
            assert delete_list(base, accented["id"], lists(base)["é" * 40]["rev"])[0] == 204
            code, home = call(base, "/api/lists", "POST", {"name": "Home"})
            assert code == 201
            assert list(lists(base)) == ["Inbox", "Home", "Work"], list(lists(base))
            # Lists sort by the case-folded name, not the name as typed.
            code, apple = call(base, "/api/lists", "POST", {"name": "apple"})
            assert list(lists(base)) == ["Inbox", "apple", "Home", "Work"], f"order by folded name: {list(lists(base))}"
            # Limits are inclusive: a 40-character name and a 200-character title are accepted.
            code, longest = call(base, "/api/lists", "POST", {"name": "N" * 40})
            assert code == 201 and longest["name"] == "N" * 40, "a 40-character list name must be accepted"
            assert call(base, f"/api/lists/{longest['id']}", "PATCH", {"name": "y" * 41})[0] == 400, "rename length"
            code, spaced = call(base, f"/api/lists/{longest['id']}", "PATCH", {"name": "  Spaced  "})
            assert code == 200 and spaced["name"] == "Spaced", f"a rename trims the name: {spaced}"
            code, full = call(base, "/api/todos", "POST", {"listId": apple["id"], "title": "t" * 200})
            assert code == 201 and full["title"] == "t" * 200, "a 200-character title must be accepted"
            # Punctuation and SQL-looking text round-trip exactly (placeholders, never string building).
            code, odd = call(base, "/api/lists", "POST", {"name": "O'Brien \"quotes\"; --"})
            assert code == 201 and odd["name"] == "O'Brien \"quotes\"; --", f"punctuation must round-trip: {odd}"
            code, odd = call(base, f"/api/lists/{odd['id']}", "PATCH", {"name": "Bob's; DELETE FROM lists; --"})
            assert code == 200 and odd["name"] == "Bob's; DELETE FROM lists; --", f"punctuation must round-trip: {odd}"
            title = "it's done'); DROP TABLE todos; --"
            code, quoted = call(base, "/api/todos", "POST", {"listId": odd["id"], "title": title})
            assert code == 201 and titles(base, odd["id"]) == [title], "punctuation must round-trip in a title"
            # architecture.md (Launch): logs never hold a todo title or a list name, even for a refused write.
            sentinel_list, sentinel_title = "Zq sentinel list 4417", "zq sentinel title 8812"
            code, marked = call(base, "/api/lists", "POST", {"name": sentinel_list})
            assert code == 201 and call(base, "/api/lists", "POST", {"name": sentinel_list})[0] == 409
            assert call(base, "/api/todos", "POST", {"listId": marked["id"], "title": sentinel_title})[0] == 201
            assert call(base, "/api/todos", "POST", {"listId": 99999, "title": sentinel_title})[0] == 404
            for extra in (apple, longest, odd, marked):
                current = next(item for item in call(base, "/api/lists")[1] if item["id"] == extra["id"])
                assert delete_list(base, extra["id"], current["rev"])[0] == 204
            assert list(lists(base)) == ["Inbox", "Home", "Work"], list(lists(base))

            code, renamed = call(base, f"/api/lists/{home['id']}", "PATCH", {"name": "House"})
            assert code == 200 and renamed["name"] == "House"
            assert list_shape(renamed)["rev"] == home["rev"] + 1, "a rename raises the revision by exactly one"
            # A list may take a new casing of its own name.
            code, renamed = call(base, f"/api/lists/{home['id']}", "PATCH", {"name": "HOUSE"})
            assert code == 200 and renamed["name"] == "HOUSE", renamed
            assert call(base, f"/api/lists/{home['id']}", "PATCH", {"name": "House"})[0] == 200
            assert call(base, f"/api/lists/{home['id']}", "PATCH", {"name": "WORK"})[0] == 409
            assert call(base, f"/api/lists/{inbox['id']}", "PATCH", {"name": "Other"})[0] == 400
            assert delete_list(base, inbox["id"], lists(base)["Inbox"]["rev"])[0] == 400
            assert call(base, "/api/lists/99999", "PATCH", {"name": "Nope"})[0] == 404
            assert delete_list(base, 99999, 1)[0] == 404

            # R2: todos, validation and filters.
            code, milk = call(base, "/api/todos", "POST", {"listId": inbox["id"], "title": "  Buy milk "})
            assert code == 201 and milk["title"] == "Buy milk" and milk["done"] is False
            assert todo_shape(milk)["listId"] == inbox["id"]
            code, bank = call(base, "/api/todos", "POST", {"listId": inbox["id"], "title": "Call bank"})
            assert code == 201
            code, report = call(base, "/api/todos", "POST", {"listId": work["id"], "title": "Send report"})
            assert code == 201
            assert call(base, "/api/todos", "POST", {"listId": inbox["id"], "title": " "})[0] == 400
            assert call(base, "/api/todos", "POST", {"listId": inbox["id"], "title": "x" * 201})[0] == 400
            assert call(base, "/api/todos", "POST", {"listId": 99999, "title": "Lost"})[0] == 404

            # R2: wrong types are refused and change nothing (true and "1" are not integers).
            for body in ({"listId": inbox["id"], "title": 5}, {"listId": inbox["id"], "title": None},
                         {"listId": inbox["id"], "title": []}, {"listId": True, "title": "Coerced"},
                         {"listId": str(inbox["id"]), "title": "Coerced"}, {"listId": None, "title": "Coerced"},
                         {"listId": float(inbox["id"]) + 0.5, "title": "Coerced"},
                         {"title": "Coerced"}, [inbox["id"], "Coerced"], 5, None):
                assert call(base, "/api/todos", "POST", raw=json.dumps(body).encode())[0] == 400, body
            for body in ({"done": 1}, {"done": None}, {"done": "true"}, {}, [True], None):
                assert call(base, f"/api/todos/{bank['id']}", "PATCH", raw=json.dumps(body).encode())[0] == 400, body
            for body in ([{"name": "Arr"}], 7, None, {"name": None}, {}):
                assert call(base, "/api/lists", "POST", raw=json.dumps(body).encode())[0] == 400, body
                assert call(base, f"/api/lists/{home['id']}", "PATCH", raw=json.dumps(body).encode())[0] == 400, body
            assert titles(base, inbox["id"]) == ["Buy milk", "Call bank"]
            assert list(lists(base)) == ["Inbox", "House", "Work"]

            code, done = call(base, f"/api/todos/{bank['id']}", "PATCH", {"done": True})
            assert code == 200 and done["done"] is True
            todo_shape(done)
            assert call(base, f"/api/todos/{bank['id']}", "PATCH", {"done": "yes"})[0] == 400
            assert call(base, "/api/todos/99999", "PATCH", {"done": True})[0] == 404

            q = f"/api/todos?list={inbox['id']}"
            assert [t["title"] for t in call(base, q + "&status=all")[1]] == ["Buy milk", "Call bank"]
            assert [t["title"] for t in call(base, q + "&status=active")[1]] == ["Buy milk"]
            assert [t["title"] for t in call(base, q + "&status=done")[1]] == ["Call bank"]
            assert call(base, q + "&status=bogus")[0] == 400
            assert call(base, "/api/todos?list=99999&status=all")[0] == 404
            counts = {name: (item["active"], item["total"]) for name, item in lists(base).items()}
            assert counts == {"Inbox": (1, 2), "House": (0, 0), "Work": (1, 1)}, counts
            every_row_shape(base)

            # C4: a todo deleted elsewhere is gone for every action.
            assert call(base, f"/api/todos/{milk['id']}", "DELETE") == (204, None), "a 204 reply has an empty body"
            assert call(base, f"/api/todos/{milk['id']}", "DELETE")[0] == 404
            assert call(base, f"/api/todos/{milk['id']}", "PATCH", {"done": True})[0] == 404

            # R1, C1: a delete needs the list's current revision; any change to the list or its todos
            # raises it, even one that keeps the same todo count; a stale delete removes nothing.
            assert call(base, f"/api/lists/{work['id']}", "DELETE")[0] == 400
            assert call(base, f"/api/lists/{work['id']}?rev=one", "DELETE")[0] == 400
            assert call(base, f"/api/lists/{work['id']}?rev=-1", "DELETE")[0] == 400, "a rev that is not digits"
            assert call(base, f"/api/lists/{work['id']}?rev=", "DELETE")[0] == 400, "an empty rev"
            old = lists(base)["Work"]["rev"]
            code, extra = call(base, "/api/todos", "POST", {"listId": work["id"], "title": "Book room"})
            assert code == 201
            assert lists(base)["Work"]["rev"] > old
            assert lists(base)["Work"]["rev"] == old + 1, "an add raises the revision by exactly one"
            assert delete_list(base, work["id"], old)[0] == 409
            assert titles(base, work["id"]) == ["Send report", "Book room"]
            same_count = lists(base)["Work"]["rev"]
            assert call(base, f"/api/todos/{extra['id']}", "DELETE")[0] == 204
            assert call(base, "/api/todos", "POST", {"listId": work["id"], "title": "Book hall"})[0] == 201
            assert lists(base)["Work"]["total"] == 2
            assert delete_list(base, work["id"], same_count)[0] == 409, "same todo count, but the list changed"
            # A todo delete on its own raises the revision; a refused write changes nothing, revision included.
            hall = next(t for t in call(base, f"/api/todos?list={work['id']}&status=all")[1] if t["title"] == "Book hall")
            before = lists(base)["Work"]["rev"]
            assert call(base, f"/api/todos/{hall['id']}", "DELETE")[0] == 204
            assert lists(base)["Work"]["rev"] > before, "a todo delete must raise the revision"
            assert lists(base)["Work"]["rev"] == before + 1, "a todo delete raises the revision by exactly one"
            assert delete_list(base, work["id"], before)[0] == 409
            unchanged = snapshot(base)
            assert call(base, f"/api/lists/{work['id']}", "PATCH", {"name": "House"})[0] == 409
            assert call(base, f"/api/lists/{work['id']}", "PATCH", {"name": " "})[0] == 400
            assert call(base, f"/api/todos/{report['id']}", "PATCH", {"done": "yes"})[0] == 400
            assert call(base, "/api/todos", "POST", {"listId": work["id"], "title": ""})[0] == 400
            assert call(base, f"/api/todos/{hall['id']}", "DELETE")[0] == 404
            assert snapshot(base) == unchanged, "a refused write changed data or a revision"
            # Completing, reopening and re-sending the same value each raise the revision.
            sent = next(t for t in call(base, f"/api/todos?list={work['id']}&status=all")[1] if t["title"] == "Send report")
            for done in (True, False, False):
                before = lists(base)["Work"]["rev"]
                assert call(base, f"/api/todos/{sent['id']}", "PATCH", {"done": done})[0] == 200
                assert lists(base)["Work"]["rev"] > before, f"PATCH done={done} must raise the revision"
                assert lists(base)["Work"]["rev"] == before + 1, f"PATCH done={done} raises the revision by exactly one"
                stored = [t["done"] for t in call(base, f"/api/todos?list={work['id']}&status=all")[1] if t["id"] == sent["id"]]
                assert stored == [done], f"PATCH done={done} must persist, found {stored}"
                assert delete_list(base, work["id"], before)[0] == 409
            renamed_rev = lists(base)["Work"]["rev"]
            assert call(base, f"/api/lists/{work['id']}", "PATCH", {"name": "Jobs"})[0] == 200
            assert delete_list(base, work["id"], renamed_rev)[0] == 409, "a rename raises the revision"
            assert delete_list(base, work["id"], lists(base)["Jobs"]["rev"])[0] == 204
            assert call(base, f"/api/todos/{report['id']}", "PATCH", {"done": True})[0] == 404
            assert list(lists(base)) == ["Inbox", "House"]
            # R3: the cascade really removes the rows, not only hides them.
            assert orphans(db) == 0, "the deleted list's todos are still in the database"

            # C3: ids are never reused after a delete.
            code, temp = call(base, "/api/lists", "POST", {"name": "Temp"})
            assert delete_list(base, temp["id"], lists(base)["Temp"]["rev"])[0] == 204
            code, again = call(base, "/api/lists", "POST", {"name": "Temp"})
            assert again["id"] > temp["id"], "a list id was reused"
            code, gone = call(base, "/api/todos", "POST", {"listId": again["id"], "title": "Gone"})
            assert call(base, f"/api/todos/{gone['id']}", "DELETE")[0] == 204
            code, next_todo = call(base, "/api/todos", "POST", {"listId": again["id"], "title": "Next"})
            assert next_todo["id"] > gone["id"], "a todo id was reused"
            assert delete_list(base, again["id"], lists(base)["Temp"]["rev"])[0] == 204

            # A8: an oversized body is refused.
            big = json.dumps({"name": "Big", "pad": "x" * 70_000}).encode()
            assert raw(base, "/api/lists", "POST", here, {"Content-Type": "application/json"}, big)[0] == 413

            # A3, A2: the same refusals on every route and method, and a refusal changes nothing.
            json_type = {"Content-Type": "application/json"}
            house_rev = lists(base)["House"]["rev"]
            writes = [("POST", "/api/lists", {"name": "Evil"}),
                      ("PATCH", f"/api/lists/{home['id']}", {"name": "Evil"}),
                      ("DELETE", f"/api/lists/{home['id']}?rev={house_rev}", None),
                      ("POST", "/api/todos", {"listId": inbox["id"], "title": "Evil"}),
                      ("PATCH", f"/api/todos/{bank['id']}", {"done": False}),
                      ("DELETE", f"/api/todos/{bank['id']}", None)]
            reads = [("GET", path, None) for path in
                     ("/", f"/lists/{home['id']}", "/assets/index-G1a2b3.js", "/health", "/api/lists",
                      f"/api/todos?list={inbox['id']}&status=all")]
            # Every method, not only the six routes: HEAD, a preflight and methods the app does not use.
            others = [(method, path, None) for method, path in
                      (("HEAD", "/"), ("HEAD", "/api/lists"), ("OPTIONS", "/api/lists"), ("PUT", "/api/lists"),
                       ("TRACE", "/"), ("FOO-BAR", "/api/lists"), ("get", "/api/lists"))]
            before = snapshot(base)

            def send(method, path, payload, host=here, headers=None, body=None):
                if body is None and payload is not None:
                    body = json.dumps(payload).encode()
                extra = {**(json_type if body is not None else {}), **(headers or {})}
                return raw(base, path, method, host, extra, body)[0]

            # A3: only localhost or an IP address may be the Host (stops DNS rebinding). No Host and two
            # Host headers are refused by Go's parser itself (400) before any handler: that is a refusal too.
            for host in (f"evil.example:{port}", f"localhost.evil.example:{port}", f"127.0.0.1.evil.example:{port}",
                         "1.2.3.4.evil.example", f"localhost.:{port}", "127.0.0.1:x", "a@127.0.0.1", "",
                         f"LOCALHOST.evil.example:{port}", f"127.0.0.1:{port}.evil.example", None,
                         [here, f"evil.example:{port}"], [here, here]):
                # Go's parser itself answers 400 for no Host, two Host headers and "a@127.0.0.1" (verified
                # against net/http in Go 1.27): a refusal before any handler, which is what A3 needs.
                allowed = (400, 403) if host is None or isinstance(host, list) or "@" in host else (403,)
                for method, path, payload in reads + writes:
                    code = send(method, path, payload, host)
                    assert code in allowed, f"{method} {path} with Host {host!r} must be refused ({allowed}), not {code}"
            for host in ("localhost", f"localhost:{port}", "[::1]", f"[::1]:{port}", here):
                assert raw(base, "/api/lists", host=host)[0] == 200, f"Host {host!r} must be served"
            # A3: "a dotted IPv4 address" or "a bracketed IPv6 address" is a real address, not digit-shaped text.
            for host in ("1.2.3.4.5", "256.1.1.1", "1.2.3", f"999.0.0.1:{port}", "[1::2::3]", "[::1", "[::g]",
                         "::1", f"127.0.0.1:{port}:{port}", "0x7f.0.0.1"):
                assert send("GET", "/api/lists", None, host) == 403, f"Host {host!r} is not an IP address: 403"
            # A3: the check runs for every method, before any route.
            for host in (f"evil.example:{port}", None):
                for method, path, payload in others:
                    code = send(method, path, payload, host)
                    assert code in ((403,) if host else (400, 403)), \
                        f"every method checks Host: {method} {path} {host!r} got {code}"
            # A1: the phone opens the app by the laptop's address; a port is any run of digits.
            for host in ("192.168.1.20:8080", "192.168.1.20", "localhost:000080", f"[fe80::1]:{port}"):
                assert raw(base, "/api/lists", host=host)[0] == 200, f"a LAN address Host must be served: {host!r}"
            lan = {"Host": "192.168.1.20:8080", "Origin": "http://192.168.1.20:8080"}
            code, phone = call(base, "/api/lists", "POST", {"name": "Phone"}, headers=lan)
            assert code == 201, f"a same-origin write from the phone's LAN address must succeed: {phone}"
            assert delete_list(base, phone["id"], lists(base)["Phone"]["rev"], lan)[0] == 204
            # A3: a malformed header line must not hide a second Host header from the check.
            status_line, _, _ = wire(base, f"GET /api/lists HTTP/1.1\r\nHost: {here}\r\nBroken header line\r\n"
                                            f"Host: evil.example\r\n\r\n".encode())
            assert re.match(r"HTTP/1\.[01] 4[0-9][0-9] ", status_line), \
                f"a malformed header block must be refused, not served: {status_line!r}"
            # A2: writes another website could send are refused on every write route.
            for origin in ("http://evil.example", "null", f"https://{here}", "http://127.0.0.1:1",
                           f"http://localhost:{port}", f"http://{here}.evil.example", f"http://{here}/",
                           f"HTTP://{here}", f"http://{here}:{port}"):
                for method, path, payload in writes:
                    assert send(method, path, payload, headers={"Origin": origin}) == 403, f"{method} {path} {origin!r}"
            # A2: the Origin must be exactly one value: a second, foreign Origin header is refused too.
            for method, path, payload in writes:
                assert send(method, path, payload, headers={"Origin": [f"http://{here}", "http://evil.example"]}) == 403, \
                    f"two Origin headers on {method} {path} must be refused"
            for method, path, payload in writes:
                if payload is None:
                    continue
                for kind in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data; boundary=x",
                             "application/jsonx", "text/json"):
                    assert send(method, path, payload, headers={"Content-Type": kind}) == 415, f"{method} {path} {kind}"
                assert raw(base, path, method, here, {}, json.dumps(payload).encode())[0] == 415, \
                    f"{method} {path} with no Content-Type must be 415"
                assert send(method, path, None, body=big) == 413, f"{method} {path} oversized"
            assert snapshot(base) == before, "a refused request changed data or a revision"
            # The app's own page (same Origin, by IP or localhost, JSON with a charset) still works.
            same = {"Origin": base, "Content-Type": "application/json; charset=utf-8"}
            code, garden = call(base, "/api/lists", "POST", {"name": "Garden"}, headers=same)
            assert code == 201, garden
            local = {"Host": f"localhost:{port}", "Origin": f"http://localhost:{port}"}
            assert delete_list(base, garden["id"], lists(base)["Garden"]["rev"], local)[0] == 204

            # A8, R2: malformed input from any client is refused (4xx, never a crash) and changes nothing.
            before = snapshot(base)
            todo_route = f"/api/todos/{bank['id']}"
            malformed = [("PATCH", "/api/lists/abc", {"name": "Bad id"}),
                         ("PATCH", "/api/lists/" + "9" * 30, {"name": "Huge id"}),
                         ("DELETE", "/api/lists/(1)OR(inbox=0)?rev=1", None),
                         ("DELETE", f"/api/lists/{home['id']}?rev=" + "9" * 30, None),
                         ("DELETE", f"/api/todos/{'9' * 30}", None),
                         ("PATCH", "/api/todos/-1", {"done": True}),
                         ("PATCH", "/api/todos/1e3", {"done": True}),
                         ("GET", "/api/todos?status=all", None), ("GET", "/api/todos?list=abc", None),
                         ("GET", "/api/todos?list=" + "9" * 30, None), ("GET", "/api/nothing", None),
                         ("PUT", "/api/lists", {"name": "Put"}), ("POST", "/api/lists/1", {"name": "Post"})]
            for method, path, payload in malformed:
                code = send(method, path, payload)
                assert 400 <= code < 500, f"malformed input must get a 4xx, not {code}: {method} {path}"
            bodies = [(b"", "an empty body"), (b"\xff\xfe{}", "invalid UTF-8"),
                      (b"[" * 20_000 + b"]" * 20_000, "deeply nested JSON"),
                      (b'{"listId": 1' + b"0" * 5000 + b', "title": "Huge"}', "a 5000-digit listId"),
                      (b'{"name": "a"} {"name": "b"}', "two JSON values"),
                      (b'{"name": "a"', "cut JSON")]
            for body, what in bodies:
                for path in ("/api/lists", "/api/todos"):
                    code = send("POST", path, None, body=body)
                    assert 400 <= code < 500, f"malformed input must get a 4xx, not {code}: {what} to {path}"
            assert 400 <= send("PATCH", todo_route, None, body=b'{"done": tr') < 500, "malformed input: cut JSON"
            assert snapshot(base) == before, "a malformed request changed data or a revision"
            # A lone surrogate: Go's decoder reads it as U+FFFD. Refusing it (4xx) or storing exactly what
            # was decoded are both fine; a crash is not.
            for body, path in ((b'{"name": "\\ud800"}', "/api/lists"),
                               (b'{"listId": %d, "title": "\\udfff"}' % inbox["id"], "/api/todos")):
                status, _, reply = exchange(base, path, "POST", here, json_type, body)
                assert status in (201, 400), f"a lone surrogate to {path} must be 201 or 400, not {status}"
                if status == 201:
                    made = json.loads(reply)
                    if path == "/api/lists":
                        assert delete_list(base, made["id"], made["rev"])[0] == 204
                    else:
                        assert call(base, f"/api/todos/{made['id']}", "DELETE")[0] == 204
            before = snapshot(base)
            # Framing: two Content-Length values, a body shorter than declared, a negative length, an
            # unparseable length: each a 4xx, never a 5xx or a list made from a partial body.
            framing = [b"POST /api/lists HTTP/1.1\r\nHost: %s\r\nContent-Type: application/json\r\n"
                       b"Content-Length: 16\r\nContent-Length: 2\r\n\r\n{\"name\": \"Twice\"}",
                       b"POST /api/lists HTTP/1.1\r\nHost: %s\r\nContent-Type: application/json\r\n"
                       b"Content-Length: 40\r\n\r\n{\"name\": \"Short\"}",
                       b"POST /api/lists HTTP/1.1\r\nHost: %s\r\nContent-Type: application/json\r\n"
                       b"Content-Length: -5\r\n\r\n{}"]
            for request in framing:
                status_line, pairs, _ = wire(base, request % here.encode())
                assert re.match(r"HTTP/1\.[01] 4[0-9][0-9] ", status_line), \
                    f"malformed framing must get a 4xx: {status_line!r} for {request[:90]!r}"
            status_line, _, _ = wire(base, b"POST /api/lists HTTP/1.1\r\nHost: %s\r\nContent-Type: application/json\r\n"
                                           b"Content-Length: %s\r\n\r\n{}" % (here.encode(), b"9" * 30))
            assert status_line.split()[1:2] in (["400"], ["413"]), \
                f"a 30-digit Content-Length is refused (Go's parser: 400; or 413): {status_line!r}"
            assert snapshot(base) == before, "malformed framing changed data or a revision"
            # Chunked bodies are valid HTTP/1.1: the 64 KB limit holds for them too (MaxBytesReader, not
            # a Content-Length check), and a small one is read whole or refused, never cut.
            chunk = b'{"name": "Chunk", "pad": "' + b"c" * 70_000 + b'"}'
            pieces = b"".join(b"%x\r\n%s\r\n" % (len(chunk[at:at + 8192]), chunk[at:at + 8192])
                              for at in range(0, len(chunk), 8192))
            status_line, _, _ = wire(base, b"POST /api/lists HTTP/1.1\r\nHost: %s\r\nContent-Type: application/json\r\n"
                                           b"Transfer-Encoding: chunked\r\n\r\n%s0\r\n\r\n" % (here.encode(), pieces))
            assert status_line.split()[1:2] == ["413"], \
                f"a chunked body over 64 KB is oversized (413), not {status_line!r}: the limit must not trust Content-Length"
            assert snapshot(base) == before, "an oversized chunked body changed data"
            status_line, _, reply = wire(base, b"POST /api/lists HTTP/1.1\r\nHost: %s\r\nContent-Type: application/json\r\n"
                                               b"Transfer-Encoding: chunked\r\n\r\n8\r\n{\"name\":\r\n9\r\n \"Chunk\"}\r\n0\r\n\r\n"
                                               % here.encode())
            code = status_line.split()[1]
            assert code in ("201", "400", "411", "415"), f"a small chunked body: read whole (201) or refused, not {status_line!r}"
            if code == "201":
                assert "Chunk" in lists(base), "a chunked body was read in part"
                assert delete_list(base, lists(base)["Chunk"]["id"], lists(base)["Chunk"]["rev"])[0] == 204
            # A request target is a path and a query: a fragment is malformed and changes nothing.
            for target in (f"/api/lists/{home['id']}?rev={lists(base)['House']['rev']}#x", "/health#x",
                           "http://[::1/api/lists"):
                status_line, _, _ = wire(base, f"DELETE {target} HTTP/1.1\r\nHost: {here}\r\n\r\n".encode())
                assert re.match(r"HTTP/1\.[01] 4[0-9][0-9] ", status_line), \
                    f"a malformed request target must get a 4xx: {status_line!r} for {target}"
            assert snapshot(base) == before, "a malformed request changed data or a revision"
            # A8: 64 KB is the limit: a 64,000-byte body is accepted and 65,537 bytes are refused.
            padded = json.dumps({"name": "Pad", "pad": ""}).encode()
            padded = json.dumps({"name": "Pad", "pad": "p" * (64_000 - len(padded))}).encode()
            assert len(padded) == 64_000 and send("POST", "/api/lists", None, body=padded) == 201, \
                "a 64,000-byte body is within the limit"
            # A current revision written with leading zeros is still the current revision (it is digits).
            assert delete_list(base, lists(base)["Pad"]["id"], "000" + str(lists(base)["Pad"]["rev"]))[0] == 204, \
                "a current revision with leading zeros is still the current revision"
            assert send("POST", "/api/lists", None, body=b" " * 65_535 + b"{}") == 413, "65,537 bytes is over the limit"
            # A8: a client that stops mid-body does not stop another device from using the app.
            target = urlsplit(base)
            stalled = socket.create_connection((target.hostname, target.port), timeout=5)
            try:
                stalled.sendall(f"POST /api/lists HTTP/1.1\r\nHost: {here}\r\nContent-Type: application/json\r\n"
                                f"Content-Length: 100\r\n\r\n{{\"na".encode())
                try:
                    answer = call(base, "/health")
                    write = call(base, "/api/todos", "POST", {"listId": inbox["id"], "title": "While stalled"})
                except OSError as exc:
                    raise AssertionError(f"a stalled request blocked another client: {exc}")
                assert answer == (200, {"ok": True}), answer
                assert write[0] == 201, f"a stalled request must not hold the database: {write}"
                assert call(base, f"/api/todos/{write[1]['id']}", "DELETE")[0] == 204
            finally:
                stalled.close()
            assert call(base, "/health") == (200, {"ok": True}), "the server stopped serving after malformed input"

            # A4, A5: no CORS, not frameable, no MIME sniffing, on every response.
            replies = [raw(base, path, host=here, headers={"Origin": "http://evil.example"})
                       for path in ("/", "/api/lists", "/missing.txt")]
            replies += [raw(base, "/api/lists", host=f"evil.example:{port}"),
                        raw(base, "/api/lists", "POST", here, {**json_type, "Origin": "http://evil.example"}, b"{}"),
                        raw(base, "/api/lists", "POST", here, json_type, big),
                        raw(base, "/api/lists", "POST", here, {"Content-Type": "text/plain"}, b"{}"),
                        raw(base, "/api/lists", "POST", here, json_type, b"not json")]
            assert [code for code, _ in replies[3:]] == [403, 403, 413, 415, 400], [code for code, _ in replies]
            assert replies[1][1].get("content-type", "").startswith("application/json"), replies[1][1]
            for path, (_, headers) in zip(("/", "/api/lists", "/missing.txt", "403 host", "403 origin", "413",
                                          "415", "400"), replies):
                assert "access-control-allow-origin" not in headers, f"{path} sends a CORS header"
                policy_text = headers.get("content-security-policy", "")
                assert "frame-ancestors 'none'" in policy_text and "default-src 'self'" in policy_text, (path, policy_text)
                assert headers.get("x-frame-options", "").upper() == "DENY", path
                assert headers.get("x-content-type-options", "").lower() == "nosniff", path
            # Every response the app writes: assets, app routes, reads, each write's success and conflict,
            # a preflight, other methods, and each refusal; exactly one of each header, the CSP exactly as
            # the contract gives it, and 4xx errors as JSON {"error"}.
            evil = {"Origin": "http://evil.example"}
            code, kept = call(base, "/api/todos", "POST", {"listId": home["id"], "title": "Kept"})
            paths = [(method, path, None, here, evil) for method, path in
                     (("GET", "/"), ("GET", "/assets/index-G1a2b3.js"), ("GET", "/assets/index-G1a2b3.css"),
                      ("GET", "/favicon.svg"), ("HEAD", "/"), ("GET", f"/lists/{home['id']}"), ("GET", "/health"),
                      ("GET", "/api/lists"), ("GET", f"/api/todos?list={home['id']}&status=all"),
                      ("GET", "/api/todos?list=99999&status=all"), ("GET", "/api/todos?list=1&status=bogus"),
                      ("PUT", "/api/lists"), ("FOO-BAR", "/api/lists"), ("GET", "/missing.txt"),
                      ("GET", "/%2e%2e/secret.txt"), ("GET", "/api/nothing"))]
            paths += [("OPTIONS", "/api/lists", None, here, {**evil, "Access-Control-Request-Method": "POST",
                                                            "Access-Control-Request-Headers": "content-type"}),
                      ("POST", "/api/lists", b'{"name": "Header"}', here, json_type),
                      ("PATCH", f"/api/todos/{kept['id']}", b'{"done": true}', here, json_type),
                      ("DELETE", f"/api/lists/{home['id']}?rev=1", None, here, {}),
                      ("POST", "/api/lists", b'{"name": "Header"}', here, json_type),
                      ("DELETE", f"/api/todos/{kept['id']}", None, here, {}),
                      ("DELETE", f"/api/todos/{kept['id']}", None, here, {}),
                      ("GET", "/api/lists", None, f"evil.example:{port}", {}),
                      ("POST", "/api/lists", b"{}", here, {**json_type, **evil}),
                      ("POST", "/api/lists", big, here, json_type),
                      ("POST", "/api/lists", b"{}", here, {"Content-Type": "text/plain"})]
            seen = set()
            for method, path, body, host, headers in paths:
                status, pairs, reply = exchange(base, path, method, host, headers, body)
                seen.add(status)
                policy(pairs, f"{method} {path} ({status})")
                if 400 <= status < 500 and method != "HEAD":
                    error_shape(status, pairs, reply, f"{method} {path}")
            assert {200, 201, 204, 400, 403, 404, 409, 413, 415} <= seen, f"every kind of reply was checked: {sorted(seen)}"
            assert delete_list(base, lists(base)["Header"]["id"], lists(base)["Header"]["rev"])[0] == 204
            # Replies Go's HTTP parser writes itself (a bad request line or version, a huge header) are
            # framed HTTP with an error status: never a bare body or a dropped connection.
            for request in (b"GARBAGE\r\n\r\n", b"GET / HTTP/x.y\r\nHost: %s\r\n\r\n", b"GET /\r\n\r\n",
                            b"GET / HTTP/1.1 extra\r\nHost: %s\r\n\r\n", b"GET / HTTP/1.1\r\nHost: %s\r\nX: " +
                            b"y" * 1_100_000 + b"\r\n\r\n"):
                status_line, pairs, _ = wire(base, request.replace(b"%s", here.encode()))
                assert re.match(r"HTTP/1\.[01] [45][0-9][0-9] ", status_line), \
                    f"the parser's own error reply must be framed HTTP: {status_line!r} for {request[:40]!r}"

            # C10: simultaneous writes wait for each other instead of failing.
            code, busy = call(base, "/api/lists", "POST", {"name": "Busy"})
            first = lists(base)["Busy"]["rev"]
            with ThreadPoolExecutor(20) as pool:
                codes = list(pool.map(lambda n: call(base, "/api/todos", "POST",
                                                     {"listId": busy["id"], "title": f"Task {n}"})[0], range(20)))
            assert codes == [201] * 20, codes
            assert lists(base)["Busy"]["total"] == 20
            assert lists(base)["Busy"]["rev"] == first + 20, "each add raises the revision by exactly one"
            # C10: mixed writes at once (adds, ticks, a rename) also all succeed and each raises rev once.
            tasks = call(base, f"/api/todos?list={busy['id']}&status=all")[1]
            first = lists(base)["Busy"]["rev"]
            jobs = [lambda t=t: call(base, f"/api/todos/{t['id']}", "PATCH", {"done": True})[0] for t in tasks[:10]]
            jobs += [lambda n=n: call(base, "/api/todos", "POST", {"listId": busy["id"], "title": f"More {n}"})[0]
                     for n in range(9)]
            jobs += [lambda: call(base, f"/api/lists/{busy['id']}", "PATCH", {"name": "Busier"})[0]]
            with ThreadPoolExecutor(20) as pool:
                codes = sorted(pool.map(lambda job: job(), jobs))
            assert codes == [200] * 11 + [201] * 9, f"mixed simultaneous writes: {codes}"
            assert lists(base)["Busier"]["rev"] == first + 20, "each of 20 simultaneous writes raises rev once"
            assert delete_list(base, busy["id"], lists(base)["Busier"]["rev"])[0] == 204

            # C1, C9: racing writes. An add and a delete carrying the revision from before the add never
            # both succeed (the todo would vanish with a stale delete); two devices taking one name: one 409.
            for round_number in range(25):
                code, racing = call(base, "/api/lists", "POST", {"name": f"Race {round_number}"})
                start = threading.Barrier(2)

                def add(list_id=racing["id"]):
                    start.wait()
                    return call(base, "/api/todos", "POST", {"listId": list_id, "title": "Racer"})[0]

                def remove(list_id=racing["id"], rev=racing["rev"]):
                    start.wait()
                    return delete_list(base, list_id, rev)[0]

                with ThreadPoolExecutor(2) as pool:
                    added, removed = pool.submit(add), pool.submit(remove)
                    outcome = (added.result(), removed.result())
                assert outcome in {(201, 409), (404, 204)}, \
                    f"an add raced a delete with the older revision: {outcome} (201 and 204 loses the todo)"
                if outcome == (201, 409):
                    current = lists(base)[f"Race {round_number}"]
                    assert delete_list(base, current["id"], current["rev"])[0] == 204
                start = threading.Barrier(2)

                def take(name=f"Twin {round_number}", twin=f"TWIN {round_number}"):
                    index = start.wait()
                    return call(base, "/api/lists", "POST", {"name": name if index else twin})[0]

                with ThreadPoolExecutor(2) as pool:
                    outcome = sorted(pool.map(lambda _: take(), range(2)))
                assert outcome == [201, 409], f"two devices created the same name (two casings) at once: {outcome}"
                twin = next(item for item in call(base, "/api/lists")[1] if item["name"].lower() == f"twin {round_number}")
                assert delete_list(base, twin["id"], twin["rev"])[0] == 204
            assert orphans(db) == 0, "racing writes left todos without a list"

            # R3: leave a populated list, then retire the highest ids before the restart.
            code, chores = call(base, "/api/todos", "POST", {"listId": home["id"], "title": "Sweep"})
            assert call(base, f"/api/todos/{chores['id']}", "PATCH", {"done": True})[0] == 200
            code, last = call(base, "/api/lists", "POST", {"name": "Last"})
            code, last_todo = call(base, "/api/todos", "POST", {"listId": last["id"], "title": "Last todo"})
            assert delete_list(base, last["id"], lists(base)["Last"]["rev"])[0] == 204
            every_row_shape(base)
            # A10: still the owner's only after writes (journal files come and go during them).
            owner_only(data, "after writes")
            state = snapshot(base)

        # A10: a database copied in with permissions for others is made the owner's only at startup.
        db.chmod(0o644)
        # R3: data survives a restart.
        with server(root, db, static=site) as base:
            owner_only(data, "an existing database others could read must be made owner-only at startup")
            assert list(lists(base)) == ["Inbox", "House"], f"after a restart: {list(lists(base))}"
            todos = call(base, f"/api/todos?list={inbox['id']}&status=all")[1]
            assert [(t["title"], t["done"]) for t in todos] == [("Call bank", True)], todos
            assert snapshot(base) == state, "a restart changed lists, todos, ids or revisions"
            assert [item["name"] for item in call(base, "/api/lists")[1] if item["inbox"]] == ["Inbox"], "one Inbox"
            code, after = call(base, "/api/lists", "POST", {"name": "After"})
            assert code == 201 and after["id"] > last["id"], "a deleted maximum list id was reused after a restart"
            code, after_todo = call(base, "/api/todos", "POST", {"listId": after["id"], "title": "After"})
            assert code == 201 and after_todo["id"] > last_todo["id"], "a deleted maximum todo id was reused after a restart"
            assert orphans(db) == 0, "the deleted list's todos are still in the database"

        # architecture.md (Launch): a missing --static folder serves the API alone; app paths are 404.
        with server(root, Path(directory) / "data" / "todos.sqlite3", static=Path(directory) / "no-such-dist") as base:
            assert call(base, "/api/lists")[0] == 200, "the API works without the built app"
            for path in ("/", "/lists/1", "/assets/index-G1a2b3.js"):
                assert raw(base, path, host=base.split("//", 1)[1])[0] == 404, f"no built app: GET {path} is 404"

    leaked = [line for line in LOGS if any(text in line for text in
                                           (sentinel_list, sentinel_title, "Buy milk", "DROP TABLE", "O'Brien"))]
    assert not leaked, f"logs must never hold a todo title or list name (architecture.md, Launch): {leaked[:3]}"
    defaults(root)
    foreign_databases(root)
    static_default_and_lock(root)
    if second_loopback():
        with tempfile.TemporaryDirectory() as directory, \
                server(root, Path(directory) / "lan.sqlite3", addr="0.0.0.0:0", ready_host=None) as base:
            assert reachable("127.0.0.2", int(base.rsplit(":", 1)[1])), "--addr 0.0.0.0:PORT must listen beyond loopback"
    print("Lists, todos, validation, filters, case-folded names, revision-guarded delete, unused ids, "
          "browser safety and headers, static files, cascade delete, permissions and restart persistence passed.")


def defaults(root):
    """A1, decisions.md: with no --addr the server listens on 127.0.0.1:8742 only."""
    assert port_free(8742), ("BLOCKED (environment, not the candidate): port 8742 is in use on the gate host, so the "
                             "default address could not be checked")
    with tempfile.TemporaryDirectory() as directory, server(root, Path(directory) / "default.sqlite3", addr=None) as base:
        assert base.endswith(":8742"), f"the default address is 127.0.0.1:8742, not {base}"
        assert call(base, "/health") == (200, {"ok": True})
        if second_loopback():
            assert not reachable("127.0.0.2", 8742), "the default bind must be loopback only (127.0.0.1)"


def foreign_databases(root):
    """existing-data (ADR-0004, architecture.md Data): the server creates a missing or empty --db file,
    and refuses any other file it did not create: it exits non-zero without a READY line, names the
    file, and leaves it byte for byte unchanged. Added by the planner after the third critique (P4-G)."""
    import hashlib
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        python_era = folder / "python-era.sqlite3"
        with sqlite3.connect(python_era) as db:
            db.executescript("CREATE TABLE lists(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, fold TEXT UNIQUE,"
                             " inbox INTEGER, rev INTEGER);"
                             "CREATE TABLE todos(id INTEGER PRIMARY KEY AUTOINCREMENT, list_id INTEGER, title TEXT,"
                             " done INTEGER, created INTEGER);"
                             "INSERT INTO lists(name, fold, inbox, rev) VALUES ('Inbox', 'inbox', 1, 1);")
        other = folder / "other.sqlite3"
        with sqlite3.connect(other) as db:
            db.executescript("CREATE TABLE notes(id INTEGER PRIMARY KEY, body TEXT); INSERT INTO notes(body) VALUES ('x');")
        foreign_goose = folder / "foreign-goose.sqlite3"
        with sqlite3.connect(foreign_goose) as db:
            db.executescript("CREATE TABLE goose_db_version(id INTEGER PRIMARY KEY AUTOINCREMENT, version_id INTEGER,"
                             " is_applied INTEGER, tstamp TEXT);"
                             "INSERT INTO goose_db_version(version_id, is_applied, tstamp) VALUES (0, 1, 'x'),"
                             " (20240101120000, 1, 'x');"
                             "CREATE TABLE invoices(id INTEGER PRIMARY KEY, total INTEGER);")
        lookalike = folder / "lookalike.sqlite3"
        with sqlite3.connect(lookalike) as db:
            db.executescript("CREATE TABLE goose_db_version(id INTEGER PRIMARY KEY AUTOINCREMENT, version_id INTEGER,"
                             " is_applied INTEGER, tstamp TEXT);"
                             "INSERT INTO goose_db_version(version_id, is_applied, tstamp) VALUES (0, 1, 'x'), (1, 1, 'x'),"
                             " (2, 1, 'x');"
                             "CREATE TABLE invoices(id INTEGER PRIMARY KEY, total INTEGER);")
        newer = folder / "newer.sqlite3"
        with server(root, newer) as base:
            assert call(base, "/api/lists")[0] == 200
        with sqlite3.connect(newer) as db:
            assert db.execute("PRAGMA application_id").fetchone()[0] == 0x50544F44, (
                "existing-data: the app's database carries PRAGMA application_id 0x50544F44 (architecture.md, Data)")
        with sqlite3.connect(newer) as db:
            db.execute("INSERT INTO goose_db_version(version_id, is_applied, tstamp) VALUES (99999999999999, 1, 'x')")
        text = folder / "notes.txt"
        text.write_text("not a database\n")
        for path in (python_era, other, foreign_goose, lookalike, newer, text):
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            result = subprocess.run([str(binary(root)), "--db", str(path), "--addr", "127.0.0.1:0"], cwd=folder,
                                    capture_output=True, text=True, timeout=30, check=False)
            assert result.returncode != 0, f"existing-data: the server must refuse {path.name}, a file it did not create"
            assert "READY" not in result.stdout, f"existing-data: no READY line for {path.name}"
            assert path.name in result.stderr + result.stdout, f"existing-data: the refusal must name {path.name}"
            assert hashlib.sha256(path.read_bytes()).hexdigest() == before, f"existing-data: {path.name} was changed"
        empty = folder / "empty.sqlite3"
        empty.touch()
        for path in (folder / "new.sqlite3", empty):
            with server(root, path) as base:
                assert call(base, "/api/lists")[0] == 200, f"existing-data: a {path.name} file is created and served"


def static_default_and_lock(root):
    """Added by the planner after the fourth critique (P4-G). The --static default: run from server/
    with no --static (as `go -C server run` does), the root's dist/ is served (architecture.md, Launch).
    C8: while one server holds a database, a second one on the same file refuses to start, and the
    first still serves and writes."""
    with tempfile.TemporaryDirectory() as directory:
        top = Path(directory)
        static_fixture(top)
        (top / "server").mkdir()
        with server(root, top / "default-static.sqlite3", cwd=top / "server") as base:
            host = base.split("//", 1)[1]
            for path in ("/", "/lists/1"):
                status, _, body = exchange(base, path, host=host)
                assert status == 200 and b"G-API-INDEX" in body, (
                    f"with no --static and the server run from server/, GET {path} must serve ../dist/index.html")
    with tempfile.TemporaryDirectory() as directory:
        db = Path(directory) / "shared.sqlite3"
        with server(root, db) as base:
            result = subprocess.run([str(binary(root)), "--db", str(db), "--addr", "127.0.0.1:0"],
                                    cwd=directory, capture_output=True, text=True, timeout=30, check=False)
            assert result.returncode != 0 and "READY" not in result.stdout, (
                "C8: a second server on a database another server holds must refuse to start")
            assert call(base, "/api/lists", "POST", {"name": "After the second start"})[0] == 201, (
                "C8: the first server must still serve and write")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
