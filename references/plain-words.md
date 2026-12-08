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
| **B** | can happen, but is caught and sent back | behaviour `check: true` (reply) or `check: "transcript"` (what Claude did); `gate` before "done"; `watch` reported at the next Stop |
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
| B, B+ that could rise | caught after the fact |
| B, B+ at its best (nothing above can hold it) | none |
| A- | a model can misjudge |
| A held by a hook or refuse rule | off when the hook is off |
| A held by ask or a removed tool; A+ | none |

Problem `none` and Solution `none` go together, always: a rule with no problem has nothing to
solve, and a rule with a solution has a problem the solution fixes. If you find yourself
writing one without the other, one of them is wrong.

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
| B (transcript) | check every turn's transcript |
| B (gate) | block "done" until it passes |
| B, only if reworded | reword, then check every reply |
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
| never `sed -i` (already refused by a hook) | A | off when the hook is off | block it, even with the plugin off | hooks/no-inplace-edits.sh → + settings.json | A+ |
| gofmt clean | B+ | none | none | none | B+ |

Rule in the user's own words, shortened, no section numbers. Same situation, same words,
every row. Close with one line: N rules can improve, M are at their best, K to delete. No
commands: the user moves a rule with `/rulez:add-rule` and knows it.

"Nothing can check it" is a claim; make it honestly, in this order, before writing `delete it`:

1. Is the breach visible in the reply? Then a fast model judges the reply: `check every reply` (B).
   "No preamble", "lead with the answer".
2. Is the breach visible in what Claude did this turn (files read, commands run, edits made)?
   Then an agent reads the transcript: `check every turn's transcript` (B). "Never state what
   a file does without reading it", "never say done without running the tests".
3. Would a small rewording make it 1 or 2? Then `reword, then check every reply`, and show the
   rewording. "Don't hedge on what you verified" → "no probably / should-be unless the
   sentence names what it depends on".
4. None of those: `delete it`. "Never fill gaps with plausible detail": neither the reply nor
   the transcript shows whether a detail was plausible or known. "Narrate long runs": the
   breach is mid-turn silence, and no check runs mid-turn.

And before any of it: is the rule already held by an existing hook or deny rule in
`settings.json`? Then its Grade is that mechanism's, not F, and its Solution is `none` or the
one step up.

## The one-row result of add-rule

| Rule | Grade | Held by | Proof |
| :-- | :-- | :-- | :-- |
| never run `sed -i` | A+ | blocked, even with the plugin off | self-test passed; tried it live, refused |
