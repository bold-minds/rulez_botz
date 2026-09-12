---
name: disable-repo-rules
description: >
  Turn this repo's rules off, on this machine. Every hook becomes a no-op for this repo's
  config until /rules:enable-repo-rules. The file is not touched; your own rules still apply.
disable-model-invocation: true
allowed-tools:
  - "Bash(python3 *)"
---

# /rules:disable-repo-rules

1. `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" disable`
2. One line: refusals, checks, and the gate for `<path>` are off on this machine; the file is
   unchanged, other machines are unaffected, and `~/.claude/rules.json` still applies.
3. Say how to turn it back on: `/rules:enable-repo-rules`.
