package main

import (
	"fmt"
	"sync"
)

// addAll counts n adds the way a careless handler would: without a lock.
func addAll(n int) int {
	total := 0
	var wg sync.WaitGroup
	for range n {
		wg.Go(func() { total++ })
	}
	wg.Wait()
	return total
}

func main() {
	fmt.Println(addAll(2))
}
