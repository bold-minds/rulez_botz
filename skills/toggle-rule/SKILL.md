---
name: toggle-rule
description: >
  Turn one rule off or on by id or by its words; always prints the new state. With -repo and
  no id, turns this repo's whole config off or on for this machine.
disable-model-invocation: true
argument-hint: "[-repo] [<id or words>] [on|off]"
allowed-tools:
  - "Bash(python3 *)"
---

# /rules:toggle-rule [-repo] [<id or words>] [on|off]

**With an id or words:** if the argument is not an id in
`python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" list`, match it against the rules' words and
say which id you picked. Then `rules.py toggle-rule <id> [on|off]`, output verbatim: it flips
the rule (or sets it), rewrites the file, keeps its trust, re-syncs the reply check. One line:
the rule, its mechanism, and that it is now ON or OFF.

**`-repo` with no id:** `rules.py toggle [on|off]`. Off: every hook a no-op for this repo's
config on this machine; the file untouched; your own rules still apply. On: prints the
config's commands, trusts the file's hash, clears the disable, syncs. Then `rules.py selftest`
after an on, output verbatim; a FAIL means it is not on yet, and say what is missing.
