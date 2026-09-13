# Plain words for every mechanism

Every table the skills print uses these phrases and only these. No rung numbers, no hook
names, no field names in a table cell. The mechanism's real name goes in a footnote or not at
all.

| Mechanism | Say | Strength |
| :-- | :-- | :-- |
| a sentence in CLAUDE.md / a memory file | Claude reads it once, can forget it | weak |
| `.claude/rules/<lang>.md` with `paths:` | Claude reads it when it opens that kind of file, can forget it | weak |
| behaviour `when: always` | reminded at every session start | medium |
| behaviour `when: turn` | reminded before every reply | medium |
| behaviour `check: true` | checked after every reply, sent back if broken | strong |
| `post` check | checked after every edit to that file | strong |
| `gate` | "done" is blocked until it passes | strong |
| `refuse` (edit, path, command) | blocked before it happens | strongest |
| `permissions.deny` | blocked before it happens, even with the plugin off | strongest |
| nothing can check it | prose only; Claude reads it, can forget it | weak |

## The audit table

Three columns. Rule in the user's own words, shortened; no section numbers.

| Rule | Now | Better |
| :-- | :-- | :-- |
| never run `sed -i` | CLAUDE.md: Claude reads it once, can forget it (weak) | blocked before it happens, even with the plugin off (strongest). `/rules:add-rule "never run sed -i"` |
| my pronouns are they/them | CLAUDE.md: Claude reads it once, can forget it (weak) | reminded every session start and checked after every reply (strong). `/rules:add-rule "my pronouns are they/them"` |
| lead with the answer | CLAUDE.md (weak) | reminded before every reply and checked after it (strong). `/rules:add-rule "lead with the answer"` |
| don't fill gaps with plausible detail | CLAUDE.md (weak) | prose only; nothing can check it (weak). Leave it. |

A rule already at its best place gets "already there" in Better. A rule that cannot move
says so and says "Leave it." Close with one line: N rules could move up, M are already held,
K are prose for good.

## The one-row result of add-rule

| Rule | Now held by | Proof |
| :-- | :-- | :-- |
| never run `sed -i` | blocked before it happens, even with the plugin off (strongest) | self-test passed; tried it live, refused |
