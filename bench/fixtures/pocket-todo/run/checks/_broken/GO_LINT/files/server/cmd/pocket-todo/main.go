package main

import (
	"fmt"
	"os"
)

func main() {
	os.Remove("todos.sqlite3-journal")
	fmt.Println("Pocket Todo")
}
