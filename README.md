# enforce

Language-specific coding rules as harness enforcement, not prose.

Claude Code reads `CLAUDE.md`; it does not obey it. The docs say so: "context, not enforced
configuration". This plugin puts each rule on the rung of the ladder where the client, not the
model, holds it:

| Rung | Mechanism | This plugin |
| :-- | :-- | :-- |
| 1 | `permissions.deny` | written by the `configure` skill for rules that must hold with the plugin off |
| 2 | `PreToolUse` hook | `pre-edit` refuses forbidden text and paths per language; `pre-bash` refuses forbidden commands |
| 3 | `Stop` / `TaskCompleted` hook | `gate` runs the repo's gate before Claude may say done or close a task |
| 4 | `PostToolUse` hook | `post-edit` runs the language's formatter / vet / lint on the touched file and reports back |
| 5 | LSP plugin | `configure` installs the official code-intelligence plugin per language |
| 10 | `.claude/rules/<lang>.md` with `paths:` | `configure` writes the rules no regex can hold, scoped so they cost nothing otherwise |

One config file drives all of it. The hooks are generic; the config says what each language
forbids, checks, and gates. Full ladder and the docs it rests on:
`skills/configure/references/ladder.md`.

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
      "refuse": [{ "pattern": "^\\s*//", "unless": "^\\s*//go:", "reason": "No comments in Go.", "selftest": "// x", "selftestAllowed": "//go:embed f" }],
      "post": [{ "run": "gofmt -l {file}", "failOnOutput": true }, "cd {root} && go vet {pkg}"]
    }
  }
}
```

Schema: `skills/configure/references/enforce-json.md`. Per-language catalogs of checks and
common refuse rules: `skills/configure/references/languages/`.

## Prove it

```
python3 hooks/enforce.py selftest     # every refuse rule fires on its selftest line; every tool exists; the gate is runnable
tests/verify.sh                       # black-box: synthetic hook events through the real script, 23 assertions, no model
claude plugin eval . --scaffold --allow-tools Edit Write Read   # live: Claude tries the forbidden edit and is refused
```

`claude plugin eval` runs in an empty sandbox with no project `.claude/` loaded, so it proves
the plugin's hooks, not a repo's config; `selftest` and `verify.sh` cover that side.

## What it does not do

- Undo a write. `PostToolUse` cannot; the edit stands and Claude is told what failed.
- Catch a file rewritten by a Bash command. Add a `FileChanged` hook for named files if you need that.
- Invent a gate or a threshold. The repo's gate is the gate; its thresholds are the repo's.
- Turn judgment into regex. Rules that need judgment stay prose and the coverage table says so.
