# Go

Globs: `**/*.go`. Exclude by default: `**/vendor/**`, `**/*.pb.go`, `**/*_gen.go`. Roots: `go.mod`
(a repo with several modules and no `go.work` must run tools from the module).

| Check | Command (`post`) | Needs | Rung | Default |
| :-- | :-- | :-- | :-- | :-- |
| formatted | `{"run": "gofmt -l {file}", "failOnOutput": true}` | `gofmt` (ships with Go) | 4 | on |
| vet | `cd {root} && go vet {pkg}` | `go` | 4 | on |
| lint | `cd {root} && golangci-lint run {pkg}` | `golangci-lint` + `.golangci.yml` | 4 | on if config exists |
| imports grouped | `goimports -l {file}` (`failOnOutput`) | `goimports` | 4 | off |
| compile + types | `"lsp": "gopls-lsp", "lspBinary": "gopls"` on the language, and `claude plugin install gopls-lsp@claude-plugins-official` | `gopls` on PATH | B+ | install |
| tests of the package | `cd {root} && go test -count=1 {pkg}` | `go` | 4 | off (slow; belongs to the gate) |

Refuse rules that Go projects commonly rule on:

| Rule | `refuse` entry |
| :-- | :-- |
| No comments (directives allowed) | `{"pattern": "(^|\\s)//|/\\*", "unless": "^\\s*//go:", "selftest": "x := 1 // why", "selftestAllowed": "//go:embed f"}` — catches line-start and trailing `//` and `/*`; a `//` inside a string with a space before it is a false positive, and this is a regex, not a Go parser |
| No `panic(` outside main | `{"pattern": "\\bpanic\\(", "selftest": "panic(err)"}` with `exclude` or `unless` for `main.go` |
| No `fmt.Print` in library code | `{"pattern": "\\bfmt\\.Print(ln|f)?\\(", "selftest": "fmt.Println(x)"}` |
| No `init()` | `{"pattern": "^func init\\(\\)", "selftest": "func init() {"}` |
| No naked `_ = err` | `{"pattern": "^\\s*_\\s*=\\s*err\\b", "selftest": "_ = err"}` |
| No `interface{}` (use `any`) | `{"pattern": "\\binterface\\{\\}", "selftest": "var x interface{}"}` |

Prose that stays prose (`rules/go.md`, `paths: "**/*.go"`): error wrapping style, package layout,
naming, table-driven tests. Under 40 lines.

Gate candidates (rung 3), in order of preference: an existing `scripts/gate.sh` / `make check`;
else `go vet ./... && go test -count=1 ./...` run from each module.
