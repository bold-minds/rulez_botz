# Grades and plain words

Every table the skills print uses these grades and these phrases, and only these. No rung
numbers, hook names, field names, or commands in a cell.

## Grades

A grade is how reliably the rule holds. **Grade** is that for where the rule lives now;
**Improvement** is the same scale for where it would live after the Change. The grade comes
from the mechanism, never from how well the sentence is written: a perfect sentence in
CLAUDE.md is still an F.

| Grade | How reliably it holds | Mechanism |
| :-- | :-- | :-- |
| **A+** | cannot happen: the client refuses it, even with the plugin off | `permissions.deny` |
| **A** | cannot happen: refused before it runs, or the tool is not there | `refuse` (edit, path, command); a human decides (`permissions.ask`); `disallowedTools` on a subagent |
| **A-** | a model judges it before it runs; can misjudge | `judge` (prompt hook on PreToolUse) |
| **B+** | can happen, but is caught automatically after every edit | `post` check; LSP diagnostics |
| **B** | can happen, but is caught and sent back | behaviour `check: true` after every reply; `gate` before "done"; `watch` reported at the next Stop |
| **C** | reminded before every reply; nothing checks | behaviour `when: turn` |
| **C-** | reminded once per session; nothing checks | behaviour `when: always` |
| **D** | read when Claude opens the relevant file; nothing checks; can forget | `.claude/rules/<lang>.md` with `paths:` |
| **F** | read once at session start; can forget | a sentence in CLAUDE.md or a memory file |

A rule that nothing can check (no refusal, no judge, no check after edit or reply, no gate)
can only ever be a reminder. The audit recommends deleting it: Solution `delete it`, Change
`CLAUDE.md → gone`, Improvement `—`. A reminder nobody checks costs context on faith. The
user can keep it anyway; the table says what it is.

## Phrases

**Problem** (why the rule does not hold today). Keyed to the current grade, with one
exception: a rule nothing can check gets `nothing can check it` whatever its grade, because
forgetting is not what stops it from rising.

| Grade now | Problem |
| :-- | :-- |
| any, when Improvement is — | nothing can check it |
| F, D | can be forgotten |
| C, C- | reminded, not checked |
| B, B+ | caught after the fact |
| A- | a model can misjudge |
| A, A+ | none |

**Solution** (the mechanism that earns the Improvement grade):

| Improvement | Solution |
| :-- | :-- |
| A+ | block it, even with the plugin off |
| A (refuse) | block it before it runs |
| A (ask) | ask me first |
| A (agent) | take the tool away |
| A- | judge it before it runs |
| B+ (post) | check after each edit |
| B+ (LSP) | type-check after each edit |
| B (reply) | check every reply |
| B (gate) | block "done" until it passes |
| B (watch) | check the file however it changes |
| C / C- | remind every reply / remind every session |
| — (nothing can check it) | delete it |

**Change** (the move: where the rule lives now → where it would live). Places are named by
file: `CLAUDE.md`, `memory`, `rules/<lang>.md`, `rules.json`, `settings.json`, `agents/<name>.md`.

| Solution | Change |
| :-- | :-- |
| block it, even with the plugin off / ask me first | `CLAUDE.md → rules.json + settings.json` |
| judge it before it runs | `CLAUDE.md → rules.json + settings.json` |
| take the tool away | `CLAUDE.md → rules.json + agents/<name>.md` |
| type-check after each edit | `CLAUDE.md → rules.json + LSP plugin` |
| everything else | `CLAUDE.md → rules.json` |
| delete it | `CLAUDE.md → gone` |
| already at its best | `none` |

Replace `CLAUDE.md` with wherever the rule actually is (`memory`, `rules/go.md`).

## The audit table

| Rule | Grade | Problem | Solution | Change | Improvement |
| :-- | :-- | :-- | :-- | :-- | :-- |
| never run `sed -i` | F | can be forgotten | block it, even with the plugin off | CLAUDE.md → rules.json + settings.json | A+ |
| ask me before any push | F | can be forgotten | ask me first | CLAUDE.md → rules.json + settings.json | A |
| the reviewer never edits | F | can be forgotten | take the tool away | CLAUDE.md → rules.json + agents/reviewer.md | A |
| don't edit generated/ by hand | F | can be forgotten | judge it before it runs | CLAUDE.md → rules.json + settings.json | A- |
| no type errors in Go | F | can be forgotten | type-check after each edit | CLAUDE.md → rules.json + LSP plugin | B+ |
| my pronouns are they/them | F | can be forgotten | check every reply | CLAUDE.md → rules.json | B |
| data.csv stays LF | F | can be forgotten | check the file however it changes | CLAUDE.md → rules.json | B |
| don't fill gaps with plausible detail | F | nothing can check it | delete it | CLAUDE.md → gone | — |
| gofmt clean | B+ | caught after the fact | none | none | B+ |

Rule in the user's own words, shortened, no section numbers. Same situation, same words,
every row. Close with one line: N rules can improve, M are at their best, K to delete. No
commands: the user moves a rule with `/rules:add-rule` and knows it.

"Nothing can check it" is a claim; make it honestly. Before writing `delete it`, ask: could a
fast model judge a reply against this rule and be right most of the time? If yes, it is a
reply check (B), not a deletion. "Never fill gaps with plausible detail" fails that test: the
judge cannot tell a checked fact from a plausible one. "No preamble" passes it.

## The one-row result of add-rule

| Rule | Grade | Held by | Proof |
| :-- | :-- | :-- | :-- |
| never run `sed -i` | A+ | blocked, even with the plugin off | self-test passed; tried it live, refused |
