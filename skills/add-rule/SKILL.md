---
name: add-rule
description: >
  Add one rule for Claude, in your words: pronouns, reply style, a discipline like "every
  fact checked", or a code rule. Lands on the mechanism where Claude actually holds it, then is
  proven. Yours by default (every repo); -repo for this repo.
disable-model-invocation: true
argument-hint: "[-repo] \"<the rule in your words>\""
allowed-tools:
  - Read
  - Glob
  - Grep
  - "Bash(python3 *)"
  - "Bash(git ls-files *)"
  - "Bash(grep *)"
  - "Bash(cat *)"
  - Write
  - Edit
  - AskUserQuestion
---

# /rules:add-rule [-repo] "<rule>"

Scope: without `-repo`, your file `~/.claude/rules.json` (or `$CLAUDE_CONFIG_DIR/rules.json`),
created as `{}` if absent. With `-repo`, `<repo>/.claude/rules.json`; absent: say so and point
to `/rules:audit-rules -repo`, which does the first run.

Read `${CLAUDE_PLUGIN_ROOT}/references/classify.md` first. Schema:
`${CLAUDE_PLUGIN_ROOT}/references/rules-json.md`. Language catalogs:
`${CLAUDE_PLUGIN_ROOT}/references/languages/`.

1. **Say the rule back in one line**, in the user's words. That line is what Claude reads
   (`rule` for behaviour, `reason` for code).
2. **Classify** with `classify.md`: one line, the rung and why. Behaviour rules get `when`
   and `check`; say what `check: true` costs (one fast-model call per reply) when you set it.
   If nothing above prose can hold it, say so and offer the prose line.
3. **Write one entry** with an `id`. Code rules carry a `selftest` line (and `unless` +
   `selftestAllowed` for the obvious exception). Touch nothing else in the file.
4. **Enable, sync, self-test.** `-repo`: the file changed so trust is revoked; print the
   config's commands, then `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" enable` (which also
   syncs). Without `-repo`: `rules.py sync`. Then `selftest` when a code rule was added; show
   the output.
5. **Probe once.** Code rule: attempt the forbidden thing in the live session; show the
   refusal. Behaviour rule: say what the next session start or next prompt will carry, and
   for `check: true`, what a breach triggers.
6. **Print the row**, in the words of `${CLAUDE_PLUGIN_ROOT}/references/plain-words.md`:
   Rule | Now held by (plain phrase + strength) | Proof. The id in a line under it.
7. **Existing violations** (code rules): count them and say the number. They are not enforced
   against; new code is held now, old code is brought up later under behavioural tests. Never
   widen the gate to absolute mode for a new rule.

Never add a threshold the user did not state. Never call a prose line enforced.
