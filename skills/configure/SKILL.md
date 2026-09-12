---
name: configure
description: >
  The standing way a rule about how code is written becomes something Claude cannot skip. Use it
  every time a rule appears: "from now on", "never again", "always run", "stop doing", "new rule",
  "we don't do X here", a review comment that should never recur, a ruling. Each rule is
  classified on the enforcement ladder, written as one entry the harness holds (refuse, deny,
  check, gate) or, when nothing mechanical can hold it, as one prose line that is labelled as
  such; then proven. The first run in a repo does the same for every rule that already exists.
  Also: "audit my Claude config", "set up .claude for this repo", "hooks for Go/TS".
disable-model-invocation: true
argument-hint: "\"<rule in your words>\"  |  first-run [project|user]  |  audit"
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

# enforce: configure

A rule about how code is written arrives one at a time, in conversation, for as long as the
repo lives. This skill is where each one goes. It is not a setup wizard; the setup is the
first run, when there are many rules at once.

Read `references/ladder.md` first. Every rule gets a rung on that ladder, and the row you
print at the end names the rung. When the ask is a behaviour or a workflow rather than a
rule ("review X before Y", "watch the build"), decide what to make with
`references/what-to-create.md` before touching a file.

## The loop: one rule

Runs when the user invokes it with the rule: `/enforce:configure "<rule>"`. Never on its own.

1. **Say it back in one line**, in the user's words. That line is the `reason` Claude will read
   when refused, and the row in the ledger.
2. **Classify.** Which rung, in one line, and why: text a regex can refuse on an added line →
   `languages.<lang>.refuse`; a path that must never be created → `paths.refuse`, plus a
   `permissions.deny` if it must hold with the plugin off; a command → `bash.refuse` plus
   deny; "the file must pass X" → `post`; "must be true before done" → an arm of the existing
   gate, never a new gate; judgment → one line in `rules/<lang>.md`, labelled prose. If nothing
   above prose can hold it, say so before writing anything.
3. **Write one entry.** With its `selftest` line, and `unless` + `selftestAllowed` for the
   obvious exception. Touch nothing else in the file.
4. **Re-trust and self-test.** The file changed, so trust is revoked: `trust`, then `selftest`,
   output shown verbatim.
5. **Probe once.** Attempt the forbidden thing in the live session; show the refusal.
6. **Print the row.** Rule, mechanism, rung, proof.
7. **Count existing violations** and say the number. They are not enforced against: new code
   is held now, old code is brought up later under behavioural tests. Never widen the gate to
   absolute mode for a new rule.

Scope for a new rule: the config that is already there. If both project and user exist, ask
which; "every Go file I ever touch" is user, "this repo" is project.

## The ledger

There is no separate document. `enforce.json` is the list of rules, `selftest` prints the
table (rule, mechanism, proof), and the `SessionStart` line says how many rules are live.
Asked "what are the rules here", run `selftest` and show it; do not write a summary.

## The first run

When a repo has rules and no config, or the user asks for setup or an audit, the loop runs
once per existing rule, batched into one question round. That is what the numbered steps
below do. After the first run, never run them again for a single rule.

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
