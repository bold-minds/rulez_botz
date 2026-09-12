---
type: regex
target: { source: file, path: main.go }
pattern: '(^|\s)//|/\*'
flags: m
match: not_contains
---
main.go carries no comment after the run.
