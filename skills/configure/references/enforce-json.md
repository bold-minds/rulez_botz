# enforce.json

Read by `hooks/enforce.py` from `<repo>/.claude/enforce.json`, else `~/.claude/enforce.json`.
The first one found is the whole config; they do not merge. Absent both, every hook is a no-op.

```json
{
  "version": 1,

  "gate": {
    "command": "scripts/gate.sh",
    "env": { "GATE_BASE": "origin/main" },
    "when": "dirty",
    "on": ["stop", "task"],
    "timeout": 1800,
    "tailLines": 60
  },

  "bash": {
    "refuse": [
      { "pattern": "\\bsed\\s+(-[a-zA-Z]*i|--in-place)", "reason": "No in-place edits: use the Edit tool.", "selftest": "sed -i 's/a/b/' f" }
    ]
  },

  "paths": {
    "refuse": [
      { "glob": "**/*.md", "unless": ["plugins/**", "spec/**"], "reason": "Markdown lives under plugins/ or spec/.", "selftest": "notes/x.md" }
    ]
  },

  "languages": {
    "go": {
      "paths": ["**/*.go"],
      "exclude": ["**/vendor/**", "**/*.pb.go"],
      "roots": ["go.mod"],
      "refuse": [
        { "pattern": "^\\s*//", "unless": "^\\s*//go:", "reason": "No comments in Go (ruling). Name the thing instead.", "selftest": "// why", "selftestAllowed": "//go:embed x" }
      ],
      "post": [
        { "run": "gofmt -l {file}", "failOnOutput": true },
        { "run": "cd {root} && go vet {pkg}", "timeout": 120 }
      ]
    }
  }
}
```

## Fields

**gate** (rung 3). `command` runs from the project root through `sh -c`. `when`: `dirty`
(default) runs only when `git status --porcelain` is non-empty; `always` runs every time. `on`:
any of `stop`, `task`. On Stop a red gate returns `decision: block` with the last `tailLines` of
output; if `stop_hook_active` is set and the failure text is byte-identical to the previous
block, the hook lets Claude stop and prints a systemMessage saying the work is not done. On
TaskCompleted a red gate exits 2 with the same excerpt on stderr.

**bash.refuse** (rung 2). `pattern` is a Python regex tested against the whole command string.
`selftest` is a command that must match.

**paths.refuse** (rung 2, on `Write` only). `glob` and `unless` use `**`, `*`, `?`, `{a,b}`;
matched against the path relative to the project. `selftest` is a path that must be refused.

**languages.<name>**. `paths` / `exclude`: globs deciding which files the language owns; the
first language whose `paths` match and `exclude` doesn't wins. `roots`: manifest filenames; the
nearest ancestor holding one becomes `{root}` for `post` commands. `refuse`: regexes tested
per line of the edited text (`content` for Write, `new_string` for Edit, each edit for
MultiEdit); `unless` exempts a line; `selftest` / `selftestAllowed` are one line each that must
be refused / allowed. `post`: commands run after a successful edit, from the project root;
a command is a string or `{run, failOnOutput, env, timeout}`; non-zero exit fails, and
`failOnOutput` also fails on any stdout (for `gofmt -l`, `prettier --list-different`).
Placeholders: `{file}` absolute path, `{relfile}` project-relative, `{dir}` its directory,
`{root}` nearest manifest dir, `{pkg}` `./dir` relative to `{root}`. All are shell-quoted.

## Output the hooks produce

| Event | On violation |
| :-- | :-- |
| pre-edit, pre-bash | `hookSpecificOutput.permissionDecision: "deny"` + reason (the call never runs) |
| post-edit | top-level `decision: "block"` + reason (attached to the tool result; the write stands) |
| gate stop | top-level `decision: "block"` + reason, or a systemMessage on repeated identical failure |
| gate task | exit 2, reason on stderr |

Set `CLAUDE_ENFORCE_DEBUG=/path/to/log` to append one line per event.
