# Classify a rule

One rule, in the user's words, goes on exactly one rung: the highest one that can hold it.
Say the rung and why in one line before writing anything. Rungs from `ladder.md`.

## Is it about what Claude *writes into files or runs*, or about how Claude *behaves*?

**Code and commands** → a code rule in `rules.json`:

| The rule says | Entry | Rung |
| :-- | :-- | :-- |
| a line of code must never contain X (`panic(`, `// comment`, `any`, `console.log`) | `languages.<lang>.refuse` with a regex on the added line, `unless` for the exception | 2, PreToolUse deny |
| a file must never be created at Y (`*.md` outside docs) | `paths.refuse`, plus `permissions.deny` if it must hold with the plugin off | 2 (+1) |
| a command must never run (`sed -i`, `git push --force`) | `bash.refuse`, plus `permissions.deny` | 2 (+1) |
| after editing a file, X must pass (`gofmt`, `ruff`) | `languages.<lang>.post`, fast tools only | 4, PostToolUse block |
| before "done", X must be green (tests, lint) | an arm of the existing `gate`, never a new gate | 3, Stop / TaskCompleted |
| style with no exact text to match ("prefer small functions") | one line in `rules/<lang>.md` with `paths:`; labelled **prose** | 10 |

**Behaviour** → a `behaviour` entry `{id, rule, when, check}`:

| The rule says | `when` | `check` | Why |
| :-- | :-- | :-- | :-- |
| a fact about the user Claude must hold all session ("my pronouns are they/them", "I'm a Go engineer", "call the product Acme") | `always` | `true` when a reader could spot a breach in a reply (pronouns: yes; "I'm an engineer": no) | injected at SessionStart and again after compaction; the check catches a slip |
| how every reply is written ("TLDR", "lead with the answer", "no em dashes", "curt") | `turn` | `true` if the user wants it enforced, not just requested | injected on every prompt; the Stop check sends Claude back to rewrite |
| a discipline a reader can judge from the reply ("every fact must be checked", "never say done without evidence", "cite the file for every claim") | `always` | `true` | the check is the enforcement; the injection is the reminder |
| a rule about *actions* dressed as behaviour ("always run the tests before you commit", "never touch prod") | code rule: `gate`, `bash.refuse`, `permissions.deny` | | actions are held by the tool hooks, not by prose |

`check: true` costs one fast-model call after every reply. Say so when you set it. Without
it, the rule is delivered every session or every turn but nothing verifies compliance: that
is still rung 11 (injected context), above CLAUDE.md, below a hook.

## Scope

- `/rules:add-rule`: the user's own file, `~/.claude/rules.json`. Every repo, every session.
  Pronouns, reply style, fact discipline, "any Go file I ever touch".
- `/rules:add-repo-rule`: `<repo>/.claude/rules.json`. This repo's language rules and gate.
  A behaviour rule can live here too when it is about this repo ("call it the engine, not
  the renderer").

## Ids

Every entry gets an `id`: a short slug from the rule's words (`they-them`, `no-panic`,
`tldr`, `facts-checked`). `/rules:enable-rule` and `/rules:disable-rule` take the id; when
the user gives words instead, match against `rules.py list` and confirm the id you picked.

## What you cannot hold

Say it plainly, before writing: a rule that no regex, command, or reply-judge can check. It
becomes a prose line and the row says prose. Do not invent a check that would false-positive
to avoid saying so.
