---
name: enable-repo-rules
description: >
  Turn this repo's rules on, on this machine: read the config's commands aloud, trust the
  file's hash, run the self-test, show the table. Also clears a /rules:disable-repo-rules.
disable-model-invocation: true
allowed-tools:
  - Read
  - "Bash(python3 *)"
---

# /rules:enable-repo-rules

1. Find `.claude/rules.json` in the repo. None: say so and point to `/rules:audit-repo-rules`.
2. Print every `post` command and the `gate.command` verbatim. Those run on this machine the
   moment a matching file is edited or Claude stops.
3. `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" enable`
4. `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" selftest`, output verbatim. A FAIL is a
   FAIL; do not call it enabled until it passes, and say what is missing (a tool not on PATH,
   `npm ci` not run, a timeout over the budget).
5. One line: "rules: N rules on for <path>". A hand edit to the file revokes trust and needs
   this command again; `/rules:add-repo-rule` and the rule toggles keep it.
