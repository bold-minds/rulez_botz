---
name: add-rule
description: >
  Add one rule for Claude, in your words, to your own rules (every repo, every session):
  pronouns, reply style, fact discipline, or a code rule for any file you ever touch. The rule
  lands on the mechanism where Claude actually holds it, then is proven.
disable-model-invocation: true
argument-hint: "\"<the rule in your words>\""
allowed-tools:
  - Read
  - Glob
  - Grep
  - "Bash(python3 *)"
  - "Bash(grep *)"
  - "Bash(cat *)"
  - Write
  - Edit
  - AskUserQuestion
---

# /rules:add-rule "<rule>"

Scope: `~/.claude/rules.json` (or `$CLAUDE_CONFIG_DIR/rules.json`). Create it as `{}` if
absent. Read `${CLAUDE_PLUGIN_ROOT}/references/classify.md` first; schema in
`${CLAUDE_PLUGIN_ROOT}/references/rules-json.md`.

1. **Say the rule back in one line**, in the user's words. That line is what Claude reads
   (`rule` for behaviour, `reason` for code).
2. **Classify** with `classify.md`: one line, the rung and why. Behaviour rules get `when`
   and `check`; say what `check: true` costs (one fast-model call per reply) when you set it.
   If nothing above prose can hold it, say so and offer the prose line.
3. **Write one entry** with an `id`. Code rules carry a `selftest` line (and `unless` +
   `selftestAllowed`). Touch nothing else in the file.
4. **Sync and self-test.** `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" sync` (writes the
   Stop check hook if any `check` rules exist), then `selftest` for code rules; show the output.
5. **Probe once.** Code rule: attempt the forbidden thing in the live session; show the
   refusal. Behaviour rule: state what the next session-start or next prompt will carry, and
   for `check: true`, what a breach would trigger.
6. **Print the row.** Rule, id, mechanism, rung, proof.
7. **Existing violations** (code rules only): count them and say the number. They are not
   enforced against; new code is held now.

Never add a threshold the user did not state. Never call a prose line enforced.
