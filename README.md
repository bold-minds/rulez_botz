# rulez

Every rule Claude is under, about code or about replies, held by the harness instead of by prose.

The proof is `tests/verify.sh`: 142 black-box assertions that send synthetic hook events
through the real script, with no model in the loop. See [Prove it](#prove-it).

Claude Code reads `CLAUDE.md`; it does not obey it. The docs say so: "context, not enforced
configuration". This plugin puts each rule on the rung of the ladder where the client, not the
model, holds it:

| Rung | Mechanism | This plugin |
| :-- | :-- | :-- |
| 1 | `permissions.deny` | written by `/rulez:audit-rules -repo` (its first run in a repo) for rules that must hold with the plugin off |
| 2 | `PreToolUse` hook | `pre-edit` refuses forbidden added lines and forbidden new paths per language; `pre-bash` refuses forbidden commands |
| 3 | `Stop` / `TaskCompleted` hook | `gate` runs the repo's gate before Claude may stop or close a task, once per change to the tree; red blocks and says why |
| 4 | `PostToolUse` hook | `post-edit` runs the language's formatter / vet / lint on the touched file and attaches what failed |
| 5 | LSP plugin | the same first run installs the official code-intelligence plugin per language |
| 10 | `.claude/rules/<lang>.md` with `paths:` | the same first run writes the rules no regex can hold, scoped so they cost nothing otherwise |

One config file drives all of it. The hooks are generic; the config says what each language
forbids, checks, and gates. Full ladder and the docs it rests on: `references/ladder.md`.
Linux and macOS.

## Commands

Three commands. Without `-repo` they act on your rules (`~/.claude/rules.json`: every repo,
every session); with `-repo`, on this repo's (`<repo>/.claude/rules.json`).

| Command | What it does |
| :-- | :-- |
| `/rulez:add-rule [-repo] "use they/them for my pronouns"` | One rule, in your words. Classified onto the mechanism that holds it: a fact injected every session, a reply rule injected every prompt, a reply check judged after every answer, or a code rule (refuse, deny, check after edit, gate arm). Written, enabled, proven, one row printed, existing violations counted. |
| `/rulez:audit-rules [-repo] [apply]` | One table of every rule you're under: Rule, Grade (A+ to F, how reliably it holds today), Problem, Solution, Change, Improvement. With `apply`: asks once which rows to implement, writes them, deletes the ones nothing can check, one sync, one self-test, one live probe, the table again with the new grades. `-repo` in a repo with no config yet is the first run. |
| `/rulez:toggle-rule [-repo] [<id or words>] [on\|off]` | One rule off or on; always prints the new state. `-repo` with no id: this repo's whole config off or on for this machine (on = read the commands aloud, trust the file, self-test). |

All three are invoked by you; Claude never runs them on its own.

## Where a rule lands

| You say | Grade | Mechanism |
| :-- | :-- | :-- |
| "never sed -i" | A+ | the command is denied by the client, even with the plugin off, and refused with your reason |
| "ask me before any push" | A | a permission prompt: a human decides |
| "the reviewer never edits" | A | the tools are removed from that subagent |
| "no panic outside main" | A | the edit is refused before it lands |
| "don't edit generated/ by hand" | A- | a fast model judges the edit before it runs |
| "no type errors" | B+ | the language server reports after every edit |
| "gofmt clean" | B+ | runs after every edit to a Go file, failure attached to the result |
| "my pronouns are they/them" | B | injected every session; a fast model checks every reply |
| "answer in TLDR form" | B | injected every prompt; checked after every reply |
| "data.csv stays LF" | B | checked however the file changes, reported at the next stop |
| "tests green before done" | B | the repo's gate runs before Claude may stop or close a task |
| "prefer small functions" | D | one prose line, loaded only for that language |

Grades are how reliably the rule holds: A+ to F, defined in `references/plain-words.md`.
The full ladder with the docs each mechanism rests on: `references/ladder.md`. How a rule is
classified: `references/classify.md`.

## Install

```
claude plugin marketplace add bold-minds/rulez_botz
claude plugin install rulez@rulez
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
(`/rulez:toggle-rule -repo on` records its sha256 in `~/.claude/rules-trusted.json`). Until then the refuse
rules (regexes) apply and the commands are skipped with a notice. Any edit to the file revokes
trust. A user-scope config is yours and needs no trust step. Read a repo's `rules.json` as you
would its Makefile before enabling it; `enable` prints the commands first. Placeholders
(`{file}`, `{root}`, ...) are shell-quoted, so a file name cannot inject into a command.

## Prove it

```
python3 hooks/rules.py selftest       # every refuse rule fires on its selftest line; every tool exists; the gate is runnable; timeouts fit; trusted
tests/verify.sh                       # black-box: 142 assertions, synthetic hook events through the real script, no model
claude plugin eval . --scaffold --allow-tools Edit Write Read Glob   # live: Claude tries the forbidden edit and is refused
```

`selftest` checks the config in effect (the repo's, else yours) and fails when there is none.
CI runs it against `tests/selftest/rules.json` with `CLAUDE_CONFIG_DIR=tests/selftest`.

Mutants killed by `tests/verify.sh`, one line each, listed in the CHANGELOG: 34/34 as of
0.5.0 (`RULES_PY=<mutant> tests/verify.sh`; no mutation script ships). A crash in the script is a
killed mutant too: every failure fails closed.

`claude plugin eval` runs each case in a sandbox with only the plugin loaded; the case's own
scaffold writes the `rules.json` it tests against. It proves the plugin's hooks fire in a live
session; `selftest` and `verify.sh` prove a config. Eval numbers in the CHANGELOG say how many
runs and arms they came from.

## What it does not do

- Undo a write. `PostToolUse` cannot; the edit stands and Claude is told what failed.
- Catch a file rewritten by a Bash command, unless the file is listed under `watch`; then its
  check runs and a failure is reported at the next stop.
- Invent a gate or a threshold. The repo's gate is the gate; its thresholds are the repo's.
- Turn judgment into regex. Rules that need judgment stay prose and the coverage table says so.
- Refuse what a regex on one line cannot see. "No comments" with the catalog pattern catches `//`
  at a line start or after whitespace and `/*`; it does not parse Go.
