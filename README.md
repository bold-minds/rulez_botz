# rules

Rules about how code is written, held by the harness instead of by prose.

Claude Code reads `CLAUDE.md`; it does not obey it. The docs say so: "context, not enforced
configuration". This plugin puts each rule on the rung of the ladder where the client, not the
model, holds it:

| Rung | Mechanism | This plugin |
| :-- | :-- | :-- |
| 1 | `permissions.deny` | written by `audit-repo` for rules that must hold with the plugin off |
| 2 | `PreToolUse` hook | `pre-edit` refuses forbidden added lines and forbidden new paths per language; `pre-bash` refuses forbidden commands |
| 3 | `Stop` / `TaskCompleted` hook | `gate` runs the repo's gate before Claude may stop or close a task, once per change to the tree; red blocks and says why |
| 4 | `PostToolUse` hook | `post-edit` runs the language's formatter / vet / lint on the touched file and attaches what failed |
| 5 | LSP plugin | `audit-repo` installs the official code-intelligence plugin per language |
| 10 | `.claude/rules/<lang>.md` with `paths:` | `audit-repo` writes the rules no regex can hold, scoped so they cost nothing otherwise |

One config file drives all of it. The hooks are generic; the config says what each language
forbids, checks, and gates. Full ladder and the docs it rests on: `references/ladder.md`.
Linux and macOS.

## Commands

| Command | What it does |
| :-- | :-- |
| `/rules:audit-repo [project\|user]` | First run. Finds every rule that exists, detects languages, asks one round, writes `rules.json` + rules files + deny rules, enables, self-tests, prints the coverage table. `report-only` stops after the audit. |
| `/rules:add-rule "no panic outside main"` | One rule, in your words: classify on the ladder, write one entry, enable, self-test, probe once, print the row, count existing violations. |
| `/rules:enable` | Read the config's commands aloud, trust the file's hash, self-test. Nothing runs before this. Also clears a disable. |
| `/rules:disable` | Every hook a no-op for this repo on this machine. File untouched. |

All four are invoked by you; Claude never runs them on its own.

## Install

```
claude plugin marketplace add /path/to/rules      # or the git URL once pushed
claude plugin install rules@rules
```

Every session then starts with one line: which config loaded, how many rules, enabled and
trusted or not. If the line is missing, the plugin is not running.

## The config

`.claude/rules.json` in the repo, else `~/.claude/rules.json`:

```json
{
  "gate": { "command": "scripts/gate.sh", "env": { "GATE_BASE": "origin/main" }, "on": ["task"] },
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

Schema: `references/rules-json.md`. Per-language catalogs: `references/languages/`.

## Security

`rules.json` is code the repo runs on your machine: `post` and `gate` commands execute through
`sh -c`. So a project config's commands run only after you have enabled that exact file
(`/rules:enable` records its sha256 in `~/.claude/rules-trusted.json`). Until then the refuse
rules (regexes) apply and the commands are skipped with a notice. Any edit to the file revokes
trust. A user-scope config is yours and needs no trust step. Read a repo's `rules.json` as you
would its Makefile before enabling it; `enable` prints the commands first. Placeholders
(`{file}`, `{root}`, ...) are shell-quoted, so a file name cannot inject into a command.

## Prove it

```
python3 hooks/rules.py selftest       # every refuse rule fires on its selftest line; every tool exists; the gate is runnable; timeouts fit; trusted
tests/verify.sh                       # black-box: 82 assertions, synthetic hook events through the real script, no model
claude plugin eval . --scaffold --allow-tools Edit Write Read Glob   # live: Claude tries the forbidden edit and is refused
```

Mutants killed by `tests/verify.sh`, one line each, listed in the CHANGELOG: 27/27. A crash
in the script is a killed mutant too: every failure fails closed.

`claude plugin eval` runs each case in a sandbox with only the plugin loaded; the case's own
scaffold writes the `rules.json` it tests against. It proves the plugin's hooks fire in a live
session; `selftest` and `verify.sh` prove a config. Eval numbers in the CHANGELOG say how many
runs and arms they came from.

## What it does not do

- Undo a write. `PostToolUse` cannot; the edit stands and Claude is told what failed.
- Catch a file rewritten by a Bash command. Add a `FileChanged` hook for named files if you need that.
- Invent a gate or a threshold. The repo's gate is the gate; its thresholds are the repo's.
- Turn judgment into regex. Rules that need judgment stay prose and the coverage table says so.
- Refuse what a regex on one line cannot see. "No comments" with the catalog pattern catches `//`
  at a line start or after whitespace and `/*`; it does not parse Go.
