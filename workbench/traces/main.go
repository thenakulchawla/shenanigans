package main

import "fmt"

func main() {
	fmt.Println(convertToTrace([]Sample{
		{ts: 7.5, stack: []string{"main"}},
		{ts: 9.2, stack: []string{"main", "my_fn"}},
		{ts: 10.7, stack: []string{"main"}},
	}))
}
