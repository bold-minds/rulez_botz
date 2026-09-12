---
name: audit-rules
description: >
  Show every rule Claude is under right now, at both scopes: id, kind, the mechanism that
  holds it, on or off, and whether the self-test proves it. Then, where a rule exists only as
  prose in CLAUDE.md or memory, say which rung it could move to.
disable-model-invocation: true
allowed-tools:
  - Read
  - Glob
  - Grep
  - "Bash(python3 *)"
  - "Bash(cat *)"
---

# /rules:audit-rules

1. `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" list`, output verbatim. No config at
   either scope: say so and point to `/rules:add-rule` or `/rules:audit-repo-rules`.
2. `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/rules.py" selftest` for the project config if
   present, else the user config; output verbatim.
3. Read `~/.claude/CLAUDE.md` and the project's `CLAUDE.md` / `.claude/rules/*.md`. Every
   "always" / "never" / "must" sentence not already in `rules.json` is a rule held only by
   prose. List them with the rung each could move to, per
   `${CLAUDE_PLUGIN_ROOT}/references/classify.md`, and the command that would move it
   (`/rules:add-rule "..."` or `/rules:add-repo-rule "..."`). Do not move anything.
4. One line at the end: how many rules are held by the harness, how many are prose.
