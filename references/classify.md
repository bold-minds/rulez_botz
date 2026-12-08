# Classify a rule

One rule, in the user's words, goes on exactly one rung: the highest one that can hold it.
Say the rung and why in one line before writing anything. Rungs from `ladder.md`.

## Is it about what Claude *writes into files or runs*, or about how Claude *behaves*?

**Code and commands** → a code rule in `rules.json`:

| The rule says | Entry | Grade |
| :-- | :-- | :-- |
| a command must never run (`sed -i`, `git push --force`) | `permissions.deny` entry (client-enforced, plugin off too) **and** `bash.refuse` (for the reason text) | A+ |
| a file must never be created at Y (`*.md` outside docs) | `paths.refuse`, plus a `permissions.deny` `Edit(...)` entry if it must hold with the plugin off | A / A+ |
| a line of code must never contain X (`panic(`, `// comment`, `any`, `console.log`) | `languages.<lang>.refuse` with a regex on the added line, `unless` for the exception | A |
| ask me before X ("before any push", "before touching prod") | `permissions.ask` entry: `{"id","rule":"Bash(git push *)","reason"}` | A |
| a subagent must not be able to do X ("the reviewer never edits") | `agents` entry: `{"id","agent":"reviewer","disallowedTools":["Edit","Write"],"reason"}`; the agent file must exist | A |
| judgment before an edit or command, no regex possible ("don't edit generated/ unless the generator changed") | `judge` entry: `{"id","rule","tools":"Edit\|Write","if":"Edit(generated/**)"}`; one fast-model call per matching call | A- |
| after editing a file, X must pass (`gofmt`, `ruff`) | `languages.<lang>.post`, fast tools only | B+ |
| no type/compile errors | `languages.<lang>.lsp: "<plugin>"`, `lspBinary`; the catalog names them; install the plugin | B+ |
| a named file must stay valid however it changes (Bash, scripts, outside tools) | `watch` entry: `{"id","paths":["data.csv"],"run":"cmd {file}","reason"}`; literal files, reported at the next Stop | B |
| before "done", X must be green (tests, lint) | an arm of the existing `gate`, never a new gate | B |
| style with no exact text to match ("prefer small functions") | one line in `rules/<lang>.md` with `paths:`; labelled **prose** | D |

**Behaviour** → a `behaviour` entry `{id, rule, when, check}`:

| The rule says | `when` | `check` | Grade | Why |
| :-- | :-- | :-- | :-- | :-- |
| a fact about the user Claude must hold all session ("my pronouns are they/them", "I'm a Go engineer", "call the product Acme") | `always` | `true` when a reader could spot a breach in a reply (pronouns: yes; "I'm an engineer": no) | B with check, C- without | injected at SessionStart and again after compaction; the check catches a slip |
| how every reply is written ("TLDR", "lead with the answer", "no em dashes", "curt") | `turn` | `true` if the user wants it enforced, not just requested | B with check, C without | injected on every prompt; the Stop check sends Claude back to rewrite |
| a discipline visible in the reply ("cite the file for every claim", "never say done without showing what was checked") | `always` | `true` | B | a fast model judges the reply; the injection is the reminder |
| a discipline visible only in what Claude did ("never state what a file does without reading it", "never say done without running the tests") | `always` | `"transcript"` | B | an agent hook reads the turn's transcript: the tool calls show what was read and run |
| a rule about *actions* dressed as behaviour ("always run the tests before you commit", "never touch prod", "ask before pushing") | code rule: `gate`, `permissions.deny`, `permissions.ask` | | A / B | actions are held by the tool hooks, not by prose |

`check: true` costs one fast-model call after every reply. Say so when you set it. Without
it, the rule is delivered every session or every turn but nothing verifies compliance: that
is still rung 11 (injected context), above CLAUDE.md, below a hook.

## Scope

- `/rulez:add-rule`: the user's own file, `~/.claude/rules.json`. Every repo, every session.
  Pronouns, reply style, fact discipline, "any Go file I ever touch".
- `/rulez:add-rule -repo`: `<repo>/.claude/rules.json`. This repo's language rules and gate.
  A behaviour rule can live here too when it is about this repo ("call it the engine, not
  the renderer").

## Wording a rule for a judge

A checked rule is read cold by a small model with no idea who "I" is. Write it as a
statement about Claude and the user, never in the user's first person: "The user's pronouns
are they/them", not "My pronouns are they/them"; "Answer inside the user's frame", not
"inside my frame". The first-person form was judged, once, as an instruction for Claude to
stop saying "I".

## How a transcript check reads the turn

The judge never parses the transcript itself. It runs `rules.py turn-summary <path>`, which
prints the human message that started the turn, every tool call since (name and target, in
order), and the final reply; the judge reads that page. Proven on a synthetic breach (a claim
about a file with no Read: `ok:false`, quoting the claim and naming the missing call) and a
clean turn (Read then claim: `ok:true`). Before this, the judge read the raw JSONL and missed
the calls three times out of three.

## Ids

Every entry gets an `id`: a short slug from the rule's words (`they-them`, `no-panic`,
`tldr`, `facts-checked`). `/rulez:toggle-rule` takes the id; when
the user gives words instead, match against `rules.py list` and confirm the id you picked.

## What you cannot hold

Say it plainly, before writing: a rule that no regex, command, or reply-judge can check. It
becomes a prose line and the row says prose. Do not invent a check that would false-positive
to avoid saying so.
