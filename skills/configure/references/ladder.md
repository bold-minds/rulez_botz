# The enforcement ladder

Every rule gets one rung. Higher rungs are enforced by the Claude Code client; lower rungs are
read by the model. Verified against code.claude.com/docs (hooks, permissions, memory, skills,
sub-agents, plugin-evals) on 2026-09-12, Claude Code 2.1.269.

| Rung | Mechanism | Who enforces | What it can do | Scope per language |
| :-- | :-- | :-- | :-- | :-- |
| 1 | `permissions.deny` / `ask` | client, regardless of what any hook returns | forbid a tool call by path or command prefix; cannot require anything | `Edit(**/*.go)`, `Bash(sed -i *)` |
| 2 | `PreToolUse` command hook (this plugin: `pre-edit`, `pre-bash`) | harness runs it; exit 2 / `permissionDecision: deny` blocks | refuse an edit or command and tell Claude why; rewrite input | script matches file globs |
| 3 | `Stop` / `TaskCompleted` command hook (this plugin: `gate`) | harness runs it; `decision: block` keeps Claude working, exit 2 refuses the task | run the gate before "done"; cap 8 consecutive blocks | whole repo |
| 4 | `PostToolUse` command hook (this plugin: `post-edit`) + `FileChanged` | harness runs it after the write; `decision: block` attaches the reason to the result | formatter/vet/lint on the touched file; cannot undo the write | script matches file globs |
| 5 | LSP code-intelligence plugin (`gopls-lsp`, `typescript-lsp`, `pyright-lsp`, ...) | harness pushes diagnostics after every edit | type/compile errors in context without a build step | by file extension |
| 6 | Sandbox (`sandbox.enabled`) | OS | filesystem/network isolation; covers subprocess writes deny rules miss | n/a |
| 7 | Subagent with frontmatter `hooks`, `tools`, `disallowedTools` | harness, while the agent runs | constrained worker; routing to it is the model's choice | per agent |
| 8 | `prompt` / `agent` hooks, `/goal`, plugin `monitors` | harness fires, a model judges | rules no regex can check | per event |
| 9 | Skill with `paths:` + `hooks:` | loads when matching files are touched; its hooks are hard once registered | language playbook + hooks | glob |
| 10 | `.claude/rules/<lang>.md` with `paths:` | model reads it, only when a matching file is read | prose, but in context exactly when relevant | glob |
| 11 | `UserPromptSubmit` / `SessionStart(compact)` context injection | harness delivers, model complies | re-state rules every turn / after compaction | n/a |
| 12 | `--append-system-prompt` | system prompt level; launch-time only | headless runs | n/a |
| 13 | `CLAUDE.md` (managed / user / project / local) | model reads it; docs: "context, not enforced configuration" | conventions, build commands | n/a |
| 14 | auto memory | model writes and reads it | lowest weight | n/a |

Measurement, outside the ladder: `claude plugin eval` (graders `tool_used`, `tool_order`,
`regex`, `file_exists`, `llm`; with/without-plugin Δ; `--threshold` exits 1 for CI). It runs the
plugin in an empty sandbox with **no project `.claude/` loaded**, so it proves a plugin's hooks and
skills, not a repo's generated config. A repo's config is proven by `enforce.py selftest` and
`tests/verify.sh`-style black-box runs instead.

## Placement rules

- Can a regex on the edited text refuse it? → rung 2 (`refuse`).
- Is it a path that must never be created? → rung 2 (`paths.refuse`), and rung 1 if it must hold with the plugin off.
- Is it a command that must never run? → rung 1 (`deny`) **and** rung 2 (`bash.refuse`, for the reason text).
- Is it "the file must pass X"? → rung 4 (`post`), and rung 5 if X is the compiler.
- Is it "the repo must pass the gate before done"? → rung 3 (`gate`).
- Is it a judgment ("assert the structural witness", "name it in the owner's words")? → rung 8 or 10; say so.
- Everything else → rung 10, scoped by `paths:` so it costs nothing when the language isn't in play.

## Docs' own words, for the table's footnotes

- memory.md: "Claude treats them as context, not enforced configuration. To block an action regardless of what Claude decides, use a PreToolUse hook instead."
- hooks.md: "Because the `if` filter is best-effort, use the permission system rather than a hook to enforce a hard allow or deny."
- hooks.md, exit-code table (PostToolUse): "Shows stderr to Claude; the tool already ran." Exit 2 cannot block after the fact; this plugin uses `decision: "block"` + `reason` instead, which the same page defines for PostToolUse.
- permissions.md: "Hook decisions don't bypass permission rules. Claude Code evaluates deny and ask rules regardless of what a PreToolUse hook returns."
- hooks.md (PostToolUse): a `PostToolUse` hook matching `Edit|Write` does not run when a Bash command rewrites the file; use `FileChanged`.
- permissions.md: Read/Edit deny rules "don't apply … to arbitrary subprocesses that read or write files indirectly"; enable the sandbox for that.
- plugin-evals.md: "Nothing personal or project-level loads … no project-scoped `.claude/` … is read."
