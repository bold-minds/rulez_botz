# Changelog

## 0.1.0 — 2026-09-12

- Hooks: `pre-edit` (PreToolUse Edit|Write|MultiEdit), `pre-bash` (PreToolUse Bash), `post-edit`
  (PostToolUse Edit|Write|MultiEdit), `gate` (Stop, TaskCompleted), all driven by `enforce.json`.
- `selftest` subcommand proving every refuse rule, tool, and gate in a config.
- `configure` skill: audit, detect, ask once, write the bundle, prove it, coverage table.
- Language catalogs: Go, TypeScript, Svelte, Python.
- `tests/verify.sh`: 23 black-box assertions; three mutants killed.
