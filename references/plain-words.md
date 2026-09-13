# Grades and plain words

Every table the skills print uses these grades and these phrases, and only these. No rung
numbers, hook names, field names, or commands in a cell.

## Grades

| Grade | Means | Mechanisms |
| :-- | :-- | :-- |
| **A** | blocked before it happens | `refuse` (edit, path, command); `permissions.deny` |
| **B** | checked after, sent back if wrong | behaviour `check: true`; `post` check after an edit; `gate` before "done" |
| **C** | reminded at the right moment | behaviour `when: turn` (every reply) or `when: always` (every session) |
| **D** | read when relevant, can be forgotten | `.claude/rules/<lang>.md` with `paths:` |
| **F** | read once at start, can be forgotten | a sentence in CLAUDE.md or a memory file |

A rule that nothing can check stays where it is; its Improvement is its current grade.

## Phrases

**Problem** (why the current grade is what it is):

| Grade now | Problem |
| :-- | :-- |
| F, D | can be forgotten |
| C | reminded, not checked |
| B | caught after the fact |
| A | none |

**Solution** (the mechanism that earns the Improvement grade):

| Improvement | Solution |
| :-- | :-- |
| A | block it before it runs |
| B (behaviour) | check every reply |
| B (edit) | check after each edit |
| B (gate) | block "done" until it passes |
| C | remind every reply / remind every session |
| same as now | none possible |

**Change** (the move: where the rule lives now → where it would live). Places are named by
file: `CLAUDE.md`, `memory`, `rules/<lang>.md`, `rules.json`, `settings.json`.

| Solution | Change |
| :-- | :-- |
| block it before it runs (a command or path) | `CLAUDE.md → rules.json + settings.json` |
| block it before it runs (text in a file) | `CLAUDE.md → rules.json` |
| check every reply | `CLAUDE.md → rules.json` |
| check after each edit | `CLAUDE.md → rules.json` |
| block "done" until it passes | `CLAUDE.md → rules.json` |
| remind every reply / session | `CLAUDE.md → rules.json` |
| none possible | `none` |

Replace `CLAUDE.md` with wherever the rule actually is (`memory`, `rules/go.md`).

## The audit table

| Rule | Grade | Problem | Solution | Change | Improvement |
| :-- | :-- | :-- | :-- | :-- | :-- |
| never run `sed -i` | F | can be forgotten | block it before it runs | CLAUDE.md → rules.json + settings.json | A |
| my pronouns are they/them | F | can be forgotten | check every reply | CLAUDE.md → rules.json | B |
| lead with the answer | F | can be forgotten | check every reply | CLAUDE.md → rules.json | B |
| don't fill gaps with plausible detail | F | can be forgotten | none possible | none | F |
| gofmt clean | B | caught after the fact | none possible | none | B |

Rule in the user's own words, shortened, no section numbers. Same situation, same words,
every row. Close with one line: N rules can improve, M cannot. No commands: the user moves a
rule with `/rules:add-rule` and knows it.

## The one-row result of add-rule

| Rule | Grade | Held by | Proof |
| :-- | :-- | :-- | :-- |
| never run `sed -i` | A | blocked before it runs, even with the plugin off | self-test passed; tried it live, refused |
