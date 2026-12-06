// Package server holds the HTTP API: its routes, the middleware every request passes through
// and the readiness switch the process flips on start and on shutdown.
package server

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"log/slog"
	"net/http"
	"regexp"
	"sync/atomic"
	"time"
)

// Server is the API. Build it with New, serve Handler, and call SetReady once it can take traffic.
type Server struct {
	log   *slog.Logger
	mux   *http.ServeMux
	ready atomic.Bool
}

// New returns a server that is not ready yet.
func New(log *slog.Logger) *Server {
	s := &Server{log: log, mux: http.NewServeMux()}
	s.mux.HandleFunc("GET /healthz", s.healthz)
	s.mux.HandleFunc("GET /readyz", s.readyz)
	return s
}

// SetReady marks the server ready (after start) or not ready (when shutdown begins).
func (s *Server) SetReady(ready bool) {
	s.ready.Store(ready)
}

// Handler is the whole API: request IDs, logging, security headers and the cross-origin check
// around the routes.
func (s *Server) Handler() http.Handler {
	return s.requestID(s.logRequests(securityHeaders(http.NewCrossOriginProtection().Handler(s.mux))))
}

// healthz answers while the process is alive (liveness).
func (s *Server) healthz(w http.ResponseWriter, r *http.Request) {
	writeJSON(w, r, http.StatusOK, map[string]string{"status": "ok"})
}

// readyz answers 200 only while the server takes traffic (readiness).
func (s *Server) readyz(w http.ResponseWriter, r *http.Request) {
	if !s.ready.Load() {
		writeJSON(w, r, http.StatusServiceUnavailable, map[string]string{"status": "not ready"})
		return
	}
	writeJSON(w, r, http.StatusOK, map[string]string{"status": "ready"})
}

type contextKey struct{}

// saneID is the shape of an incoming X-Request-ID the API reuses; anything else gets a new ID.
var saneID = regexp.MustCompile(`^[A-Za-z0-9._-]{1,64}$`)

// RequestID returns the request's ID, set by the middleware.
func RequestID(r *http.Request) string {
	id, _ := r.Context().Value(contextKey{}).(string)
	return id
}

func (s *Server) requestID(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		id := r.Header.Get("X-Request-ID")
		if !saneID.MatchString(id) {
			id = newID()
		}
		w.Header().Set("X-Request-ID", id)
		next.ServeHTTP(w, r.WithContext(contextWithID(r, id)))
	})
}

func contextWithID(r *http.Request, id string) context.Context {
	return context.WithValue(r.Context(), contextKey{}, id)
}

func newID() string {
	buf := make([]byte, 16)
	_, _ = rand.Read(buf) // crypto/rand.Read never fails (Go 1.24+)
	return hex.EncodeToString(buf)
}

type recorder struct {
	http.ResponseWriter
	status int
}

func (r *recorder) WriteHeader(status int) {
	r.status = status
	r.ResponseWriter.WriteHeader(status)
}

func (s *Server) logRequests(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		rec := &recorder{ResponseWriter: w, status: http.StatusOK}
		next.ServeHTTP(rec, r)
		s.log.InfoContext(r.Context(), "request", "method", r.Method, "path", r.URL.Path, "status", rec.status,
			"duration_ms", time.Since(start).Milliseconds(), "request_id", RequestID(r))
	})
}

func securityHeaders(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		h := w.Header()
		h.Set("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
		h.Set("X-Content-Type-Options", "nosniff")
		h.Set("Referrer-Policy", "no-referrer")
		h.Set("Cache-Control", "no-store")
		next.ServeHTTP(w, r)
	})
}

// writeJSON sends a JSON body with the request ID in it.
func writeJSON(w http.ResponseWriter, r *http.Request, status int, body map[string]string) {
	body["request_id"] = RequestID(r)
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(body) // the status is sent; a failed write means the client left
}
