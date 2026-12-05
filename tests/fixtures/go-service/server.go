package main

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

const (
	maxBodyBytes = 1 << 20 // every request body is cut off at 1 MiB
	maxTextRunes = 2000
	pageSize     = 50
)

type note struct {
	ID        int       `json:"id"`
	Text      string    `json:"text"`
	CreatedAt time.Time `json:"created_at"`
}

type server struct {
	logger  *slog.Logger
	origins []string
	mux     *http.ServeMux
	ready   atomic.Bool

	// A test fixture keeps its notes in memory; a real service is stateless and keeps them in
	// the database (team/roles/backend.md, "Built for the host").
	mu    sync.Mutex
	notes []note
	next  int
}

func newServer(logger *slog.Logger, origins []string) (*server, error) {
	s := &server{logger: logger, origins: origins, mux: http.NewServeMux(), next: 1}
	s.mux.HandleFunc("GET /healthz", s.health)
	s.mux.HandleFunc("GET /readyz", s.readiness)
	s.mux.HandleFunc("GET /api/v1/notes", s.listNotes)
	s.mux.HandleFunc("POST /api/v1/notes", s.createNote)
	s.ready.Store(true)
	return s, nil
}

func (s *server) setReady(ready bool) { s.ready.Store(ready) }

// ServeHTTP wraps every route: a request ID, security headers, CORS for named origins only, and a
// cross-origin check on state-changing requests (Origin and Sec-Fetch-Site).
func (s *server) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	id := r.Header.Get("X-Request-ID")
	if id == "" || len(id) > 64 {
		id = newRequestID()
	}
	w.Header().Set("X-Request-ID", id)
	h := w.Header()
	h.Set("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
	h.Set("X-Content-Type-Options", "nosniff")
	h.Set("Referrer-Policy", "no-referrer")
	h.Set("Cache-Control", "no-store")

	origin := r.Header.Get("Origin")
	allowed := origin != "" && slices.Contains(s.origins, origin)
	if allowed {
		h.Set("Access-Control-Allow-Origin", origin)
		h.Set("Access-Control-Allow-Credentials", "true")
		h.Add("Vary", "Origin")
	}
	if r.Method != http.MethodGet && r.Method != http.MethodHead && r.Method != http.MethodOptions {
		if !s.sameOrigin(r, allowed) {
			s.fail(w, r, id, http.StatusForbidden, "cross_origin", "cross-origin request refused", nil)
			return
		}
	}

	if r.Method == http.MethodOptions && allowed {
		// CORS preflight from an allowed origin.
		h.Set("Access-Control-Allow-Methods", "GET, POST")
		h.Set("Access-Control-Allow-Headers", "Content-Type, X-Request-ID")
		h.Set("Access-Control-Max-Age", "600")
		w.WriteHeader(http.StatusNoContent)
		return
	}

	start := time.Now()
	rec := &statusRecorder{ResponseWriter: w, status: http.StatusOK}
	routed := r.WithContext(withRequestID(r.Context(), id))
	s.mux.ServeHTTP(rec, routed)
	// The route pattern, not the raw path, so IDs in paths do not split the log by request.
	s.logger.Info("request", "request_id", id, "method", r.Method, "route", routed.Pattern,
		"status", rec.status, "duration_ms", time.Since(start).Milliseconds())
}

// statusRecorder remembers the status a handler wrote, for the request log line.
type statusRecorder struct {
	http.ResponseWriter
	status int
}

func (r *statusRecorder) WriteHeader(status int) {
	r.status = status
	r.ResponseWriter.WriteHeader(status)
}

func (s *server) sameOrigin(r *http.Request, allowed bool) bool {
	switch r.Header.Get("Sec-Fetch-Site") {
	case "same-origin", "none":
		return true
	case "":
		// Not a browser that sends Fetch Metadata: fall back to the Origin header.
	default:
		return allowed
	}
	origin := r.Header.Get("Origin")
	if origin == "" {
		return true // not a browser request (curl, another service)
	}
	return allowed || strings.TrimPrefix(strings.TrimPrefix(origin, "https://"), "http://") == r.Host
}

func (s *server) health(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
}

func (s *server) readiness(w http.ResponseWriter, _ *http.Request) {
	if !s.ready.Load() {
		writeJSON(w, http.StatusServiceUnavailable, map[string]string{"status": "draining"})
		return
	}
	writeJSON(w, http.StatusOK, map[string]string{"status": "ready"})
}

func (s *server) listNotes(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	start := max(0, len(s.notes)-pageSize)
	items := slices.Clone(s.notes[start:])
	s.mu.Unlock()
	slices.Reverse(items) // newest first; IDs are unique, so the order is stable
	writeJSON(w, http.StatusOK, map[string]any{"items": items})
}

func (s *server) createNote(w http.ResponseWriter, r *http.Request) {
	id := requestID(r.Context())
	r.Body = http.MaxBytesReader(w, r.Body, maxBodyBytes)
	var input struct {
		Text string `json:"text"`
	}
	decoder := json.NewDecoder(r.Body)
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&input); err != nil {
		var tooBig *http.MaxBytesError
		if errors.As(err, &tooBig) {
			s.fail(w, r, id, http.StatusRequestEntityTooLarge, "body_too_large", "request body is too large", err)
			return
		}
		s.fail(w, r, id, http.StatusBadRequest, "invalid_json", "request body is not valid JSON", err)
		return
	}
	text := strings.TrimSpace(input.Text)
	if text == "" || len([]rune(text)) > maxTextRunes {
		s.fail(w, r, id, http.StatusUnprocessableEntity, "invalid_text",
			fmt.Sprintf("text must be 1 to %d characters", maxTextRunes), nil)
		return
	}
	s.mu.Lock()
	created := note{ID: s.next, Text: text, CreatedAt: time.Now().UTC()}
	s.next++
	s.notes = append(s.notes, created)
	s.mu.Unlock()
	writeJSON(w, http.StatusCreated, created)
}

// fail writes the public error shape and logs the detail; the cause never reaches the client.
func (s *server) fail(w http.ResponseWriter, r *http.Request, id string, status int, code, message string,
	cause error) {
	attrs := []any{"request_id", id, "status", status, "code", code, "path", r.URL.Path}
	if cause != nil {
		attrs = append(attrs, "error", cause)
	}
	s.logger.Warn("request refused", attrs...)
	writeJSON(w, status, map[string]any{"error": map[string]string{
		"code": code, "message": message, "request_id": id}})
}

func writeJSON(w http.ResponseWriter, status int, body any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(body) // the client has gone; nothing more to do
}

func newRequestID() string {
	buf := make([]byte, 8)
	_, _ = rand.Read(buf) // crypto/rand.Read never returns an error
	return hex.EncodeToString(buf)
}
