---
name: audit-rules
description: >
  Every rule Claude is under, at both scopes: id, kind, the mechanism that holds it, on or
  off, self-tested or not; then the prose rules in CLAUDE.md that could move up. With apply:
  asks once, then implements the chosen rows, one sync, one self-test, the table again with
  the new grades. With -repo in a repo that has no rules.json yet: the first run, which finds
  the repo's rules, asks one round, writes the bundle, enables, and prints the coverage table.
disable-model-invocation: true
argument-hint: "[-repo] [apply] [report-only] [languages...]"
allowed-tools:
  - Read
  - Glob
  - Grep
  - "Bash(python3 *)"
  - "Bash(claude plugin *)"
  - "Bash(git status *)"
  - "Bash(git ls-files *)"
  - "Bash(grep *)"
  - "Bash(ls *)"
  - "Bash(cat *)"
  - Write
  - Edit
  - AskUserQuestion
---

# /rulez:audit-rules [-repo]

## The audit (default, and `-repo` when a config exists)

Read `${CLAUDE_PLUGIN_ROOT}/references/plain-words.md` first: every table cell uses its
phrases, never a rung number, hook name, or field name.

1. `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" list` and `selftest` (project config when
   present, else user). Keep their output for yourself; do not paste it.
2. Read **everything that already enforces**, before any prose: `~/.claude/settings.json`
   and the project's `.claude/settings.json` and `settings.local.json`, their `hooks` (open
   every script they name and read what it refuses or checks) and their `permissions.deny` /
   `ask`. A rule a PreToolUse command hook already refuses is an A today, not an F, whatever
   CLAUDE.md says beside it. Then read `~/.claude/CLAUDE.md`, the project's `CLAUDE.md`,
   `.claude/rules/*.md`, and the configs from step 1. Every "always" / "never" / "must"
   sentence is a rule; grade it by the strongest thing that holds it today.
3. Print **one table**, one row per rule, in the user's own shortened words:
   **Rule | Grade | Problem | Solution | Change | Improvement**. Grade and Improvement are a
   letter, A to F, from plain-words.md. Problem, Solution and Change are the fixed phrases
   from plain-words.md: same situation, same words, every row. Decide the Improvement with
   `${CLAUDE_PLUGIN_ROOT}/references/classify.md`. No commands in the table. Move nothing.
   A rule that is checkable only when reworded gets Solution `reword, then <solution>`; list
   each rewording under the table, one line: old → new.
4. Close with one line: N rules can improve, M are at their best, K to delete. Nothing else,
   unless `apply` was given.

## `apply`: implement the table

With `apply` in the arguments, after the table ask **once** with `AskUserQuestion`: apply all
rows, pick rows (multi-select, each row a choice), or none. Then, for the chosen rows:

1. Rows with a Solution other than `none` / `delete it`: write the entry into `rules.json`
   (the scope the row belongs to; `-repo` rows into the repo's, the rest into the user's), the
   user's wording as `rule` / `reason`, the rewording where the table said `reword`, an `id`,
   and for code rules a `selftest` line. Follow `${CLAUDE_PLUGIN_ROOT}/references/classify.md`
   for the entry shape. Do not print each entry; count them.
2. Rows with `delete it`: remove the sentence from the file it lives in (CLAUDE.md, a memory
   file). Show the exact lines removed, before and after, in one diff block.
3. Rows that moved: replace the sentence in its old file with one line, "held by rules.json:
   <id>", so the file stops carrying a rule the harness now holds. Same diff block.
4. Once, at the end: `rules.py enable` for a repo config (print its commands first) or
   `rules.py sync` for the user's; then `rules.py selftest`, output verbatim, fixed until PASS.
5. One live probe of one refuse or deny rule; show the refusal.
6. Print the table again with Grade set to the new grade and Problem / Solution / Change /
   Improvement recomputed. Every row that was applied should now read `none`, `none`, `none`,
   and the same grade twice. Close with: N applied, K deleted, M left as they were.

Never apply a row the user did not choose. Never delete a sentence the table did not mark
`delete it`.

## The first run (`-repo`, no `.claude/rules.json` yet)

Runs once per repo. After it, rules arrive one at a time through `/rulez:add-rule -repo`;
never run this again for a single rule. `report-only` stops after the audit table.

Read `${CLAUDE_PLUGIN_ROOT}/references/ladder.md` first. Every rule gets a rung, and the
coverage table at the end names it. When the ask is a behaviour or a workflow rather than a
rule, decide what to make with `${CLAUDE_PLUGIN_ROOT}/references/what-to-create.md` first.

## 0. Scope

Project: `<repo>/.claude/rules.json`, `<repo>/.claude/rules/<lang>.md`,
`<repo>/.claude/settings.json`. Applies to this repo and everyone who clones it. For code
rules a project config wins wholly over `~/.claude/rules.json`; behaviour rules from both
apply. The plugin's hooks are already registered wherever the plugin is installed; this skill
only writes the config they read.

## 1. Audit what is there

Read and classify what already exists at the chosen scope, and at the other if present:

- An existing `rules.json` first: print its `gate.command` and every `post` command verbatim.
  Those run on this machine once enabled, and Claude Code's trust dialog does not list them.
  Run nothing before the user has seen them.
- `CLAUDE.md`, `.claude/CLAUDE.md`, `CLAUDE.local.md`, `.claude/rules/*.md`: every "always" /
  "never" / "must" sentence is a rule on the **prose** rung today.
- `.claude/settings.json` and `settings.local.json`: `permissions.deny/ask`, `hooks`,
  `enabledPlugins`.
- Existing gate: `scripts/gate.sh`, `Makefile` targets named `check|lint|test|gate|verify`,
  `lefthook.yml` / `.pre-commit-config.yaml` / `.husky`, CI jobs. Candidates, not the answer:
  what exists in a repo is evidence of what someone did, not of what is right.
- Linters configured: `.golangci.yml`, `eslint.config.*`, `.prettierrc*`, `biome.json`,
  `ruff.toml` / `pyproject.toml [tool.ruff]`, `tsconfig.json`. A check is offered only if its
  config or binary is present.
- Installed LSP plugins: `claude plugin list --json`, look for `*-lsp@claude-plugins-official`,
  and whether each binary is on PATH.

Print the audit as a table: rule → where it lives today → rung today. This is the "before".
With `report-only`, stop here.

## 2. Detect languages

Count files per language with `git ls-files`: `**/*.go`, `**/*.{ts,tsx}`, `**/*.svelte`,
`**/*.py`, `**/*.rs`, ... Ignore `vendor/`, `node_modules/`, generated directories. Offer only
languages with files, plus any the user names. For each, load
`${CLAUDE_PLUGIN_ROOT}/references/languages/<lang>.md`.

## 3. Ask, once

One `AskUserQuestion` round (multi-select where sensible), nothing more. If the session cannot
ask, print the same round as numbered text with a default per item and stop.

1. Which detected languages to enforce.
2. For each language, which checks: catalog defaults pre-selected; anything whose binary is
   missing shown as unavailable, not dropped silently.
3. Which prose rules from the audit to promote, and to which rung. Offer only rules a `refuse`
   regex, a `paths` glob, a Bash pattern, or a check command can hold; the rest stays prose and
   is said so.
4. The gate and every existing check: **keep**, **replace** with the catalog default, or
   **drop**. Default to keep only when the user has said the repo's practice is sound. For a
   kept gate: its env (e.g. `GATE_BASE=origin/main` for delta mode) and how long it takes
   (ask; if unknown, time one run). Under two minutes: Stop and TaskCompleted. Over: TaskCompleted
   only, or a fast subset on Stop with the full run left to CI, and say which. Never propose
   thresholds; whoever owns the gate owns those.
5. Which CLAUDE.md sentences to replace with a pointer once a hook, deny rule, or gate holds
   them. Deleting is part of this round, not a second question later.

If the user has already given all of this in the prompt, skip the question.

## 4. Write the bundle

1. **`rules.json`** at the scope. Schema: `${CLAUDE_PLUGIN_ROOT}/references/rules-json.md`.
   Every `refuse` rule carries a `selftest` line (and `selftestAllowed` when it has `unless`).
   The reason text is the user's own wording.
2. **`rules/<lang>.md`** with `paths:` in the `**/*.ext` form, for the rules that stay prose.
   Under 40 lines. Do not restate what a hook enforces; say "comments are refused by the
   pre-edit hook" so Claude knows why an edit bounced.
3. **`settings.json` deny rules** for anything that must hold with the plugin off: read the
   file, add to `permissions.deny`, write it back otherwise unchanged. Typical:
   `Bash(sed -i *)`, `Bash(perl -i *)`, `Bash(git push --force *)`. Say which landed here and
   why: deny is enforced by the client regardless of hooks.
4. **LSP plugins**: install `<lang>-lsp@claude-plugins-official` where missing; check the
   binary is on PATH; if not, print its install command and mark the rung pending.
5. **Trim CLAUDE.md** as chosen in step 3. Never delete a rule with no mechanical home.

## 5. Enable and prove

Print every `post` and `gate` command once more, then:

```
python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" enable
python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" selftest
```

Output verbatim. Fix and rerun until PASS; a SKIP is a rule with no `selftest` line, reported
as unproven. Then one live probe per rung that has one: attempt the edit a `refuse` rule
forbids, run the command a `bash.refuse` forbids; show the refusals. Do not probe the gate by
breaking the tree.

## 6. Coverage table

One row per rule, none missing, in the words of
`${CLAUDE_PLUGIN_ROOT}/references/plain-words.md`:

| Rule | Grade | Held by | Proof |
| :-- | :-- | :-- | :-- |
| no `//` or `/*` comments in Go | A | blocked before it happens | self-test passed; tried it live, refused |
| gofmt clean | B | checked after each edit to a Go file | self-test found gofmt |
| gate green before done | B | "done" blocked until it passes | self-test found scripts/gate.sh |
| table names are snake_case | D | read when a Go file is open, can be forgotten | none |

Nothing is approved on a summary; the table is the summary.

## Rules of the room

- Never write a rung the docs call advisory as if it were enforcement.
- Never add a threshold the user did not rule on.
- One config file, one script, readable in five minutes. A rule that needs more machinery
  than a regex or a command gets a dedicated hook proposed, and stops there.
- One gate. Kept: untouched. Replaced: a catalog command, never a script this skill invents.
- **Replacing a standard on code that does not meet it is two jobs, and this skill does one.**
  New code is held now: `refuse` on added lines, `post` on the touched file, the gate in delta
  mode (`GATE_BASE`, `--new-from-rev` / `--new-from-merge-base`). Old code is brought up
  later under behavioural tests written first (black box, public surface, one scenario each).
  Record it in the table as "held by characterization tests, not yet by the standard" and hand
  the test-writing to the coding pipeline. Never absolute mode on a backlog.
- Don't touch `~/.claude` in project scope, or the repo in user scope.
