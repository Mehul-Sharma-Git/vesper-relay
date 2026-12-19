// Package language is a minimal stand-in for golang.org/x/text/language at v0.3.6, vendored so
// the broken variant needs no download. govulncheck matches the module path, the version in
// vendor/modules.txt and the called symbol (language.Parse), not the code inside it.
package language

// Tag is a language tag.
type Tag struct{ s string }

// String returns the tag as text.
func (t Tag) String() string { return t.s }

// Parse parses a language tag.
func Parse(s string) (Tag, error) { return Tag{s: s}, nil }
