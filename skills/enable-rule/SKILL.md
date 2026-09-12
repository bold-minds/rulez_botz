---
name: enable-rule
description: Turn one rule back on by id or by its words, at whichever scope holds it.
disable-model-invocation: true
argument-hint: "<id or words>"
allowed-tools:
  - "Bash(python3 *)"
---

# /rules:enable-rule <id or words>

1. If the argument is not an id in `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" list`,
   match it against the rules' words, and say which id you picked.
2. `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" enable-rule <id>`; output verbatim. The
   file is rewritten, trust is kept, and the Stop check hook is re-synced.
3. One line: what is on again and by which mechanism.
