package main

import (
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
)

func testServer(t *testing.T) *server {
	t.Helper()
	s, err := newServer(slog.New(slog.NewTextHandler(io.Discard, nil)), []string{"https://app.example"})
	if err != nil {
		t.Fatalf("newServer: %v", err)
	}
	return s
}

func TestRoutes(t *testing.T) {
	tests := []struct {
		name    string
		method  string
		path    string
		body    string
		headers map[string]string
		want    int
		code    string
	}{
		{name: "health", method: http.MethodGet, path: "/healthz", want: http.StatusOK},
		{name: "ready", method: http.MethodGet, path: "/readyz", want: http.StatusOK},
		{name: "create", method: http.MethodPost, path: "/api/v1/notes", body: `{"text":"milk"}`,
			want: http.StatusCreated},
		{name: "create from the allowed origin", method: http.MethodPost, path: "/api/v1/notes",
			body: `{"text":"eggs"}`, headers: map[string]string{"Origin": "https://app.example",
				"Sec-Fetch-Site": "same-site"}, want: http.StatusCreated},
		{name: "cross-site write refused", method: http.MethodPost, path: "/api/v1/notes",
			body: `{"text":"x"}`, want: http.StatusForbidden, code: "cross_origin",
			headers: map[string]string{"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"}},
		{name: "foreign origin without fetch metadata refused", method: http.MethodPost, path: "/api/v1/notes",
			body: `{"text":"x"}`, headers: map[string]string{"Origin": "https://evil.example"},
			want: http.StatusForbidden, code: "cross_origin"},
		{name: "oversized body refused", method: http.MethodPost, path: "/api/v1/notes",
			body: `{"text":"` + strings.Repeat("a", maxBodyBytes+1) + `"}`,
			want: http.StatusRequestEntityTooLarge, code: "body_too_large"},
		{name: "preflight from the allowed origin", method: http.MethodOptions, path: "/api/v1/notes",
			headers: map[string]string{"Origin": "https://app.example"}, want: http.StatusNoContent},
		{name: "unknown field refused", method: http.MethodPost, path: "/api/v1/notes", body: `{"txt":"x"}`,
			want: http.StatusBadRequest, code: "invalid_json"},
		{name: "empty text refused", method: http.MethodPost, path: "/api/v1/notes", body: `{"text":"  "}`,
			want: http.StatusUnprocessableEntity, code: "invalid_text"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			s := testServer(t)
			req := httptest.NewRequest(tt.method, tt.path, strings.NewReader(tt.body))
			for key, value := range tt.headers {
				req.Header.Set(key, value)
			}
			rec := httptest.NewRecorder()
			s.ServeHTTP(rec, req)
			if rec.Code != tt.want {
				t.Fatalf("%s %s: got status %d, want %d (body %s)", tt.method, tt.path, rec.Code, tt.want,
					rec.Body.String())
			}
			if rec.Header().Get("X-Request-ID") == "" {
				t.Errorf("%s %s: no X-Request-ID header", tt.method, tt.path)
			}
			if tt.code != "" {
				checkErrorCode(t, rec, tt.code)
			}
		})
	}
}

func checkErrorCode(t *testing.T, rec *httptest.ResponseRecorder, want string) {
	t.Helper()
	var got struct {
		Error struct{ Code, Message, RequestID string } `json:"error"`
	}
	if err := json.NewDecoder(rec.Body).Decode(&got); err != nil {
		t.Fatalf("decode error body: %v", err)
	}
	if got.Error.Code != want {
		t.Errorf("error code: got %q, want %q", got.Error.Code, want)
	}
}

func TestNotDrainingUntilShutdown(t *testing.T) {
	s := testServer(t)
	s.setReady(false)
	rec := httptest.NewRecorder()
	s.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/readyz", nil))
	if rec.Code != http.StatusServiceUnavailable {
		t.Fatalf("readyz while draining: got %d, want %d", rec.Code, http.StatusServiceUnavailable)
	}
}

func TestConcurrentCreatesGetUniqueIDs(t *testing.T) {
	s := testServer(t)
	const writers = 20
	ids := make(chan int, writers)
	var wg sync.WaitGroup
	for range writers {
		wg.Add(1)
		go func() {
			defer wg.Done()
			rec := httptest.NewRecorder()
			s.ServeHTTP(rec, httptest.NewRequest(http.MethodPost, "/api/v1/notes", strings.NewReader(`{"text":"x"}`)))
			var created note
			if err := json.NewDecoder(rec.Body).Decode(&created); err != nil {
				t.Errorf("decode: %v", err)
				return
			}
			ids <- created.ID
		}()
	}
	wg.Wait()
	close(ids)
	seen := map[int]bool{}
	for id := range ids {
		if seen[id] {
			t.Fatalf("id %d given twice", id)
		}
		seen[id] = true
	}
}
