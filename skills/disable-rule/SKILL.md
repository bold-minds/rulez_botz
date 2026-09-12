---
name: disable-rule
description: Turn one rule off by id or by its words, at whichever scope holds it. The entry stays in the file, marked off.
disable-model-invocation: true
argument-hint: "<id or words>"
allowed-tools:
  - "Bash(python3 *)"
---

# /rules:disable-rule <id or words>

1. If the argument is not an id in `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" list`,
   match it against the rules' words, and say which id you picked.
2. `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" disable-rule <id>`; output verbatim.
3. One line: what is off, and that `/rules:enable-rule <id>` turns it back on.
