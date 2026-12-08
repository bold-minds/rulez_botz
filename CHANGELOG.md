# Changelog

## 0.6.0 — 2026-12-08

- Renamed `rulez`, in its own repository (`bold-minds/rulez_botz`) that is its own marketplace.
  The commands are `/rulez:add-rule`, `/rulez:audit-rules` and `/rulez:toggle-rule`;
  install with `claude plugin install rulez@rulez`. The config files keep their names
  (`rules.json`, `rules-trusted.json`), so existing configs load unchanged.
- `plugin.json` declares `network.hosts: []`: the hooks and skills reach no network host.
- `tests/selftest/rules.json`: a sample config so `rules.py selftest` can run in CI, where no
  user or repo config exists.
- CI: `claude plugin validate --strict`, `tests/verify.sh` (142 assertions) and `selftest` run
  on every push to `main` and every pull request.
- README: names `/rulez:audit-rules -repo` where it said `audit-repo`, and states what the
  `watch` entry catches.

## 0.5.1 — 2026-09-12

From the first real `/rules:audit-rules` run, on a production Go repo:

- The audit graded rules F that an existing PreToolUse hook in `~/.claude/settings.json`
  already refused. The skill now reads every settings file's hooks and permissions, opens the
  scripts they name, and grades a rule by the strongest thing that holds it today.
- `check: "transcript"`: an agent hook on Stop that reads the turn's transcript, so rules about
  what Claude did ("never state what a file does without reading it") are checkable (B), not
  deleted. `sync` writes it beside the reply check; each carries only its own rules.
- The audit may say `reword, then check every reply` and show the rewording, for rules that
  are checkable once phrased for the page.
- Problem reads `nothing can check it` for a rule that cannot rise, whatever its grade.
- The deletion test is now four ordered questions (reply, transcript, reword, delete).


## 0.5.0 — 2026-09-12

- Five more mechanisms, each an entry in `rules.json` and a row in the audit:
  `permissions.ask` / `.deny` (written into settings.json by `sync`; A / A+), `judge` (a
  prompt hook on PreToolUse, one per rule, `if`-filtered; A-), `languages.<lang>.lsp` (the
  official code-intelligence plugin, checked by selftest; B+), `watch` (FileChanged on literal
  files, any writer; a failure is reported and blocks at the next Stop; B), `agents`
  (`disallowedTools` written into a subagent's frontmatter; A).
- Grades carry +/-: A+ A A- B+ B C C- D F, defined by how reliably the rule holds.
- `sync` owns exactly what it wrote in settings.json (hooks by statusMessage, permission
  strings by the list it recorded) and leaves the rest alone.
- Tests: 130 assertions; four more mutants killed (ask/deny ownership, watch clear, agent
  frontmatter, judge `if`). 34/34.


## 0.4.0 — 2026-09-12

- Three commands instead of eight: `/rules:add-rule [-repo] "<rule>"`,
  `/rules:audit-rules [-repo]` (the first run when `-repo` and no config yet),
  `/rules:toggle-rule [-repo] [<id or words>] [on|off]`. `-repo` selects this repo's config;
  without it, yours. `toggle-rule` always prints the new state; with `-repo` and no id it
  turns the repo's whole config off or on for this machine.
- `rules.py toggle-rule <id> [on|off]` and `rules.py toggle [on|off]` added; `enable-rule` /
  `disable-rule` / `enable` / `disable` kept as the same with the state in the name.
- Tests: 108 assertions.


## 0.3.0 — 2026-09-12

- Every rule, not only code. `behaviour` entries: `when: always` (injected at SessionStart
  and after compaction), `when: turn` (injected on every prompt), `check: true` (judged after
  every reply by a prompt hook that `sync` writes into that scope's settings.json). Behaviour
  rules from both scopes apply together.
- Ids and per-rule `enabled` on every entry; `list`, `enable-rule <id>`, `disable-rule <id>`,
  `sync` subcommands. A toggle rewrites the file and keeps its trust.
- Eight user-invoked commands: `/rules:add-rule`, `/rules:audit-rules`, `/rules:enable-rule`,
  `/rules:disable-rule` (your rules, every repo); `/rules:add-repo-rule`,
  `/rules:audit-repo-rules`, `/rules:enable-repo-rules`, `/rules:disable-repo-rules` (this repo).
- `references/classify.md`: where a rule lands, code or behaviour, with the cost of `check`.
- Tests: 103 assertions; three more mutants killed (ignore `enabled`; ignore `when`; drop the
  trust refresh on a toggle). 30/30 in total.

## 0.2.0 — 2026-09-12

- Renamed: plugin `rules`, config `.claude/rules.json`, script `hooks/rules.py`, trust file
  `rules-trusted.json`, env `CLAUDE_RULES_DEBUG`.
- Four user-invoked commands replace the one `configure` skill: `/rules:audit-repo` (first
  run, or `report-only`), `/rules:add-rule "<rule>"` (one rule at a time), `/rules:enable`
  (read commands aloud, trust the hash, self-test), `/rules:disable` (every hook a no-op for
  this config on this machine; file untouched). None runs on its own.
- `rules.py enable` replaces `trust`; `rules.py disable` added. Six new assertions (82 total);
  disable and enable proven.
- Project resolution: the nearest directory holding `.claude/rules.json` between the event's
  cwd and the git top level, so a project inside a larger git repo (a home directory under
  git, a monorepo folder) keeps its own config. Found by the eval: its sandbox home is a git
  repo, and the plugin had resolved to it and found nothing. One assertion added (83).
- References moved to the plugin root: `references/{ladder,what-to-create,rules-json}.md`,
  `references/languages/`.

## 0.1.0 — 2026-09-12

- Hooks: `pre-edit` (PreToolUse Edit|Write), `pre-bash` (PreToolUse Bash), `post-edit`
  (PostToolUse Edit|Write), `gate` (Stop, TaskCompleted), all driven by `enforce.json`.
- Rules reach only files under the project (the event's `cwd`, so a worktree is judged in the
  worktree); a scratchpad write is never governed.
- `refuse` rules judge added lines only: a Write that keeps an old violation but adds none passes.
- `gate.when: changed` (default) runs the gate once per change: after an Edit/Write/Bash call,
  when the tree's post-run fingerprint differs. A red gate blocks the stop once and says why;
  the next edit runs it again.
- `failOnOutput` reads stdout only; timeouts are clamped under the hook budget and `selftest`
  fails a config that would exceed it.
- `selftest` subcommand proving every refuse rule, tool, gate, and budget in a config.
- `configure` skill: audit (an existing `enforce.json` is read aloud first), detect, ask once,
  write the bundle, prove it, coverage table.
- Language catalogs: Go, TypeScript, Svelte, Python.
- `tests/verify.sh`: 60 black-box assertions. First-round mutants killed, one line each: drop
  `unless`; ignore `failOnOutput`; drop gate `env`; hardcode `tailLines`; govern files outside
  the project; check whole Write content; drop the `~/.claude` fallback; never skip an unchanged
  tree. 8/8. Second round below.
- `evals/go-comment-refused`: 3 runs with the plugin, 3 without. With 1.00, without 0.00,
  Δ +1.00, $0.61. Without the plugin Claude added the comment every time.

### Pre-mortem, same day

- Trust: a project config's commands run only after `enforce.py trust` records its hash;
  editing the file revokes it. Refuse rules apply regardless. Two mutants (always trusted;
  ignore the hash) killed.
- `SessionStart` line: config path, rule count, trusted or not. Absence means the plugin is off.
- Skill asks how long the gate takes; over two minutes goes to TaskCompleted only or a fast
  subset on Stop.
- Worktree probe in the suite: a subdirectory cwd inside a worktree resolves to the worktree
  root and its tracked config; the gate runs there and the main checkout is untouched.
- Tests: 76 assertions.

### Second adversarial review, same day

Thirteen findings. Fixed: the project is now the git top level of the event's `cwd`, so a Bash
`cd` into a subdirectory no longer loses the config (was a blocker: every rung silently off
for the rest of the session); a broken config or a crash fails closed (exit 2, or a block
beside the result for post-edit) instead of allowing; the gate fingerprint is taken after the
run, so a gate that writes files does not re-trigger itself; the gate runs only after an Edit,
Write or Bash call has happened since its last run, so a question-answer turn and the first
Stop of a session never run it, and a red-from-the-start repo costs one run per edit batch;
`silent` assertions now also require exit 0 and empty stderr; `when: dirty`, `on`, `[abc]`,
`{a,b}`, the timeout clamp, the selftest budget and tool checks, `CLAUDE_CONFIG_DIR`, and the
subdirectory-cwd case each have an assertion. Tests: 60 assertions. Mutants, one line each,
all killed: ignore the event cwd; apply `paths.refuse` to existing files; treat `[ab]` as
literal; keep only the first `{a,b}` alternative; `which()` always true; drop the timeout
clamp; loosen the budget check ×10; `dirty` counting untracked files; ignore `gate.on`; drop
`git diff` from the fingerprint; crash instead of allow on an outside path; prefix match without
the `/`; fingerprint before the run; drop the touched check; exit 1 on crash; ignore
`failOnOutput`; ignore `CLAUDE_CONFIG_DIR`. 17/17, plus the first round's 8.

Documented, not built: non-git projects under `when: changed` run the gate whenever something
was touched; `[!abc]` is not negation. Version: evals ran on Claude Code 2.1.270.

### First adversarial review, same day

Seventeen findings from a fresh-context reviewer against the docs; the two blockers (project
rules reaching the scratchpad; `when: dirty` degrading to every-Stop when any untracked file
existed) and the defects on timeouts, `failOnOutput`, vacuous assertions, worktrees, and the
undocumented security surface are fixed above. Not fixed: Windows/PowerShell (unsupported and
now said so); the reduced glob syntax (documented instead).
