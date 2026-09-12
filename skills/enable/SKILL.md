---
name: enable
description: >
  Turn the rules on for this repo on this machine: read the config's commands aloud, trust the
  file's hash, run the self-test, show the table. Also clears a /rules:disable.
disable-model-invocation: true
allowed-tools:
  - Read
  - "Bash(python3 *)"
---

# /rules:enable

1. Find the config: `.claude/rules.json` in the repo, else `~/.claude/rules.json`. None: say
   so and point to `/rules:audit-repo`.
2. Print every `post` command and the `gate.command` verbatim. Those run on this machine the
   moment a matching file is edited or Claude stops. A user-scope config has no trust step;
   still print them.
3. `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" enable`
4. `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" selftest`, output verbatim. A FAIL is a
   FAIL; do not call it enabled until it passes, and say what is missing (a tool not on PATH,
   `npm ci` not run, a timeout over the budget).
5. One line: "rules: N rules on for <path>". Any later edit to the file revokes trust;
   `/rules:add-rule` re-enables as part of its steps, a hand edit needs `/rules:enable` again.
