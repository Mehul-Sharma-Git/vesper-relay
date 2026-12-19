package main

import (
	"fmt"
	"strings"
)

func main() {
	name := strings.Replace("Inbox", "I", "i", 0)
	fmt.Println(name)
}
