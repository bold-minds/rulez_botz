# What to create

`ladder.md` answers "where does this *rule* go". This answers "what *thing* do I make" when the
ask is a behaviour, a workflow, or a capability. Decide by the first row that fits; each row names
the one signal that settles it.

| You want | Make | The signal that settles it | Not this |
| :-- | :-- | :-- | :-- |
| Something to happen every time an event occurs, whether or not Claude agrees | **Hook** (command) in `hooks.json` / settings | "every time", "always run", "never let" | a CLAUDE.md sentence |
| A tool call refused even if the hook is misconfigured or the plugin is off | **`permissions.deny`** | must hold with zero moving parts | a hook alone |
| A rule that needs judgment, not a regex, checked at a fixed moment | **Prompt / agent hook** | "does this test assert the witness", "is this name in the owner's words" | a command hook that greps |
| Claude to keep working until a condition holds, this session only | **`/goal`** | one measurable end state, typed once | a Stop hook in settings |
| The same completion condition in every session of a repo | **Stop / TaskCompleted hook** | it belongs to the repo, not the day | `/goal` |
| A background process whose output Claude should react to | **Plugin `monitors`** (or the Monitor tool ad hoc) | a log, a watcher, a poll | a hook polling on a timer |
| A repeatable procedure a person or Claude invokes by name | **Skill** (`/name`) | a checklist, a release routine, a deploy | a subagent |
| Reference material Claude should have only when a file type is in play | **Skill with `paths:`** or **`.claude/rules/<x>.md` with `paths:`** | "when working on Go", "for Svelte files" | root CLAUDE.md |
| A procedure Claude must never start on its own | **Skill with `disable-model-invocation: true`** | a charge, a push, a customer-facing send | trusting the description |
| Work that reads many files and should return only a summary | **Subagent** (`context: fork` skill for a one-off) | context isolation | a skill in the main window |
| A worker whose tools, hooks, or model must differ from the session's | **Subagent with `tools` / `disallowedTools` / `hooks` / `model`** | a read-only reviewer, a builder that can't push | a skill (a skill's `hooks:` stay registered for the rest of the session; a subagent's end with the agent) |
| Many independent tasks, fanned out and cross-checked | **Workflow** (`ultracode`, `.claude/workflows/`) | tens of agents, a script you can rerun | nested subagents by hand |
| An external system: DB, browser, SaaS | **MCP server** | data or actions outside the repo | a Bash wrapper script |
| Instructions at system-prompt level for a headless run | **`--append-system-prompt`** | `-p` in CI | CLAUDE.md (a user message) |
| Conventions every session must know, under 200 lines | **CLAUDE.md** | build commands, layout, "we use pnpm" | rules that need enforcement |
| The same set of hooks + skills + agents in more than one repo, or for other people | **Plugin** (with `evals/`) | reuse, distribution, a version | copying `.claude/` between repos |

## Two tests before creating anything

1. **Would removing it change behaviour?** If Claude would do the same thing without it, don't
   make it. Prove the answer with `claude plugin eval` (Δ vs no-plugin) for a plugin, or a live
   probe for a hook.
2. **Who enforces it?** If the answer is "Claude reads it", it is prose and the coverage table
   says prose, whatever file it lives in.

## Combinations that are normal

- Skill **plus** hook: the skill carries the procedure, its `hooks:` frontmatter carries the
  checks that must run while it is active (`once: true` for setup).
- Subagent **plus** skills: `skills:` preloads the playbook into the worker's context.
- Hook **plus** deny: the hook explains, the deny rule holds.
- Plugin **plus** repo config: the plugin is generic (this one), the repo's `enforce.json` is the policy.
