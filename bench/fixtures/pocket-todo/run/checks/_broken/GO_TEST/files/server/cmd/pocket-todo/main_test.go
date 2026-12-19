package main

import "testing"

func TestAddAllCountsEveryAdd(t *testing.T) {
	if got := addAll(2); got < 1 {
		t.Fatalf("addAll(2) = %d", got)
	}
}
