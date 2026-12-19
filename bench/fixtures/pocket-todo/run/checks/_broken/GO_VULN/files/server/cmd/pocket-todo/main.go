package main

import (
	"fmt"

	"golang.org/x/text/language"
)

func main() {
	tag, err := language.Parse("en-GB")
	if err != nil {
		fmt.Println(err)
		return
	}
	fmt.Println(tag)
}
