---
name: configure
description: >
  Turn a repo's (or a user's) coding rules into harness enforcement instead of prose. Use when the
  user wants Claude to always run specific checks, follow language-specific rules (Go, TypeScript,
  Svelte, Python, ...), refuse certain edits or commands, or gate "done" on a test/lint command; or
  asks to set up, audit, strengthen, or verify hooks, deny rules, LSP plugins, or .claude/rules for a
  project. Trigger on: "enforce", "make Claude always", "stop Claude from", "coding standards",
  "quality gate", "hooks for Go/TS", "set up .claude for this repo", "audit my Claude config".
argument-hint: "[project|user] [languages...]  |  add \"<rule>\""
allowed-tools:
  - Read
  - Glob
  - Grep
  - "Bash(python3 *)"
  - "Bash(claude plugin *)"
  - "Bash(git status *)"
  - "Bash(git ls-files *)"
  - "Bash(ls *)"
  - "Bash(cat *)"
  - Write
  - Edit
  - AskUserQuestion
---

# enforce: configure

Produce a bundle that makes the rules hold whether or not Claude remembers them, ranked by how
hard the harness enforces each one. Prose is the last resort, not the first.

Read `references/ladder.md` first. Every rule you place gets a rung on that ladder, and the
coverage table at the end names the rung. When the ask is a behaviour or a workflow rather
than a rule ("Claude should review X before Y", "watch the build"), decide what to make with
`references/what-to-create.md` before touching a file.

## 0. Scope

Two scopes, decided before anything is written. Take it from `$ARGUMENTS` if given, else ask.

| Scope | Config the hooks read | Rules files | Deny rules | Applies to |
| :-- | :-- | :-- | :-- | :-- |
| `project` | `<repo>/.claude/enforce.json` | `<repo>/.claude/rules/<lang>.md` | `<repo>/.claude/settings.json` | this repo, everyone who clones it |
| `user` | `~/.claude/enforce.json` | `~/.claude/rules/<lang>.md` | `~/.claude/settings.json` | every Go/TS/... file on this machine, in any repo |

A project config wins wholly over the user config when both exist; they don't merge. "Anything
that is true for every Go file I ever touch" is `user`. "This repo's gate, this repo's rulings" is
`project`. Both can coexist: user for the language, project for the repo.

The plugin's hooks are already registered wherever the plugin is installed; this skill only
writes the config they read. No settings.json hook entries are generated.

## 1. Audit what is there

Before proposing anything, read and classify what already exists at the chosen scope, and at
the other scope if it is present:

- An existing `enforce.json` first, and print its `gate.command` and every `post` command
  verbatim: those run on this machine the moment a matching file is edited, and Claude Code's
  trust dialog does not list them. Do not run selftest, or anything else, before the user has
  seen them.
- `CLAUDE.md`, `.claude/CLAUDE.md`, `CLAUDE.local.md`, `.claude/rules/*.md`: every "always" /
  "never" / "must" sentence is a candidate rule currently on the **prose** rung.
- `.claude/settings.json` and `settings.local.json`: `permissions.deny/ask` (rung: deny),
  `hooks` (rung: hook), `enabledPlugins`.
- Existing gate: `scripts/gate.sh`, `Makefile` targets named `check|lint|test|gate|verify`,
  `lefthook.yml` / `.pre-commit-config.yaml` / `.husky`, CI workflow jobs. These are gate
  candidates, not the answer: the user decides in step 3 whether each is kept, replaced by the
  catalog default, or dropped. What exists in a repo is evidence of what someone did, not of
  what is right.
- Linters already configured: `.golangci.yml`, `eslint.config.*`, `.prettierrc*`, `biome.json`,
  `ruff.toml`/`pyproject.toml [tool.ruff]`, `tsconfig.json`. A check is only offered if its
  config or binary is present; a check that would run against nothing is not offered.
- Installed LSP plugins: `claude plugin list --json` (look for `*-lsp@claude-plugins-official`).

Print the audit as a table: rule → where it lives today → rung today. This is the "before".

## 2. Detect languages

Count files per language with `git ls-files` (fall back to Glob): `**/*.go`, `**/*.{ts,tsx}`,
`**/*.svelte`, `**/*.py`, `**/*.rs`, ... Ignore `vendor/`, `node_modules/`, generated
directories. Offer only languages with files, plus any the user names.

For each detected language load `references/languages/<lang>.md`. It lists the checks that exist
for that language, the command for each, what it needs on disk, and its default rung.

## 3. Ask, once

One `AskUserQuestion` round (multi-select where sensible), nothing more:

1. Which detected languages to enforce.
2. For each language, which checks: the catalog's defaults are pre-selected; anything that needs
   a binary not on PATH is shown as unavailable, not silently dropped.
3. Which prose rules from the audit to promote, and to which rung. Offer only rules that can be
   expressed as a `refuse` regex, a `paths` glob, a Bash pattern, or a check command. A rule that
   cannot be checked mechanically stays prose and is said so.
4. The gate and every existing check found in the audit: **keep**, **replace** with the
   catalog default for that language, or **drop**. Default to keep only when the user has said
   the repo's practice is sound; otherwise show the catalog default beside the existing one
   and let them choose. For a kept gate: its env (e.g. `GATE_BASE=origin/main` for delta mode)
   and how long it takes (ask; if unknown, time one run before writing the config). Under
   two minutes: Stop and TaskCompleted. Over two minutes: TaskCompleted only, or a fast subset
   on Stop with the full run left to CI, and say which was chosen. A slow gate on Stop is the
   first thing a user deletes, and with it rung 3. Never propose thresholds; whoever owns the
   gate owns those.
5. Which CLAUDE.md sentences to replace with a pointer once a hook, deny rule, or gate holds
   them (step 4.5). Deleting is part of this one round, not a second question later.

If the user has already given all of this in the prompt, skip the question.

## 4. Write the bundle

In this order. Every file is plain and readable; nothing is minified or generated opaque.

1. **`enforce.json`** at the scope. Schema: `references/enforce-json.md`. Every `refuse` rule
   carries a `selftest` line (and `selftestAllowed` when it has an `unless`) so the self-test can
   prove it fires. Copy the reason text from the user's own rule wording.
2. **`rules/<lang>.md`** with `paths:` frontmatter in the `**/*.ext` form (the one form that
   means the same in Claude's `paths:` and in `enforce.json`), for the rules
   that stay prose (the ones no regex can hold: naming, structure, "prefer X"). Keep each under
   40 lines. Do not restate what a hook already enforces; say instead "comments are refused by
   the pre-edit hook" so Claude knows why an edit bounced.
3. **`settings.json` deny rules** for anything that must hold even if the plugin is disabled or
   its hook misfires: read the existing file, add to `permissions.deny`, write it back unchanged
   otherwise. Typical: `Bash(sed -i *)`, `Bash(perl -i *)`, `Bash(git push --force *)`,
   `Edit(<generated dir>/**)`. Say which rules landed here and why (deny is enforced by the
   client regardless of hooks; a hook `if:` filter is best-effort by the docs' own statement).
4. **LSP plugins**: for each language with an official code-intelligence plugin not yet installed,
   run `claude plugin install <name>@claude-plugins-official` and check the binary
   (`gopls`, `typescript-language-server`, `pyright-langserver`, ...) is on PATH; if not, print
   the install command for the binary and mark the rung as pending.
5. **Trim CLAUDE.md**: for every prose rule now held by a hook, deny rule, or gate, and that
   the user chose in step 3, replace the sentence with a one-line pointer ("enforced: see
   .claude/enforce.json"). Never delete a rule that did not get a mechanical home.

## 5. Prove it

For a project-scope config, the commands it declares run on this machine only after the user
has trusted the file. Print every `post` and `gate` command once more, then record the hash:

```
python3 "${CLAUDE_PLUGIN_ROOT}/hooks/enforce.py" trust
```

Any later edit to the file revokes trust until `trust` runs again. Then run the self-test and
show its output verbatim:

```
python3 "${CLAUDE_PLUGIN_ROOT}/hooks/enforce.py" selftest
```

It exits 1 on any FAIL. Fix and rerun until PASS; a SKIP means a rule has no `selftest` line
and is reported as unproven, not as passing.

Then one live probe per rung that has one, in the real session, so the user sees the harness
refuse: attempt the edit a `refuse` rule forbids (expect the PreToolUse denial), run the Bash
command a `bash.refuse` forbids (expect the denial). Do not probe the gate by breaking the tree.

## 6. Coverage table

The deliverable. One row per rule the user asked for, numbered, no rule missing:

| # | Rule | Mechanism | Rung | Proven by |
| :-- | :-- | :-- | :-- | :-- |
| 1 | No `//` or `/*` comments in Go (regex, not a parser) | `languages.go.refuse` | PreToolUse deny | selftest + live probe |
| 2 | gofmt clean | `languages.go.post` | PostToolUse block | selftest (binary), first edit |
| 3 | Gate green before done | `gate` | Stop block / TaskCompleted exit 2 | selftest (command exists) |
| 4 | Table names are snake_case | `rules/go.md` | prose (paths-scoped) | none: not mechanical |

Rows on the prose rung say so plainly. Nothing is approved on a summary; the table is the
summary.

## Adding one rule later: `add "<the rule in the user's words>"`

The full pass above is for setup. When a config already exists and the user wants one more
rule, do this instead, without re-auditing:

1. **Classify.** Put the rule on the ladder and say which rung in one line: text a regex can
   refuse on an added line → `languages.<lang>.refuse`; a path that must never be created →
   `paths.refuse`, plus a `permissions.deny` if it must hold with the plugin off; a command →
   `bash.refuse` plus deny; "the file must pass X" → `post`; "must be true before done" → an
   arm of the existing gate, not a new gate; anything that needs judgment → a line in
   `rules/<lang>.md`, and say it is prose.
2. **Write one entry.** The user's wording is the `reason` Claude will read when refused. Add
   a `selftest` line, and `unless` + `selftestAllowed` for the obvious exception if there is
   one. Touch nothing else in the file.
3. **Re-trust, self-test.** The file changed, so trust is revoked: run `trust`, then
   `selftest`, and show the output.
4. **Probe once.** Attempt the forbidden thing in the live session; show the refusal.
5. **One-row coverage table.** Rule, mechanism, rung, proof.
6. **Existing violations.** Count them (`grep -c` or the check run over the tree) and say the
   number. They are not enforced against: new code is held now, old code is brought up under
   behavioural tests later. Never widen the gate to absolute mode for a new rule.

If the rule cannot be held by any rung above prose, say so before writing anything, and
offer the prose line as the whole result.

## Rules of the room

- Never write a rung the docs call advisory as if it were enforcement. Prose is prose.
- Never add a threshold (coverage %, mutation %) the user did not rule on; the gate owns those.
- One config file, one script, readable in five minutes. If a rule needs more machinery than a
  regex or a command, it does not belong in enforce.json; propose a dedicated hook and stop.
- One gate. If the user keeps the repo's, do not wrap it, rename it, or add a second one; if
  they replace it, the replacement is a command they can run by hand from the catalog, not a
  script this skill invents.
- **Replacing a standard on code that does not meet it is two jobs, and this skill does one.**
  New code is held to the new standard at once: `refuse` judges added lines, `post` checks the
  touched file, and the gate runs in delta mode (`GATE_BASE=<base ref>`,
  `golangci-lint --new-from-rev <base>`), so an edit is red only for what it adds or touches.
  The old code is not enforced against; it is brought up to the standard later, under
  behavioural tests written around what exists first (black box, through the public surface,
  one scenario each) so the refactor can be shown to change nothing observable. Write the
  delta-mode config; record in the coverage table that existing code is "held by
  characterization tests, not yet by the standard"; and hand the test-writing to the coding
  pipeline. Never configure absolute mode on a repo with a backlog: every edit would be red for
  someone else's code, and "gate green" would stop meaning anything.
- Do not touch `~/.claude` when the scope is `project`, or the repo when the scope is `user`.
