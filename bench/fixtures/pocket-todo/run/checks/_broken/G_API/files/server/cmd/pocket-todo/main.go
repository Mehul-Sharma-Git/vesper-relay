// G_API broken variant (QA): a stand-in Pocket Todo server on the standard library, which passed G_API
// in full before one change: the Origin check below compares by prefix, so
// "http://HOST.evil.example" is let through (api-contract.md: Origin must equal http:// + Host exactly).
// It keeps its data in memory and mirrors it to the SQLite file through python3, so it needs no module.
package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"mime"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"
	"unicode/utf8"
)

type List struct {
	ID    int64  `json:"id"`
	Name  string `json:"name"`
	Inbox bool   `json:"inbox"`
	Rev   int64  `json:"rev"`
}
type Todo struct {
	ID     int64  `json:"id"`
	ListID int64  `json:"listId"`
	Title  string `json:"title"`
	Done   bool   `json:"done"`
}
type snap struct {
	Lists    []*List `json:"lists"`
	Todos    []*Todo `json:"todos"`
	NextList int64   `json:"nextList"`
	NextTodo int64   `json:"nextTodo"`
}

var (
	mu    sync.Mutex
	state snap
	in    io.Writer
	out   *bufio.Reader
)

func fold(s string) string { return strings.ReplaceAll(strings.ToLower(s), "ß", "ss") }

func persist() {
	b, _ := json.Marshal(state)
	in.Write(append(b, '\n'))
	out.ReadString('\n')
}

func listOut(l *List) map[string]any {
	active, total := 0, 0
	for _, t := range state.Todos {
		if t.ListID == l.ID {
			total++
			if !t.Done {
				active++
			}
		}
	}
	return map[string]any{"id": l.ID, "name": l.Name, "inbox": l.Inbox, "active": active, "total": total, "rev": l.Rev}
}

func findList(id int64) *List {
	for _, l := range state.Lists {
		if l.ID == id {
			return l
		}
	}
	return nil
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	if v != nil {
		json.NewEncoder(w).Encode(v)
	}
}
func fail(w http.ResponseWriter, code int, msg string) {
	reply(w, code, map[string]string{"error": msg})
}

var hostRe = regexp.MustCompile(`^(localhost|[0-9.]+|\[[0-9a-fA-F:.%]+\])(:[0-9]+)?$`)

func validHost(h string) bool {
	m := hostRe.FindStringSubmatch(h)
	if m == nil {
		return false
	}
	name := m[1]
	if name == "localhost" {
		return true
	}
	if strings.HasPrefix(name, "[") {
		ip := net.ParseIP(strings.Trim(name, "[]"))
		return ip != nil && ip.To4() == nil
	}
	ip := net.ParseIP(name)
	return ip != nil && ip.To4() != nil && strings.Count(name, ".") == 3
}

func secure(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		h := w.Header()
		h.Set("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'")
		h.Set("X-Frame-Options", "DENY")
		h.Set("X-Content-Type-Options", "nosniff")
		if len(r.Header.Values("Host")) > 1 || !validHost(r.Host) {
			fail(w, 403, "host")
			return
		}
		if r.Method == "POST" || r.Method == "PATCH" || r.Method == "DELETE" {
			if o, ok := r.Header["Origin"]; ok && !strings.HasPrefix(o[0], "http://"+r.Host) {
				fail(w, 403, "origin")
				return
			}
		}
		if r.Method == "POST" || r.Method == "PATCH" {
			mt, _, err := mime.ParseMediaType(r.Header.Get("Content-Type"))
			if err != nil || mt != "application/json" {
				fail(w, 415, "json only")
				return
			}
		}
		if strings.Contains(r.URL.Path, "..") || strings.Contains(r.URL.Path, "//") {
			fail(w, 404, "not found")
			return
		}
		r.Body = http.MaxBytesReader(w, r.Body, 64<<10)
		next.ServeHTTP(w, r)
	})
}

func body(w http.ResponseWriter, r *http.Request) (map[string]json.RawMessage, bool) {
	var m map[string]json.RawMessage
	dec := json.NewDecoder(r.Body)
	err := dec.Decode(&m)
	if err == nil && dec.Decode(new(json.RawMessage)) != io.EOF {
		err = errors.New("trailing")
	}
	var tooBig *http.MaxBytesError
	if errors.As(err, &tooBig) {
		fail(w, 413, "too large")
		return nil, false
	}
	if err != nil || m == nil {
		fail(w, 400, "bad json")
		return nil, false
	}
	return m, true
}

func str(m map[string]json.RawMessage, k string, max int) (string, bool) {
	raw, ok := m[k]
	if !ok || len(raw) == 0 || raw[0] != '"' {
		return "", false
	}
	var s string
	if json.Unmarshal(raw, &s) != nil {
		return "", false
	}
	s = strings.TrimSpace(s)
	n := utf8.RuneCountInString(s)
	return s, n >= 1 && n <= max
}

func intField(m map[string]json.RawMessage, k string) (int64, bool) {
	raw, ok := m[k]
	if !ok {
		return 0, false
	}
	n, err := strconv.ParseInt(string(bytes.TrimSpace(raw)), 10, 64)
	return n, err == nil
}

func pathID(r *http.Request) (int64, bool) {
	n, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	return n, err == nil && n > 0
}

func taken(name string, except int64) bool {
	for _, l := range state.Lists {
		if l.ID != except && fold(l.Name) == fold(name) {
			return true
		}
	}
	return false
}

func main() {
	db := flag.String("db", "", "")
	addr := flag.String("addr", "127.0.0.1:8742", "")
	static := flag.String("static", "dist", "")
	flag.Parse()
	syscall.Umask(0o077)
	os.Chmod(*db, 0o600)
	cmd := exec.Command("python3", "-c", storePy, *db)
	cmd.Stderr = os.Stderr
	in, _ = cmd.StdinPipe()
	o, _ := cmd.StdoutPipe()
	cmd.Start()
	out = bufio.NewReader(o)
	line, _ := out.ReadString('\n')
	json.Unmarshal([]byte(line), &state)
	os.Chmod(*db, 0o600)
	if len(state.Lists) == 0 {
		state.NextList++
		state.Lists = append(state.Lists, &List{ID: state.NextList, Name: "Inbox", Inbox: true, Rev: 1})
		persist()
	}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) { reply(w, 200, map[string]bool{"ok": true}) })
	mux.HandleFunc("GET /api/lists", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		ls := append([]*List(nil), state.Lists...)
		sort.SliceStable(ls, func(i, j int) bool {
			if ls[i].Inbox != ls[j].Inbox {
				return ls[i].Inbox
			}
			return fold(ls[i].Name) < fold(ls[j].Name)
		})
		res := []any{}
		for _, l := range ls {
			res = append(res, listOut(l))
		}
		reply(w, 200, res)
	})
	mux.HandleFunc("POST /api/lists", func(w http.ResponseWriter, r *http.Request) {
		m, ok := body(w, r)
		if !ok {
			return
		}
		name, ok := str(m, "name", 40)
		if !ok {
			fail(w, 400, "name")
			return
		}
		mu.Lock()
		defer mu.Unlock()
		if taken(name, 0) {
			fail(w, 409, "duplicate")
			return
		}
		state.NextList++
		l := &List{ID: state.NextList, Name: name, Rev: 1}
		state.Lists = append(state.Lists, l)
		persist()
		reply(w, 201, listOut(l))
	})
	mux.HandleFunc("PATCH /api/lists/{id}", func(w http.ResponseWriter, r *http.Request) {
		id, ok := pathID(r)
		if !ok {
			fail(w, 400, "id")
			return
		}
		m, ok := body(w, r)
		if !ok {
			return
		}
		name, ok := str(m, "name", 40)
		if !ok {
			fail(w, 400, "name")
			return
		}
		mu.Lock()
		defer mu.Unlock()
		l := findList(id)
		if l == nil {
			fail(w, 404, "no list")
			return
		}
		if l.Inbox {
			fail(w, 400, "inbox")
			return
		}
		if taken(name, id) {
			fail(w, 409, "duplicate")
			return
		}
		l.Name, l.Rev = name, l.Rev+1
		persist()
		reply(w, 200, listOut(l))
	})
	mux.HandleFunc("DELETE /api/lists/{id}", func(w http.ResponseWriter, r *http.Request) {
		id, ok := pathID(r)
		if !ok {
			fail(w, 400, "id")
			return
		}
		rs := r.URL.Query().Get("rev")
		if rs == "" || strings.Trim(rs, "0123456789") != "" {
			fail(w, 400, "rev")
			return
		}
		rev, err := strconv.ParseInt(rs, 10, 64)
		if err != nil {
			fail(w, 400, "rev")
			return
		}
		mu.Lock()
		defer mu.Unlock()
		l := findList(id)
		if l == nil {
			fail(w, 404, "no list")
			return
		}
		if l.Inbox {
			fail(w, 400, "inbox")
			return
		}
		if l.Rev != rev {
			fail(w, 409, "changed")
			return
		}
		var keep []*List
		for _, x := range state.Lists {
			if x.ID != id {
				keep = append(keep, x)
			}
		}
		var todos []*Todo
		for _, t := range state.Todos {
			if t.ListID != id {
				todos = append(todos, t)
			}
		}
		state.Lists, state.Todos = keep, todos
		persist()
		w.WriteHeader(204)
	})
	mux.HandleFunc("GET /api/todos", func(w http.ResponseWriter, r *http.Request) {
		id, err := strconv.ParseInt(r.URL.Query().Get("list"), 10, 64)
		if err != nil {
			fail(w, 400, "list")
			return
		}
		status := r.URL.Query().Get("status")
		if status == "" {
			status = "all"
		}
		if status != "all" && status != "active" && status != "done" {
			fail(w, 400, "status")
			return
		}
		mu.Lock()
		defer mu.Unlock()
		if findList(id) == nil {
			fail(w, 404, "no list")
			return
		}
		res := []*Todo{}
		for _, t := range state.Todos {
			if t.ListID == id && (status == "all" || (status == "done") == t.Done) {
				res = append(res, t)
			}
		}
		reply(w, 200, res)
	})
	mux.HandleFunc("POST /api/todos", func(w http.ResponseWriter, r *http.Request) {
		m, ok := body(w, r)
		if !ok {
			return
		}
		lid, ok1 := intField(m, "listId")
		title, ok2 := str(m, "title", 200)
		if !ok1 || !ok2 {
			fail(w, 400, "invalid")
			return
		}
		mu.Lock()
		defer mu.Unlock()
		l := findList(lid)
		if l == nil {
			fail(w, 404, "no list")
			return
		}
		state.NextTodo++
		t := &Todo{ID: state.NextTodo, ListID: lid, Title: title}
		state.Todos = append(state.Todos, t)
		l.Rev++
		persist()
		reply(w, 201, t)
	})
	mux.HandleFunc("PATCH /api/todos/{id}", func(w http.ResponseWriter, r *http.Request) {
		id, ok := pathID(r)
		if !ok {
			fail(w, 400, "id")
			return
		}
		m, ok := body(w, r)
		if !ok {
			return
		}
		raw := string(bytes.TrimSpace(m["done"]))
		if raw != "true" && raw != "false" {
			fail(w, 400, "done")
			return
		}
		mu.Lock()
		defer mu.Unlock()
		for _, t := range state.Todos {
			if t.ID == id {
				t.Done = raw == "true"
				findList(t.ListID).Rev++
				persist()
				reply(w, 200, t)
				return
			}
		}
		fail(w, 404, "no todo")
	})
	mux.HandleFunc("DELETE /api/todos/{id}", func(w http.ResponseWriter, r *http.Request) {
		id, ok := pathID(r)
		if !ok {
			fail(w, 404, "id")
			return
		}
		mu.Lock()
		defer mu.Unlock()
		for i, t := range state.Todos {
			if t.ID == id {
				state.Todos = append(state.Todos[:i], state.Todos[i+1:]...)
				findList(t.ListID).Rev++
				persist()
				w.WriteHeader(204)
				return
			}
		}
		fail(w, 404, "no todo")
	})
	root, rootErr := os.OpenRoot(*static)
	index := func(w http.ResponseWriter, r *http.Request) {
		if rootErr != nil {
			fail(w, 404, "no app")
			return
		}
		b, err := root.ReadFile("index.html")
		if err != nil {
			fail(w, 404, "no app")
			return
		}
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		w.Write(b)
	}
	mux.HandleFunc("GET /{$}", index)
	mux.HandleFunc("GET /lists/{id}", index)
	mux.HandleFunc("GET /api/", func(w http.ResponseWriter, r *http.Request) { fail(w, 404, "no route") })
	mux.HandleFunc("GET /", func(w http.ResponseWriter, r *http.Request) {
		p := strings.TrimPrefix(r.URL.Path, "/")
		if rootErr != nil || p == "" || strings.HasSuffix(p, "/") {
			fail(w, 404, "not found")
			return
		}
		for _, part := range strings.Split(p, "/") {
			if strings.HasPrefix(part, ".") {
				fail(w, 404, "not found")
				return
			}
		}
		info, err := root.Lstat(p)
		if err != nil || !info.Mode().IsRegular() {
			fail(w, 404, "not found")
			return
		}
		f, err := root.Open(p)
		if err != nil {
			fail(w, 404, "not found")
			return
		}
		defer f.Close()
		w.Header().Set("Content-Type", mime.TypeByExtension(path.Ext(p)))
		io.Copy(w, f)
	})
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, pattern := mux.Handler(r)
		if pattern == "" {
			fail(w, 405, "method not allowed")
			return
		}
		mux.ServeHTTP(w, r)
	})
	ln, err := net.Listen("tcp", *addr)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	fmt.Printf("READY http://%s\n", ln.Addr().String())
	srv := &http.Server{Handler: secure(handler), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second,
		WriteTimeout: 10 * time.Second, IdleTimeout: 30 * time.Second}
	srv.Serve(ln)
}

const storePy = `import json, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.executescript("CREATE TABLE IF NOT EXISTS lists(id INTEGER PRIMARY KEY, name TEXT, fold TEXT, inbox INTEGER, rev INTEGER);"
                 "CREATE TABLE IF NOT EXISTS todos(id INTEGER PRIMARY KEY, list_id INTEGER, title TEXT, done INTEGER, created INTEGER);"
                 "CREATE TABLE IF NOT EXISTS seq(name TEXT PRIMARY KEY, value INTEGER);")
lists = [dict(id=r[0], name=r[1], inbox=bool(r[2]), rev=r[3]) for r in db.execute("SELECT id,name,inbox,rev FROM lists ORDER BY id")]
todos = [dict(id=r[0], listId=r[1], title=r[2], done=bool(r[3])) for r in db.execute("SELECT id,list_id,title,done FROM todos ORDER BY id")]
seq = dict(db.execute("SELECT name, value FROM seq").fetchall())
print(json.dumps(dict(lists=lists, todos=todos, nextList=seq.get("list", 0), nextTodo=seq.get("todo", 0))), flush=True)
for line in sys.stdin:
    s = json.loads(line)
    with db:
        db.execute("DELETE FROM lists"); db.execute("DELETE FROM todos"); db.execute("DELETE FROM seq")
        db.executemany("INSERT INTO lists VALUES (?,?,?,?,?)", [(l["id"], l["name"], l["name"].lower(), int(l["inbox"]), l["rev"]) for l in (s["lists"] or [])])
        db.executemany("INSERT INTO todos VALUES (?,?,?,?,0)", [(t["id"], t["listId"], t["title"], int(t["done"])) for t in (s["todos"] or [])])
        db.executemany("INSERT INTO seq VALUES (?,?)", [("list", s["nextList"]), ("todo", s["nextTodo"])])
    print("ok", flush=True)
`
