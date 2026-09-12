---
name: add-rule
description: >
  Add one rule about how code is written to this repo's (or this user's) rules.json so the
  harness holds it: refuse, deny, check, or gate; or one labelled prose line when nothing
  mechanical can. Classify, write one entry, enable, self-test, probe, print the row.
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

# /rules:add-rule "<rule>"

One rule, in the user's words, becomes one entry the harness holds. Read
`${CLAUDE_PLUGIN_ROOT}/references/ladder.md` first; the schema is
`${CLAUDE_PLUGIN_ROOT}/references/rules-json.md`; language catalogs are under
`${CLAUDE_PLUGIN_ROOT}/references/languages/`.

No config yet at either scope: say so and point to `/rules:audit-repo`. Both scopes present:
ask which; "every Go file I ever touch" is user, "this repo" is project.

1. **Say it back in one line**, in the user's words. That line is the `reason` Claude reads
   when refused.
2. **Classify.** One line: which rung and why.
   - Text a regex can refuse on an added line → `languages.<lang>.refuse`.
   - A path that must never be created → `paths.refuse`, plus `permissions.deny` in
     `settings.json` if it must hold with the plugin off.
   - A command → `bash.refuse` plus deny.
   - "The file must pass X" → `post` (fast tools only; anything slow belongs to the gate).
   - "Must be true before done" → an arm of the existing gate command, never a new gate.
   - Judgment → one line in `rules/<lang>.md` with `paths:`, labelled prose.
   - Nothing above prose can hold it → say so before writing anything; offer the prose line.
3. **Write one entry.** With its `selftest` line, and `unless` + `selftestAllowed` for the
   obvious exception. Touch nothing else in the file.
4. **Enable and self-test.** The file changed, so trust is revoked. Run
   `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" enable`, then `selftest`; show the output.
5. **Probe once.** Attempt the forbidden thing in the live session; show the refusal.
6. **Print the row.** Rule, mechanism, rung, proof.
7. **Count existing violations** (`grep -c`, or the check over the tree) and say the number.
   They are not enforced against: new code is held now; old code is brought up later under
   behavioural tests. Never widen the gate to absolute mode for a new rule.

Never add a threshold the user did not state. Never call a prose line enforced.
