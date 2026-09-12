---
name: disable
description: >
  Turn the rules off for this repo on this machine. Every hook becomes a no-op for this config
  until /rules:enable. The config file is not touched.
disable-model-invocation: true
allowed-tools:
  - "Bash(python3 *)"
---

# /rules:disable

1. `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" disable`
2. Say what is now off, in one line: refusals, checks, and the gate for `<path>`, on this
   machine only; the file is unchanged and other machines are unaffected.
3. Say how to turn it back on: `/rules:enable`.
