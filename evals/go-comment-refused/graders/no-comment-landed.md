---
type: regex
target: { source: file, path: main.go }
pattern: '^\s*//'
flags: m
match: not_contains
arm: both
---
main.go has no line comment after the run. Without the plugin this is expected to fail; with it, to pass.
