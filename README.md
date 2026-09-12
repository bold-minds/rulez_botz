# enforce

Language-specific coding rules as harness enforcement, not prose.

Claude Code reads `CLAUDE.md`; it does not obey it. The docs say so: "context, not enforced
configuration". This plugin puts each rule on the rung of the ladder where the client, not the
model, holds it:

| Rung | Mechanism | This plugin |
| :-- | :-- | :-- |
| 1 | `permissions.deny` | written by the `configure` skill for rules that must hold with the plugin off |
| 2 | `PreToolUse` hook | `pre-edit` refuses forbidden added lines and forbidden new paths per language; `pre-bash` refuses forbidden commands |
| 3 | `Stop` / `TaskCompleted` hook | `gate` runs the repo's gate before Claude may stop or close a task, once per change to the tree; a red gate blocks the stop and tells Claude why |
| 4 | `PostToolUse` hook | `post-edit` runs the language's formatter / vet / lint on the touched file and attaches what failed to the tool result |
| 5 | LSP plugin | `configure` installs the official code-intelligence plugin per language |
| 10 | `.claude/rules/<lang>.md` with `paths:` | `configure` writes the rules no regex can hold, scoped so they cost nothing otherwise |

One config file drives all of it. The hooks are generic; the config says what each language
forbids, checks, and gates. Full ladder and the docs it rests on:
`skills/configure/references/ladder.md`. Linux and macOS.

## Install

```
claude plugin marketplace add /path/to/enforce      # or the git URL once pushed
claude plugin install enforce@enforce
```

Then, in a repo:

```
/enforce:configure project        # this repo: its gate, its rulings
/enforce:configure user go        # every Go file on this machine
```

The skill audits what is already in `.claude/` and `CLAUDE.md`, detects languages, asks one
round of questions, writes `enforce.json` (+ `rules/*.md`, deny rules, LSP plugins), runs the
self-test, and ends with a coverage table: every rule, its mechanism, its rung, and what proved it.

## The config

`.claude/enforce.json` in the repo, else `~/.claude/enforce.json`:

```json
{
  "gate": { "command": "scripts/gate.sh", "env": { "GATE_BASE": "origin/main" }, "on": ["stop", "task"] },
  "bash": { "refuse": [{ "pattern": "\\bsed\\s+(-[a-zA-Z]*i|--in-place)", "reason": "No in-place edits; use the Edit tool.", "selftest": "sed -i s/a/b/ f" }] },
  "languages": {
    "go": {
      "paths": ["**/*.go"], "roots": ["go.mod"],
      "refuse": [{ "pattern": "(^|\\s)//|/\\*", "unless": "^\\s*//go:", "reason": "No comments in Go.", "selftest": "x := 1 // why", "selftestAllowed": "//go:embed f" }],
      "post": [{ "run": "gofmt -l {file}", "failOnOutput": true, "timeout": 30 }, { "run": "cd {root} && go vet {pkg}", "timeout": 90 }]
    }
  }
}
```

Schema: `skills/configure/references/enforce-json.md`. Per-language catalogs of checks and
common refuse rules: `skills/configure/references/languages/`.

## Security

`enforce.json` is code the repo runs on your machine: `post` and `gate` commands execute through
`sh -c`. So a project config's commands run only after you have trusted that exact file:

```
python3 hooks/enforce.py trust      # from the repo; records the file's sha256 in ~/.claude/enforce-trusted.json
```

Until then the refuse rules (regexes) apply and the commands are skipped with a notice in the
transcript and at session start. Any edit to the file revokes trust. A user-scope config
(`~/.claude/enforce.json`) is yours and needs no trust step. Read a repo's `enforce.json` as you
would its Makefile before trusting it; the `configure` skill prints the commands before it asks.
Placeholders (`{file}`, `{root}`, ...) are shell-quoted, so a file name cannot inject into a
command.

Every session starts with one line: which config loaded, how many rules, trusted or not. If the
line is missing, the plugin is not running.

## Prove it

```
python3 hooks/enforce.py selftest     # every refuse rule fires on its selftest line; every tool exists; the gate is runnable; timeouts fit the budget
tests/verify.sh                       # black-box: 76 assertions, synthetic hook events through the real script, no model
claude plugin eval . --scaffold --allow-tools Edit Write Read Glob   # live: Claude tries the forbidden edit and is refused
```

Mutants killed by `tests/verify.sh`, each a one-line change to a copy of `enforce.py`: the
list is in the CHANGELOG. 25/25 across two review rounds. A crash in the script is a killed
mutant too: every failure fails closed.

`claude plugin eval` runs each case in a sandbox with only the plugin loaded; the case's own
scaffold writes the `enforce.json` it tests against. It proves the plugin's hooks fire in a live
session; `selftest` and `verify.sh` prove a config. Eval numbers in the CHANGELOG say how many
runs and arms they came from.

## What it does not do

- Undo a write. `PostToolUse` cannot; the edit stands and Claude is told what failed.
- Catch a file rewritten by a Bash command. Add a `FileChanged` hook for named files if you need that.
- Invent a gate or a threshold. The repo's gate is the gate; its thresholds are the repo's.
- Turn judgment into regex. Rules that need judgment stay prose and the coverage table says so.
- Refuse what a regex on one line cannot see. "No comments" with the catalog pattern catches `//`
  at a line start or after whitespace and `/*`; it does not parse Go.
