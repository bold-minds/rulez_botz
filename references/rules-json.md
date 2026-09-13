# rules.json

Read by `hooks/rules.py` from `<project>/.claude/rules.json`, else `~/.claude/rules.json`.
The first one found is the whole config; they do not merge. Absent both, every hook is a no-op.
The project is the `cwd` the hook event carries (so a worktree session is judged in the
worktree), else `CLAUDE_PROJECT_DIR`. Rules apply only to files under the project: a write to
the session scratchpad or another checkout is never governed.

```json
{
  "version": 1,

  "gate": {
    "command": "scripts/gate.sh",
    "env": { "GATE_BASE": "origin/main" },
    "when": "changed",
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
      { "glob": "**/*.md", "unless": ["spec/**", "requirements.md"], "reason": "Markdown lives under spec/.", "selftest": "notes/x.md" }
    ]
  },

  "languages": {
    "go": {
      "paths": ["**/*.go"],
      "exclude": ["**/vendor/**", "**/*.pb.go"],
      "roots": ["go.mod"],
      "refuse": [
        { "pattern": "(^|\\s)//|/\\*", "unless": "^\\s*//go:", "reason": "No comments in Go (ruling). Name the thing instead.", "selftest": "x := 1 // why", "selftestAllowed": "//go:embed x" }
      ],
      "post": [
        { "run": "gofmt -l {file}", "failOnOutput": true, "timeout": 30 },
        { "run": "cd {root} && go vet {pkg}", "timeout": 90 }
      ]
    }
  }
}
```

## behaviour

```json
"behaviour": [
  { "id": "they-them", "rule": "Use they/them for my pronouns.", "when": "always", "check": true },
  { "id": "tldr", "rule": "Answer in TLDR form: lead with the answer.", "when": "turn" },
  { "id": "facts-checked", "rule": "Every fact is checked before it is stated; say what was checked.", "when": "always", "check": true }
]
```

`when: always`: injected as context at SessionStart, and again after compaction. `when: turn`:
injected on every UserPromptSubmit. `check: true`: also judged after every reply by a prompt
hook on Stop that `rules.py sync` writes into that scope's `settings.json` (owned by its
`statusMessage`, everything else in the file left alone); a breach returns Claude to fix the
reply, one fast-model call per Stop. `check: "transcript"`: judged by an agent hook on Stop
instead, which reads `transcript_path` and so sees what Claude read, ran and wrote this turn,
not only what it said; for rules about actions ("never state what a file does without reading
it"). Costs a subagent run per Stop. Behaviour rules from **both** scopes apply when both
configs exist; code rules take the project config only.

## permissions, judge, watch, agents, lsp

```json
"permissions": {
  "ask":  [{ "id": "ask-push",  "rule": "Bash(git push *)",         "reason": "Ask me before any push." }],
  "deny": [{ "id": "no-force",  "rule": "Bash(git push --force *)", "reason": "Never force-push." }]
},
"judge": [
  { "id": "gen-dir", "rule": "Files under generated/ are only edited by running the generator.", "tools": "Edit|Write", "if": "Edit(generated/**)" }
],
"watch": [
  { "id": "csv-lf", "paths": ["data.csv"], "run": "! grep -q \"$(printf '\\r')\" {file}", "reason": "data.csv must use LF line endings." }
],
"agents": [
  { "id": "reviewer-readonly", "agent": "reviewer", "disallowedTools": ["Edit", "Write"], "reason": "The reviewer never edits." }
],
"languages": { "go": { "paths": ["**/*.go"], "lsp": "gopls-lsp", "lspBinary": "gopls" } }
```

`permissions.ask` / `.deny`: permission-rule strings (`Tool` or `Tool(pattern)`) that `sync`
writes into that scope's `settings.json` `permissions.ask` / `.deny`. `sync` owns only the
strings it wrote (recorded in the trust table) and leaves the user's own entries alone. Grade A
(ask: a human decides) and A+ (deny: the client refuses, plugin off too).

`judge`: a prompt hook on PreToolUse that `sync` writes into `settings.json`, one hook group
per entry: `tools` is the matcher (default `Edit|Write|Bash`), `if` an optional permission-rule
filter. `ok:false` denies the call and returns the reason to Claude (`continueOnBlock`). One
fast-model call per matching call. Grade A-: a model judges, before it runs.

`watch`: literal file paths (not globs) the harness watches however they change; `run` is
executed on the changed file (`{file}`, `{relfile}`, `{dir}`, `{root}`, `{pkg}`) and a failure
is recorded, then reported once at the next Stop or task completion as a block. Needs trust.
Grade B.

`agents`: `sync` writes `disallowedTools: ...` into the named subagent's frontmatter
(`.claude/agents/<name>.md` for project scope, `~/.claude/agents/` for user). Only that line
changes. Disabling the entry does not restore the tools; edit the file. Grade A.

`languages.<lang>.lsp` / `lspBinary`: the official code-intelligence plugin for the language
and the binary it needs. `selftest` fails until `claude plugin install <lsp>@claude-plugins-official`
has run and the binary is on PATH. Grade B+: diagnostics after every edit, automatic.

## ids and enabled

Every entry (`refuse`, `post`, `bash.refuse`, `paths.refuse`, `gate`, `behaviour`) may carry
`"id"` and `"enabled"` (default true). `rules.py list` shows them; `toggle-rule <id> [on|off]`
flips or sets the flag, rewrites the file, keeps its trust, and re-syncs. Disabled
entries are invisible to every hook and to `selftest`.

## gate (rung 3)

`command` runs from the project root through `sh -c` with `env` added. `on`: any of `stop`,
`task`; default both. `when`:

- `changed` (default): the gate runs when both hold: an Edit, Write or Bash call has happened
  since the gate last ran (so a turn that only answers a question never runs it, and neither
  does the first Stop of a session with no edits), and the tree's fingerprint differs from the
  one taken after that last run (tracked changes by content, untracked files by name, size and
  mtime; the fingerprint is taken **after** the run, so a gate that writes coverage files or
  caches does not make the tree look changed). Outside a git repo there is no fingerprint and
  the gate runs whenever something was touched.
- `dirty`: runs whenever tracked files are modified (`git status` without untracked).
- `always`: every Stop and every task completion.

On Stop a red gate returns `decision: "block"` with the last `tailLines` of output and Claude
keeps working. The gate speaks once per change: if Claude then stops again without editing,
it may stop, and the transcript holds the reason it was given. Edit again and the gate runs
again. A repo that is red before Claude touches it therefore costs one gate run per edit
batch, not one per Stop. (Claude Code's own eight-consecutive-block cap,
`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`, is never reached by this design.) On TaskCompleted a red
gate exits 2 with the same excerpt on stderr and the task stays open. `TaskCompleted` fires for
every task Claude marks done, including small checklist items; if the gate is slow, set
`"on": ["stop"]`.

A project config's `post` and `gate` commands run only after `rules.py enable` has recorded
the file's hash in `<config home>/rules-trusted.json`; until then they are skipped with a
notice. `rules.py disable` marks the config off on this machine (every hook a no-op, the file
untouched) and `enable` turns it back on. Until enabled they are skipped with a
notice and the refuse rules still apply. A user-scope config is trusted as is.

A config that cannot be read (bad JSON, a bad regex, a rule missing `reason`) fails **closed**:
`pre-edit`, `pre-bash` and `gate` exit 2 with the error, `post-edit` reports it beside the tool
result. A typo in `rules.json` blocks edits until it is fixed; it never silently allows them.

`timeout` is capped at 3500 s (the hook's own budget is 3600 s; a hook that reaches its budget
is cancelled and renders no decision, which would read as green).

## bash.refuse (rung 2)

`pattern` is a Python regex tested against the whole command string. `selftest` is a command
that must match.

## paths.refuse (rung 2, on `Write` of a file that does not yet exist)

`glob` and `unless` (string or list) use the plugin's glob syntax below, matched against the
project-relative path. `selftest` is a path that must be refused.

## languages.<name>

`paths` / `exclude`: globs deciding which files the language owns; the first language whose
`paths` match and `exclude` doesn't wins. `roots`: manifest filenames; the nearest ancestor
holding one becomes `{root}` for `post` commands.

`refuse`: regexes tested per **added** line: `new_string` for Edit; for Write, every line of
`content` not already present in the file, so rewriting a file that carries an old violation is
not refused for the old line. `unless` (string or list) exempts a line. `selftest` and
`selftestAllowed` are one line each that must be refused / allowed.

`post`: commands run after a successful edit, from the project root. A command is a string or
`{run, failOnOutput, env, timeout}`. Non-zero exit fails; `failOnOutput` also fails on any
**stdout** (for `gofmt -l`, `prettier --list-different`); stderr never fails a check on its own
but is included in the report. Placeholders, all shell-quoted: `{file}` absolute path,
`{relfile}` project-relative, `{dir}` its directory, `{root}` nearest manifest dir, `{pkg}`
`./dir` relative to `{root}`.

Per-check `timeout` defaults to 60 s. The post-edit hook has 290 s in total; a check that
would start past that is reported as "not run", never silently skipped. `selftest` fails a
config whose timeouts add up to more than the budget.

## Glob syntax

The plugin's own, not gitignore and not Claude Code's `paths:` frontmatter:

| Token | Matches |
| :-- | :-- |
| `**/` | any directories, or none: `**/*.go` matches `main.go` and `a/b/c.go` |
| `**` | anything, across `/` |
| `*` | anything within one path segment |
| `?` | one character |
| `{a,b}` | either (one level; no nesting) |
| `[abc]` | one of the characters (a regex class: `[a-z]` works, `[!abc]` is not negation, use `[^abc]`) |

A bare `*.go` matches only at the root. `src/**` matches files under `src/`, not `src` itself.
The project is the git top level of the event's `cwd` (the worktree root inside a worktree), so
a Bash `cd` into a subdirectory does not change which config is read; `~/.claude` honours
`CLAUDE_CONFIG_DIR`.
When the skill mirrors a language's globs into a `rules/<lang>.md` `paths:` field, it writes the
`**/*.ext` form, which means the same thing in both.

## Output the hooks produce

| Event | On violation |
| :-- | :-- |
| pre-edit, pre-bash | `hookSpecificOutput.permissionDecision: "deny"` + reason (the call never runs) |
| post-edit | top-level `decision: "block"` + reason, attached to the tool result; the write stands |
| gate stop | top-level `decision: "block"` + reason; Claude continues |
| gate task | exit 2, reason on stderr; the task stays open |

Set `CLAUDE_RULES_DEBUG=/path/to/log` to append one line per event. Linux and macOS only:
paths are compared with `/`, the Bash hook does not fire for the PowerShell tool, and `python3`
must be on PATH.
