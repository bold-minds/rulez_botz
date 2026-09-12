---
name: add-repo-rule
description: >
  Add one rule for this repo, in your words: a language rule, a forbidden command or path, a
  check after edits, an arm of the gate, or a repo-specific behaviour. It lands on the
  mechanism where Claude actually holds it, then is proven.
disable-model-invocation: true
argument-hint: "\"<the rule in your words>\""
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

# /rules:add-repo-rule "<rule>"

Scope: `<repo>/.claude/rules.json`. Absent: say so and point to `/rules:audit-repo-rules`,
which does the first run. Read `${CLAUDE_PLUGIN_ROOT}/references/classify.md` first; schema
in `${CLAUDE_PLUGIN_ROOT}/references/rules-json.md`; language catalogs in
`${CLAUDE_PLUGIN_ROOT}/references/languages/`.

1. **Say the rule back in one line**, in the user's words.
2. **Classify** with `classify.md`: one line, the rung and why. If nothing above prose can
   hold it, say so and offer the prose line.
3. **Write one entry** with an `id`, a `selftest` line, and `unless` + `selftestAllowed` for
   the obvious exception. Touch nothing else in the file.
4. **Enable and self-test.** The file changed, so trust is revoked. Print the config's
   commands, then `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" enable`, then `selftest`;
   show the output.
5. **Probe once.** Attempt the forbidden thing in the live session; show the refusal.
6. **Print the row.** Rule, id, mechanism, rung, proof.
7. **Count existing violations** and say the number. They are not enforced against: new code
   is held now; old code is brought up later under behavioural tests. Never widen the gate to
   absolute mode for a new rule.

Never add a threshold the user did not state. Never call a prose line enforced.
