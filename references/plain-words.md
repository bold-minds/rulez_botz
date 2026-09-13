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

**Change** (what the user will notice):

| Solution | Change |
| :-- | :-- |
| block it before it runs | refused, with the reason |
| check every reply | one fast check per reply |
| check after each edit | one check per edit |
| block "done" until it passes | gate runs before "done" |
| remind every reply / session | a few lines of context |
| none possible | none |

## The audit table

| Rule | Grade | Problem | Solution | Change | Improvement |
| :-- | :-- | :-- | :-- | :-- | :-- |
| never run `sed -i` | F | can be forgotten | block it before it runs | refused, with the reason | A |
| my pronouns are they/them | F | can be forgotten | check every reply | one fast check per reply | B |
| lead with the answer | F | can be forgotten | check every reply | one fast check per reply | B |
| don't fill gaps with plausible detail | F | can be forgotten | none possible | none | F |
| gofmt clean (already in rules.json) | B | caught after the fact | none possible | none | B |

Rule in the user's own words, shortened, no section numbers. Same situation, same words,
every row. Close with one line: N rules can improve, M cannot. No commands: the user moves a
rule with `/rules:add-rule` and knows it.

## The one-row result of add-rule

| Rule | Grade | Held by | Proof |
| :-- | :-- | :-- | :-- |
| never run `sed -i` | A | blocked before it runs, even with the plugin off | self-test passed; tried it live, refused |
