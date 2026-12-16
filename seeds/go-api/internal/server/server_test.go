package server

import (
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestRoutes(t *testing.T) {
	cases := []struct {
		name    string
		method  string
		path    string
		ready   bool
		headers map[string]string
		status  int
		body    string
	}{
		{name: "alive", method: http.MethodGet, path: "/healthz", status: http.StatusOK, body: "ok"},
		{name: "not ready before start", method: http.MethodGet, path: "/readyz", status: http.StatusServiceUnavailable,
			body: "not ready"},
		{name: "ready after start", method: http.MethodGet, path: "/readyz", ready: true, status: http.StatusOK,
			body: "ready"},
		{name: "unknown path", method: http.MethodGet, path: "/nothing", status: http.StatusNotFound},
		{name: "wrong method", method: http.MethodPost, path: "/healthz", status: http.StatusMethodNotAllowed,
			headers: map[string]string{"Sec-Fetch-Site": "same-origin"}},
		{name: "foreign origin", method: http.MethodPost, path: "/healthz", status: http.StatusForbidden,
			headers: map[string]string{"Sec-Fetch-Site": "cross-site", "Origin": "https://evil.example"}},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			s := New(slog.New(slog.NewTextHandler(io.Discard, nil)))
			s.SetReady(tc.ready)
			req := httptest.NewRequestWithContext(t.Context(), tc.method, tc.path, nil)
			for key, value := range tc.headers {
				req.Header.Set(key, value)
			}
			rec := httptest.NewRecorder()
			s.Handler().ServeHTTP(rec, req)
			if rec.Code != tc.status {
				t.Fatalf("%s %s (ready %v) = %d, want %d", tc.method, tc.path, tc.ready, rec.Code, tc.status)
			}
			if tc.body == "" {
				return
			}
			var got map[string]string
			if err := json.Unmarshal(rec.Body.Bytes(), &got); err != nil {
				t.Fatalf("%s %s: body %q is not JSON: %v", tc.method, tc.path, rec.Body.String(), err)
			}
			if got["status"] != tc.body || got["request_id"] == "" {
				t.Fatalf("%s %s = %v, want status %q and a request_id", tc.method, tc.path, got, tc.body)
			}
		})
	}
}

func TestRequestID(t *testing.T) {
	cases := []struct {
		name     string
		incoming string
		reused   bool
	}{
		{name: "sane ID is reused", incoming: "abc-123", reused: true},
		{name: "missing ID is made", incoming: ""},
		{name: "unsafe ID is replaced", incoming: "<script>"},
		{name: "overlong ID is replaced", incoming: string(make([]byte, 65))},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			s := New(slog.New(slog.NewTextHandler(io.Discard, nil)))
			req := httptest.NewRequestWithContext(t.Context(), http.MethodGet, "/healthz", nil)
			if tc.incoming != "" {
				req.Header.Set("X-Request-ID", tc.incoming)
			}
			rec := httptest.NewRecorder()
			s.Handler().ServeHTTP(rec, req)
			id := rec.Header().Get("X-Request-ID")
			if tc.reused && id != tc.incoming {
				t.Fatalf("X-Request-ID %q came back as %q, want it reused", tc.incoming, id)
			}
			if !tc.reused && (id == tc.incoming || !saneID.MatchString(id)) {
				t.Fatalf("X-Request-ID %q came back as %q, want a new sane ID", tc.incoming, id)
			}
		})
	}
}

func TestSecurityHeaders(t *testing.T) {
	s := New(slog.New(slog.NewTextHandler(io.Discard, nil)))
	rec := httptest.NewRecorder()
	s.Handler().ServeHTTP(rec, httptest.NewRequestWithContext(t.Context(), http.MethodGet, "/healthz", nil))
	for key, want := range map[string]string{
		"Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
		"X-Content-Type-Options":  "nosniff",
		"Referrer-Policy":         "no-referrer",
		"Content-Type":            "application/json",
	} {
		if got := rec.Header().Get(key); got != want {
			t.Errorf("GET /healthz header %s = %q, want %q", key, got, want)
		}
	}
}
