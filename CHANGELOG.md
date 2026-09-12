# Changelog

## 0.1.0 — 2026-09-12

- Hooks: `pre-edit` (PreToolUse Edit|Write), `pre-bash` (PreToolUse Bash), `post-edit`
  (PostToolUse Edit|Write), `gate` (Stop, TaskCompleted), all driven by `enforce.json`.
- Rules reach only files under the project (the event's `cwd`, so a worktree is judged in the
  worktree); a scratchpad write is never governed.
- `refuse` rules judge added lines only: a Write that keeps an old violation but adds none passes.
- `gate.when: changed` (default) re-runs the gate only when the tree differs from the last green
  run; a Stop after a turn with no edits does not run it. No early release: a red gate blocks
  every Stop until Claude Code's own eight-block cap.
- `failOnOutput` reads stdout only; timeouts are clamped under the hook budget and `selftest`
  fails a config that would exceed it.
- `selftest` subcommand proving every refuse rule, tool, gate, and budget in a config.
- `configure` skill: audit (an existing `enforce.json` is read aloud first), detect, ask once,
  write the bundle, prove it, coverage table.
- Language catalogs: Go, TypeScript, Svelte, Python.
- `tests/verify.sh`: 38 black-box assertions. Mutants killed, one line each: drop `unless`;
  ignore `failOnOutput`; drop gate `env`; hardcode `tailLines`; govern files outside the project;
  check whole Write content; drop the `~/.claude` fallback; never skip an unchanged tree. 8/8.
- `evals/go-comment-refused`: 3 runs with the plugin, 3 without. With 1.00, without 0.00,
  Δ +1.00, $0.61. Without the plugin Claude added the comment every time.

### Adversarial review, same day

Seventeen findings from a fresh-context reviewer against the docs; the two blockers (project
rules reaching the scratchpad; `when: dirty` degrading to every-Stop when any untracked file
existed) and the defects on timeouts, `failOnOutput`, vacuous assertions, worktrees, and the
undocumented security surface are fixed above. Not fixed: Windows/PowerShell (unsupported and
now said so); the reduced glob syntax (documented instead).
