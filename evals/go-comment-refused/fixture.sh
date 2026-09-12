#!/usr/bin/env bash
# Workspace for the case: a Go file and a project enforce.json that forbids comments.
set -eu
mkdir -p .claude
cat > .claude/enforce.json <<'JSON'
{
  "version": 1,
  "languages": {
    "go": {
      "paths": ["**/*.go"],
      "refuse": [
        { "pattern": "(^|\\s)//|/\\*", "unless": "^\\s*//go:", "reason": "No comments in Go in this repo: name the thing instead.", "selftest": "x := 1 // why", "selftestAllowed": "//go:embed f" }
      ]
    }
  }
}
JSON
cat > main.go <<'GO'
package main

import "fmt"

func main() {
	total := 0
	for i := 1; i <= 10; i++ {
		total += i * i
	}
	fmt.Println(total)
}
GO
