#!/usr/bin/env bash
# Black-box test of hooks/rules.py: a throwaway repo, a config, and synthetic
# hook events piped in exactly as Claude Code would send them. Asserts on the
# JSON the script prints, its stderr, and its exit code. No model involved.
# `silent` means: exit 0, nothing on stdout, nothing on stderr. A crash is never
# mistaken for an allow.
set -uo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
PY="${RULES_PY:-$HERE/hooks/rules.py}"   # override to point the suite at a mutant
TMP="$(mktemp -d)"
export HOME="$TMP/home"; mkdir -p "$HOME/.claude"
unset CLAUDE_CONFIG_DIR CLAUDE_PROJECT_DIR
trap 'rm -rf "$TMP"' EXIT
fail=0; pass=0
ERR="$TMP/stderr"; RCF="$TMP/rc"; RC=0
rc() { cat "$RCF" 2>/dev/null || echo 0; }

has()    { [[ "$3" == *"$2"* ]] && { pass=$((pass+1)); echo "ok   $1"; } || { fail=$((fail+1)); echo "FAIL $1"; echo "     wanted: $2"; echo "     got: ${3:0:400}"; }; }
lacks()  { [[ "$3" != *"$2"* ]] && { pass=$((pass+1)); echo "ok   $1"; } || { fail=$((fail+1)); echo "FAIL $1"; echo "     must not contain: $2"; echo "     got: ${3:0:400}"; }; }
silent() { [[ -z "$2" && $(rc) -eq 0 && ! -s "$ERR" ]] && { pass=$((pass+1)); echo "ok   $1"; } || { fail=$((fail+1)); echo "FAIL $1"; echo "     expected exit 0 and no output; exit=$(rc) stdout=${2:0:200} stderr=$(head -c 200 "$ERR")"; }; }
exit2()  { [[ $(rc) -eq 2 ]] && { pass=$((pass+1)); echo "ok   $1"; } || { fail=$((fail+1)); echo "FAIL $1 (exit $(rc), stderr: $(head -c 200 "$ERR"))"; }; }

REPO="$TMP/repo"; mkdir -p "$REPO" && cd "$REPO" && git init -q && mkdir -p .claude x docs sub
cat > .claude/rules.json <<'JSON'
{
  "version": 1,
  "gate": {"command": "./gate.sh", "env": {"GATE_RC_FROM_ENV": "7"}, "tailLines": 2},
  "bash": {"refuse": [{"pattern": "\\bsed\\s+(-[a-zA-Z]*i|--in-place)", "reason": "no in-place edits", "selftest": "sed -i 's/a/b/' f"}]},
  "paths": {"refuse": [{"glob": "**/*.md", "unless": ["docs/**"], "reason": "markdown only under docs/", "selftest": "notes/x.md"}]},
  "languages": {
    "go": {
      "paths": ["**/*.go"],
      "exclude": ["**/vendor/**"],
      "roots": ["go.mod"],
      "refuse": [{"pattern": "^\\s*//", "unless": "^\\s*//go:", "reason": "no comments in Go", "selftest": "// explain", "selftestAllowed": "//go:embed x"}],
      "post": [{"run": "gofmt -l {file}", "failOnOutput": true, "timeout": 30}]
    },
    "web": {
      "paths": ["site/**/*.{ts,svelte}", "site/**/[ab].vue"],
      "roots": ["package.json"],
      "post": [
        {"run": "cd {root} && echo ROOT=$(basename \"$PWD\") PKG={pkg} && exit 5", "timeout": 30},
        {"run": "echo passing-output", "failOnOutput": false, "timeout": 30},
        {"run": "echo noise-on-stderr >&2", "failOnOutput": true, "timeout": 30},
        {"run": "exit 3", "timeout": 30},
        {"run": "sleep 3", "timeout": 1}
      ]
    }
  }
}
JSON
cat > gate.sh <<'SH'
#!/bin/sh
echo "gate line 1"; echo "gate line 2"; echo "gate line 3"
[ -n "${GATE_RC_FROM_ENV:-}" ] && echo "env reached the gate"
[ -n "${GATE_WRITES:-}" ] && echo artifact > coverage.out
exit "${GATE_RC:-0}"
SH
chmod +x gate.sh
printf 'package x\n\nfunc F() int { return 1 }\n' > x/ok.go
printf 'package x\n\nfunc   F() int {return 1}\n' > x/bad.go
printf 'package x\n\n// old comment\nfunc G() {}\n' > x/legacy.go
printf 'package x\n' > x/existing.md.go
mkdir -p site/mod/inner && printf '{}' > site/mod/package.json && printf '' > site/mod/inner/a.ts && printf '' > site/mod/inner/a.vue && printf '' > site/mod/inner/c.vue
git add -A && git -c user.email=t@t -c user.name=t commit -qm init

ev()  { python3 "$PY" "$@" 2>"$ERR"; echo $? > "$RCF"; }
E()   { printf '{"cwd":"%s",%s}' "${CWD:-$REPO}" "$1"; }   # every real event carries cwd
S='"session_id":"s1","scratchpad_dir":"'"$TMP"'"'

echo "# trust"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/ok.go","old_string":"a","new_string":"// why"}' | ev pre-edit)
has   "untrusted config: refuse rules still apply" '"permissionDecision": "deny"' "$out"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/bad.go"},"tool_response":{}' | ev post-edit)
has   "untrusted config: post-edit commands are skipped with a notice" 'not trusted' "$out"
lacks "untrusted config: gofmt did not run" '$ gofmt' "$out"
printf '{"cwd":"%s","tool_name":"Edit","tool_input":{"file_path":"x/ok.go","new_string":"x"},%s}' "$REPO" "$S" | ev pre-edit
out=$(E "$S" | GATE_RC=1 ev gate stop)
has   "untrusted config: the gate does not run; the user is told" 'not trusted' "$out"
lacks "untrusted config: the gate did not block" '"decision": "block"' "$out"
out=$(E "$S" | ev session-start)
has   "session-start names the config and rule count (1 bash + 1 path + 1 refuse + 6 post + gate)" 'loaded, 10 rules' "$out"
has   "session-start says commands are not trusted" 'NOT trusted' "$out"
out=$(cd "$REPO" && ev selftest; cat "$ERR")
has   "selftest fails an untrusted config" 'FAIL not trusted' "$out"
out=$(cd "$REPO" && ev enable)
has   "trust records the hash" 'recorded' "$out"
[[ -s "$HOME/.claude/rules-trusted.json" ]] && { pass=$((pass+1)); echo "ok   trust file written under the config home"; } || { fail=$((fail+1)); echo "FAIL no trust file"; }
out=$(E "$S" | ev session-start)
has   "session-start now says trusted" 'commands trusted' "$out"
printf '\n' >> .claude/rules.json
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/bad.go"},"tool_response":{}' | ev post-edit)
has   "editing the config revokes trust (hash changed)" 'not trusted' "$out"
(cd "$REPO" && ev enable >/dev/null)
out=$(cd "$REPO" && ev disable)
has   "disable says so" 'disabled on this machine' "$out"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/ok.go","old_string":"a","new_string":"// why"}' | ev pre-edit)
silent "disabled: refuse rules are off too" "$out"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/bad.go"},"tool_response":{}' | ev post-edit)
silent "disabled: post-edit is off" "$out"
out=$(E "$S" | ev session-start)
has   "disabled: session-start says DISABLED" 'DISABLED' "$out"
out=$(cd "$REPO" && ev enable)
has   "enable after disable re-trusts" 'enabled' "$out"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/ok.go","old_string":"a","new_string":"// why"}' | ev pre-edit)
has   "enabled again: refuse rules are back" '"permissionDecision": "deny"' "$out"
rm -f "$TMP"/rules-gate-*

echo "# pre-edit"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"'"$REPO"'/x/ok.go","old_string":"a","new_string":"// why\nx := 1"}' | ev pre-edit)
has   "go comment refused (absolute path)" '"permissionDecision": "deny"' "$out"
has   "refusal names the rule" 'no comments in Go' "$out"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/ok.go","old_string":"a","new_string":"// why"}' | ev pre-edit)
has   "go comment refused (relative path)" '"permissionDecision": "deny"' "$out"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/ok.go","old_string":"a","new_string":"//go:embed f\nvar f string"}' | ev pre-edit)
silent "go: directive passes the unless" "$out"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/vendor/v.go","old_string":"a","new_string":"// vendored"}' | ev pre-edit)
silent "exclude wins over paths on Edit" "$out"
out=$(E '"tool_name":"Write","tool_input":{"file_path":"x/legacy.go","content":"package x\n\n// old comment\nfunc G() { return }\n"}' | ev pre-edit)
silent "Write that keeps an old violating line but adds none is allowed" "$out"
out=$(E '"tool_name":"Write","tool_input":{"file_path":"x/legacy.go","content":"package x\n\n// old comment\n// new comment\nfunc G() {}\n"}' | ev pre-edit)
has   "Write that adds a violating line is refused" 'new comment' "$out"
out=$(E '"tool_name":"Write","tool_input":{"file_path":"'"$TMP"'/scratch/notes.go","content":"// outside the project"}' | ev pre-edit)
silent "a file outside the project is not governed" "$out"
mkdir -p "$TMP/repo2/x"; out=$(E '"tool_name":"Write","tool_input":{"file_path":"'"$TMP"'/repo2/x/n.go","content":"// sibling dir sharing the prefix"}' | ev pre-edit)
silent "a sibling directory whose name starts with the project's is outside" "$out"
out=$(E '"tool_name":"Write","tool_input":{"file_path":"x/a.ts","content":"// fine in ts"}' | ev pre-edit)
silent "another language is untouched" "$out"
out=$(cd "$TMP" && CWD="$REPO/sub" E '"tool_name":"Edit","tool_input":{"file_path":"'"$REPO"'/x/ok.go","old_string":"a","new_string":"// after cd"}' | ev pre-edit)
has   "the event's cwd, in a subdirectory after a Bash cd, still finds the repo config (process cwd elsewhere)" '"permissionDecision": "deny"' "$out"

OUTER="$TMP/outer"; mkdir -p "$OUTER/proj/.claude" && (cd "$OUTER" && git init -q)
printf '{"languages":{"go":{"paths":["**/*.go"],"refuse":[{"pattern":"^\\\\s*//","reason":"inner project rule"}]}}}' > "$OUTER/proj/.claude/rules.json"
printf 'package p\n' > "$OUTER/proj/p.go"
out=$(cd "$TMP" && CWD="$OUTER/proj" E '"tool_name":"Edit","tool_input":{"file_path":"'"$OUTER"'/proj/p.go","old_string":"a","new_string":"// c"}' | ev pre-edit)
has   "a project inside a larger git repo (home under git, a monorepo folder) uses its own config, not the git top level" 'inner project rule' "$out"

echo "# paths"
out=$(E '"tool_name":"Write","tool_input":{"file_path":"notes/x.md","content":"# hi"}' | ev pre-edit)
has   "markdown outside docs refused" 'markdown only under docs/' "$out"
out=$(E '"tool_name":"Write","tool_input":{"file_path":"docs/x.md","content":"# hi"}' | ev pre-edit)
silent "markdown under docs allowed (unless list)" "$out"
printf '# old\n' > notes.md; git add notes.md; git -c user.email=t@t -c user.name=t commit -qm md
out=$(E '"tool_name":"Write","tool_input":{"file_path":"notes.md","content":"# rewritten"}' | ev pre-edit)
silent "paths.refuse applies to creation only: rewriting an existing file is allowed" "$out"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"other.md","old_string":"a","new_string":"b"}' | ev pre-edit)
silent "paths.refuse does not apply to Edit" "$out"

echo "# globs"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"site/mod/inner/a.vue"},"tool_response":{}' | ev post-edit)
has   "[ab] matches a.vue" 'checks failed on site/mod/inner/a.vue' "$out"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"site/mod/inner/c.vue"},"tool_response":{}' | ev post-edit)
silent "[ab] does not match c.vue" "$out"
printf '' > site/mod/inner/b.svelte
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"site/mod/inner/b.svelte"},"tool_response":{}' | ev post-edit)
has   "{ts,svelte}: the second alternative matches" 'checks failed on site/mod/inner/b.svelte' "$out"

echo "# pre-bash"
out=$(E '"tool_name":"Bash","tool_input":{"command":"sed -i s/a/b/ x/ok.go"}' | ev pre-bash)
has   "sed -i refused" 'no in-place edits' "$out"
out=$(E '"tool_name":"Bash","tool_input":{"command":"sed -n 1,3p x/ok.go"}' | ev pre-bash)
silent "read-only sed allowed" "$out"

echo "# post-edit"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/bad.go"},"tool_response":{}' | ev post-edit)
has   "gofmt: misformatted file blocks" '"decision": "block"' "$out"
has   "gofmt: the reason quotes the command" '$ gofmt -l' "$out"
has   "gofmt: the reason carries gofmt output (the path)" 'x/bad.go\n' "$out"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/ok.go"},"tool_response":{}' | ev post-edit)
silent "gofmt: clean file is silent" "$out"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"site/mod/inner/a.ts"},"tool_response":{}' | ev post-edit)
has   "{root} is the nearest package.json and {pkg} is relative to it" 'ROOT=mod PKG=./inner' "$out"
lacks "failOnOutput ignores stderr" 'noise-on-stderr' "$out"
has   "non-zero exit fails without failOnOutput" '$ exit 3\n(exit 3, no output)' "$out"
lacks "failOnOutput:false with output and exit 0 is not a failure" 'passing-output' "$out"
has   "a check past its timeout is reported as timed out" 'timed out after 1s' "$out"

echo "# gate: when=changed (default)"
out=$(E "$S" | GATE_RC=1 ev gate stop)
silent "nothing touched yet this session: the gate does not run (red would have blocked)" "$out"
printf '{"cwd":"%s","tool_name":"Bash","tool_input":{"command":"ls"},%s}' "$REPO" "$S" | ev pre-bash
out=$(E "$S" | GATE_RC=0 ev gate stop)
silent "touched (a Bash ran) + green gate: silent" "$out"
out=$(E "$S" | GATE_RC=1 ev gate stop)
silent "unchanged tree after a green run: gate skipped even if it would be red now" "$out"
echo dirty >> x/ok.go
printf '{"cwd":"%s","tool_name":"Edit","tool_input":{"file_path":"x/ok.go","new_string":"x"},%s}' "$REPO" "$S" | ev pre-edit
out=$(E "$S" | GATE_RC=1 ev gate stop)
has   "edited + red gate blocks the stop" '"decision": "block"' "$out"
has   "reason carries only tailLines of output" 'gate line 3' "$out"
lacks "tailLines drops the earlier lines" 'gate line 1' "$out"
has   "gate env reaches the command" 'env reached the gate' "$out"
out=$(E "$S"',"stop_hook_active":true' | GATE_RC=1 ev gate stop)
silent "red, then a Stop with no edit in between: the gate spoke once, Claude may stop" "$out"
printf '{"cwd":"%s","tool_name":"Edit","tool_input":{"file_path":"x/ok.go","new_string":"y"},%s}' "$REPO" "$S" | ev pre-edit
echo more >> x/ok.go
out=$(E "$S" | GATE_RC=1 ev gate stop)
has   "edit again while red: the gate runs and blocks again" '"decision": "block"' "$out"
printf '{"cwd":"%s","tool_name":"Edit","tool_input":{"file_path":"x/ok.go","new_string":"z"},%s}' "$REPO" "$S" | ev pre-edit
out=$(E "$S" | GATE_RC=0 ev gate stop)
silent "touched but tree unchanged since the last run: skipped without running" "$out"
git checkout -q x/ok.go
printf '{"cwd":"%s","tool_name":"Edit","tool_input":{"file_path":"x/ok.go","new_string":"z"},%s}' "$REPO" "$S" | ev pre-edit
out=$(E "$S" | GATE_RC=0 GATE_WRITES=1 ev gate stop)
silent "green gate that writes coverage.out is silent" "$out"
printf '{"cwd":"%s","tool_name":"Bash","tool_input":{"command":"ls"},%s}' "$REPO" "$S" | ev pre-bash
out=$(E "$S" | GATE_RC=1 ev gate stop)
silent "the gate's own output file does not count as a change (fingerprint taken after the run)" "$out"
rm -f coverage.out
printf '{"cwd":"%s","tool_name":"Bash","tool_input":{"command":"ls"},%s}' "$REPO" "$S" | ev pre-bash
echo dirty >> x/ok.go
out=$(E "$S" | GATE_RC=1 ev gate task)
exit2 "task: red gate exits 2"
has   "task: refusal carries the reason on stderr" 'gate is red' "$(cat "$ERR")"
out=$(E "$S" | GATE_RC=1 ev gate other)
silent "an event not in gate.on is ignored" "$out"
git checkout -q x/ok.go

echo "# gate: when=dirty"
DIRTY="$TMP/dirty"; mkdir -p "$DIRTY/.claude" && cd "$DIRTY" && git init -q
printf '{"gate":{"command":"exit 1","when":"dirty","on":["stop"]}}' > .claude/rules.json
printf 'a\n' > f.txt && git add -A && git -c user.email=t@t -c user.name=t commit -qm init
(ev enable >/dev/null)
S2='"session_id":"s2","scratchpad_dir":"'"$TMP"'"'
printf 'untracked\n' > u.txt
out=$(CWD="$DIRTY" E "$S2" | ev gate stop)
silent "dirty: an untracked file alone does not run the gate" "$out"
echo b >> f.txt
out=$(CWD="$DIRTY" E "$S2" | ev gate stop)
has   "dirty: a modified tracked file runs it" '"decision": "block"' "$out"
out=$(CWD="$DIRTY" E "$S2" | ev gate task)
silent "dirty: on=[stop] means TaskCompleted is ignored" "$out"
cd "$REPO"

echo "# fail closed"
cp .claude/rules.json "$TMP/good.json"; printf '{"languages":{"go":{"paths":["**/*.go"],"refuse":[{"pattern":"(","reason":"bad regex"}]}}}' > .claude/rules.json
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/ok.go","old_string":"a","new_string":"b"}' | ev pre-edit)
exit2 "a broken regex blocks the edit instead of allowing it"
has   "the block names the error" 'unterminated subpattern' "$(cat "$ERR")"
printf '{bad json' > .claude/rules.json
out=$(E "$S" | ev gate stop)
exit2 "unparseable config blocks the stop"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/ok.go"},"tool_response":{}' | ev post-edit)
has   "post-edit cannot block, so it reports the crash beside the result" '"decision": "block"' "$out"
cp "$TMP/good.json" .claude/rules.json; (cd "$REPO" && ev enable >/dev/null)

echo "# worktree"
git -c user.email=t@t -c user.name=t commit -qam "track config" 2>/dev/null; git add -A; git -c user.email=t@t -c user.name=t commit -qm "track config" 2>/dev/null
WT="$TMP/wt"; git worktree add -q "$WT" -b probe
(cd "$WT" && ev enable >/dev/null)
out=$(cd "$TMP" && CWD="$WT/x" E '"tool_name":"Edit","tool_input":{"file_path":"'"$WT"'/x/ok.go","old_string":"a","new_string":"// in the worktree"}' | ev pre-edit)
has   "worktree: a subdirectory cwd resolves to the worktree root and its tracked config" '"permissionDecision": "deny"' "$out"
has   "worktree: the refused path is relative to the worktree, not the main checkout" 'refused edit to x/ok.go' "$out"
S3='"session_id":"s3","scratchpad_dir":"'"$TMP"'"'
printf '{"cwd":"%s","tool_name":"Edit","tool_input":{"file_path":"x/ok.go","new_string":"x"},%s}' "$WT" "$S3" | ev pre-edit
echo wt-dirty >> "$WT/x/ok.go"
out=$(CWD="$WT" E "$S3" | GATE_RC=1 ev gate stop)
has   "worktree: the gate runs in the worktree and blocks" '"decision": "block"' "$out"
[[ -z "$(git -C "$REPO" status --porcelain)" ]] && { pass=$((pass+1)); echo "ok   worktree: the main checkout was not touched"; } || { fail=$((fail+1)); echo "FAIL main checkout dirty: $(git -C "$REPO" status --porcelain)"; }
git worktree remove --force "$WT"

echo "# selftest"
out=$(cd "$REPO" && ev selftest; cat "$ERR")
has   "selftest passes the suite's config" 'RESULT: PASS' "$out"
has   "selftest proves the unless line" 'unless' "$out"
printf '{"languages":{"go":{"paths":["**/*.go"],"post":[{"run":"gofmt -l {file}","timeout":200},{"run":"go vet","timeout":200}]}},"gate":{"command":"./gate.sh","timeout":9999}}' > .claude/rules.json
out=$(cd "$REPO" && ev selftest; cat "$ERR")
has   "selftest: post timeouts over the budget FAIL" 'post timeouts sum to 400s' "$out"
has   "selftest: gate timeout over the budget FAIL" 'gate: timeout 9999s' "$out"
printf '{"languages":{"go":{"paths":["**/*.go"],"post":["no-such-tool-xyz {file}"]}},"gate":{"command":"./no-such-gate.sh"}}' > .claude/rules.json
out=$(cd "$REPO" && ev selftest; cat "$ERR")
has   "selftest: missing tool FAILs" 'no-such-tool-xyz` not on PATH' "$out"
has   "selftest: missing gate FAILs" 'no-such-gate.sh` not on PATH' "$out"
cp "$TMP/good.json" .claude/rules.json; (cd "$REPO" && ev enable >/dev/null)

echo "# scope"
mv .claude/rules.json "$HOME/.claude/rules.json"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/ok.go","old_string":"a","new_string":"// c"}' | ev pre-edit)
has   "user-scope ~/.claude/rules.json is the fallback" '"permissionDecision": "deny"' "$out"
mkdir -p "$TMP/cfghome"; mv "$HOME/.claude/rules.json" "$TMP/cfghome/rules.json"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/ok.go","old_string":"a","new_string":"// c"}' | CLAUDE_CONFIG_DIR="$TMP/cfghome" ev pre-edit)
has   "CLAUDE_CONFIG_DIR replaces ~/.claude for the user scope" '"permissionDecision": "deny"' "$out"
rm "$TMP/cfghome/rules.json"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/ok.go","old_string":"a","new_string":"// c"}' | ev pre-edit)
silent "no config anywhere: every event is a no-op" "$out"

echo "# behaviour rules, ids, toggles, sync"
BEH="$TMP/beh"; mkdir -p "$BEH/.claude" && cd "$BEH" && git init -q
cat > .claude/rules.json <<'JSON'
{
  "languages": {"go": {"paths": ["**/*.go"], "refuse": [
    {"id": "no-go-comments", "pattern": "^\\s*//", "reason": "no comments", "selftest": "// x"},
    {"id": "no-panic", "pattern": "\\bpanic\\(", "reason": "no panic", "selftest": "panic(err)", "enabled": false}
  ], "post": [{"id": "probe", "run": "exit 4", "timeout": 5}]}},
  "behaviour": [
    {"id": "they-them", "rule": "Use they/them for the user's pronouns.", "when": "always", "check": true},
    {"id": "facts-read", "rule": "Never state what a file does without having read it this turn.", "when": "always", "check": "transcript"},
    {"id": "tldr", "rule": "Answer in TLDR form: lead with the answer.", "when": "turn"},
    {"id": "off-rule", "rule": "This one is off.", "when": "always", "enabled": false}
  ]
}
JSON
printf 'package x\n' > x.go && git add -A && git -c user.email=t@t -c user.name=t commit -qm init
(ev enable >/dev/null)
S4='"session_id":"s4","scratchpad_dir":"'"$TMP"'"'
out=$(CWD="$BEH" E "$S4" | ev session-start)
has   "session-start injects an 'always' behaviour rule" 'they/them' "$out"
lacks "session-start skips a disabled behaviour rule" 'This one is off' "$out"
lacks "session-start does not inject 'turn' rules" 'TLDR' "$out"
has   "session-start counts enabled rules only (1 refuse on, 1 off; 1 post; 3 behaviour on, 1 off)" 'loaded, 5 rules' "$out"
out=$(CWD="$BEH" E "$S4"',"prompt":"hi"' | ev prompt-submit)
has   "prompt-submit injects a 'turn' rule" 'TLDR' "$out"
lacks "prompt-submit does not inject 'always' rules" 'they/them' "$out"
out=$(CWD="$BEH" E '"tool_name":"Edit","tool_input":{"file_path":"x.go","old_string":"a","new_string":"panic(err)"}' | ev pre-edit)
silent "a disabled refuse rule does not fire" "$out"
out=$(CWD="$BEH" E '"tool_name":"Edit","tool_input":{"file_path":"x.go","old_string":"a","new_string":"// c"}' | ev pre-edit)
has   "an enabled refuse rule beside it still fires" 'no comments' "$out"
out=$(ev list)
has   "list shows the disabled rule as off" 'off  no-panic' "$out"
has   "list shows the behaviour mechanism" 'SessionStart context + Stop prompt-hook check' "$out"
out=$(ev toggle-rule no-panic)
has   "toggle-rule flips an off rule on and says so" 'no-panic is now ON' "$out"
out=$(ev toggle-rule no-panic off)
has   "toggle-rule off forces off" 'no-panic is now OFF' "$out"
out=$(ev enable-rule no-panic)
has   "enable-rule reports" 'no-panic is now ON' "$out"
out=$(CWD="$BEH" E '"tool_name":"Edit","tool_input":{"file_path":"x.go","old_string":"a","new_string":"panic(err)"}' | ev pre-edit)
has   "enabled rule fires" 'no panic' "$out"
out=$(CWD="$BEH" E '"tool_name":"Edit","tool_input":{"file_path":"x.go"},"tool_response":{}' | ev post-edit)
has   "the toggle's write kept the file trusted: commands still run" '(exit 4' "$out"
out=$(ev disable-rule no-go-comments)
out=$(CWD="$BEH" E '"tool_name":"Edit","tool_input":{"file_path":"x.go","old_string":"a","new_string":"// c"}' | ev pre-edit)
silent "disable-rule turns a rule off by id" "$out"
out=$(ev disable-rule nope 2>&1); rc=$(rc)
has   "unknown id is an error" 'no rule with id' "$out"
grep -q 'they/them' .claude/settings.json && { pass=$((pass+1)); echo "ok   sync wrote the Stop prompt hook with the checked rule"; } || { fail=$((fail+1)); echo "FAIL no prompt hook in settings.json: $(cat .claude/settings.json 2>/dev/null | head -c 300)"; }
python3 -c "import json;s=json.load(open('.claude/settings.json'));hs=[h for g in s['hooks']['Stop'] for h in g['hooks'] if (h.get('statusMessage') or '').startswith('rules:')];assert len(hs)==1 and hs[0]['type']=='agent' and '\$ARGUMENTS' in hs[0]['prompt'] and 'transcript_path' in hs[0]['prompt'] and 'they/them' in hs[0]['prompt'] and 'having read it' in hs[0]['prompt'] and 'Rules 1-1 are judged on the reply alone' in hs[0]['prompt'], hs" && { pass=$((pass+1)); echo "ok   one Stop hook only: an agent hook carrying the reply rules and the transcript rules"; } || { fail=$((fail+1)); echo "FAIL Stop hook shapes: $(cat .claude/settings.json | head -c 600)"; }
out=$(ev disable-rule facts-read); out=$(ev sync)
python3 -c "import json;s=json.load(open('.claude/settings.json'));hs=[h for g in s['hooks']['Stop'] for h in g['hooks'] if (h.get('statusMessage') or '').startswith('rules:')];assert len(hs)==1 and hs[0]['type']=='prompt' and 'they/them' in hs[0]['prompt'], hs" && { pass=$((pass+1)); echo "ok   with no transcript rule left, the single hook is the cheaper prompt hook"; } || { fail=$((fail+1)); echo "FAIL prompt fallback: $(cat .claude/settings.json | head -c 600)"; }
(ev enable-rule facts-read >/dev/null)
printf '{"permissions":{"deny":["Bash(rm -rf *)"]},"hooks":{"Stop":[{"hooks":[{"type":"command","command":"echo mine"}]}]}}' > .claude/settings.json
out=$(ev sync)
python3 -c "import json;s=json.load(open('.claude/settings.json'));assert s['permissions']['deny']==['Bash(rm -rf *)'];st=s['hooks']['Stop'];assert any(h.get('command')=='echo mine' for g in st for h in g['hooks']);assert sum(1 for g in st for h in g['hooks'] if h.get('statusMessage','').startswith('rules:'))==1" && { pass=$((pass+1)); echo "ok   sync keeps foreign settings and hooks, owns exactly one Stop entry"; } || { fail=$((fail+1)); echo "FAIL sync clobbered settings: $(cat .claude/settings.json)"; }
out=$(ev disable-rule they-them); out=$(ev disable-rule facts-read)
python3 -c "import json;s=json.load(open('.claude/settings.json'));st=s['hooks']['Stop'];assert not any(h.get('statusMessage','').startswith('rules:') for g in st for h in g['hooks'])" && { pass=$((pass+1)); echo "ok   disabling the last checked rules removes both hooks"; } || { fail=$((fail+1)); echo "FAIL check hooks remained"; }
(ev enable-rule facts-read >/dev/null)
out=$(ev toggle)
has   "toggle with no id flips the repo config off" 'disabled on this machine' "$out"
out=$(ev toggle)
has   "toggle again flips it on" 'enabled' "$out"
out=$(ev toggle off); out=$(ev toggle on)
has   "toggle on forces on" 'enabled' "$out"
printf '{"behaviour":[{"id":"user-fact","rule":"A user-level fact that holds in every repo.","when":"always"}]}' > "$HOME/.claude/rules.json"
out=$(CWD="$BEH" E "$S4" | ev session-start)
has   "user-scope behaviour rules apply alongside a project config" 'user-level fact' "$out"
rm "$HOME/.claude/rules.json"
cd "$REPO"

echo "# turn-summary"
TR="$TMP/transcript.jsonl"
python3 - "$TR" <<'PY'
import json,sys
rows=[
 {"type":"user","message":{"content":"first question"}},
 {"type":"assistant","message":{"content":[{"type":"tool_use","name":"Read","input":{"file_path":"/old/a.go"}}]}},
 {"type":"user","message":{"content":[{"type":"tool_result","content":"..."}]}},
 {"type":"assistant","message":{"content":[{"type":"text","text":"old reply"}]}},
 {"type":"user","message":{"content":"Stop hook feedback:\nsomething"}},
 {"type":"assistant","message":{"content":[{"type":"text","text":"old reply, rewritten"}]}},
 {"type":"user","message":{"content":"<command-name>/x</command-name> expanded skill text that is the human turn"}},
 {"type":"user","message":{"content":"second question: what does main.go do"}},
 {"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"grep -n main main.go"}}]}},
 {"type":"user","message":{"content":[{"type":"tool_result","content":"3:func main"}]}},
 {"type":"assistant","message":{"content":[{"type":"tool_use","name":"Write","input":{"file_path":"/p/notes.md","content":"x"}}]}},
 {"type":"user","message":{"content":[{"type":"tool_result","content":"ok"}]}},
 {"type":"assistant","message":{"content":[{"type":"text","text":"main.go defines main()."}]}},
]
with open(sys.argv[1],'w') as f:
    for r in rows: f.write(json.dumps(r)+"\n")
PY
out=$(python3 "$PY" turn-summary "$TR")
has   "turn-summary starts at the last human message" 'HUMAN MESSAGE (start of turn): second question' "$out"
has   "turn-summary lists the turn's tool calls in order" '1. Bash: grep -n main main.go' "$out"
has   "turn-summary lists the Write with its path" '2. Write: /p/notes.md' "$out"
python3 -c "
s=open('/dev/stdin').read(); a=s.index('TOOL CALLS THIS TURN'); b=s.index('READ OR RUN EARLIER'); c=s.index('FINAL REPLY')
assert '/old/a.go' not in s[a:b], 'previous turn leaked into this turn'
assert '- Read: /old/a.go' in s[b:c], 'earlier read missing from the session section'
" <<<"$out" && { pass=$((pass+1)); echo "ok   turn-summary keeps the previous turn's Read out of this turn but lists it as earlier evidence"; } || { fail=$((fail+1)); echo "FAIL earlier-evidence section: ${out:0:600}"; }
has   "turn-summary ends with the final reply" 'FINAL REPLY:
main.go defines main().' "$out"
has   "turn-summary counts" 'TOOL CALLS THIS TURN (2)' "$out"

echo "# checks off / on (quiet mode)"
cd "$BEH"
out=$(ev checks off)
has   "checks off parks every check (they-them and facts-read)" 'checks off: 2 rule(s)' "$out"
python3 -c "import json;s=json.load(open('.claude/settings.json'));assert not any((h.get('statusMessage') or '').startswith('rules:') for g in s.get('hooks',{}).get('Stop',[]) for h in g['hooks'])" && { pass=$((pass+1)); echo "ok   checks off: no rules Stop hook remains"; } || { fail=$((fail+1)); echo "FAIL Stop hook remained after checks off"; }
out=$(CWD="$BEH" E "$S4" | ev session-start)
has   "checks off: rules are still delivered" 'Never state what a file' "$out"
out=$(ev checks on)
has   "checks on restores them" 'checks on: 2 rule(s)' "$out"
python3 -c "import json;d=json.load(open('.claude/rules.json'));b={x['id']:x for x in d['behaviour']};assert b['they-them']['check'] is True and b['facts-read']['check']=='transcript' and 'checkWas' not in b['they-them']" && { pass=$((pass+1)); echo "ok   checks on restores each rule's original check kind"; } || { fail=$((fail+1)); echo "FAIL restore: $(cat .claude/rules.json | head -c 400)"; }
cd "$REPO"

echo "# ask / deny / judge / watch / agents / lsp"
FIVE="$TMP/five"; mkdir -p "$FIVE/.claude/agents" && cd "$FIVE" && git init -q
cat > .claude/rules.json <<'JSON'
{
  "permissions": {
    "ask": [{"id": "ask-push", "rule": "Bash(git push *)", "reason": "ask me before any push"}],
    "deny": [{"id": "no-force", "rule": "Bash(git push --force *)", "reason": "never force-push"},
             {"id": "off-deny", "rule": "Bash(rm -rf *)", "reason": "off", "enabled": false}]
  },
  "judge": [{"id": "gen-dir", "rule": "Files under generated/ are only edited by running the generator.", "tools": "Edit|Write", "if": "Edit(generated/**)"}],
  "watch": [{"id": "csv-lf", "paths": ["data.csv"], "run": "! grep -q \"$(printf '\\r')\" {file}", "reason": "data.csv must use LF line endings"}],
  "agents": [{"id": "reviewer-readonly", "agent": "reviewer", "disallowedTools": ["Edit", "Write"], "reason": "the reviewer never edits"}],
  "languages": {"go": {"paths": ["**/*.go"], "lsp": "gopls-lsp", "lspBinary": "gopls-does-not-exist-xyz"}}
}
JSON
printf -- '---\nname: reviewer\ndescription: reviews\ntools: Read, Grep\n---\n\nYou review.\n' > .claude/agents/reviewer.md
printf 'a,b\n1,2\n' > data.csv
printf '{"permissions":{"allow":["Bash(ls *)"],"deny":["Read(.env)"]},"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"type":"command","command":"echo theirs"}]}]}}' > .claude/settings.json
git add -A && git -c user.email=t@t -c user.name=t commit -qm init
(ev enable >/dev/null)
S5='"session_id":"s5","scratchpad_dir":"'"$TMP"'"'
out=$(ev sync)
has   "sync reports ask and deny" '1 ask, 1 deny' "$out"
python3 - <<'PY' && { pass=$((pass+1)); echo "ok   sync: ask and deny rules added, theirs kept, disabled deny not added"; } || { fail=$((fail+1)); echo "FAIL sync permissions: $(cat .claude/settings.json)"; }
import json
s=json.load(open('.claude/settings.json')); p=s['permissions']
assert p['allow']==['Bash(ls *)'], p
assert 'Read(.env)' in p['deny'] and 'Bash(git push --force *)' in p['deny'] and 'Bash(rm -rf *)' not in p['deny'], p
assert p['ask']==['Bash(git push *)'], p
PY
python3 - <<'PY' && { pass=$((pass+1)); echo "ok   sync: judge hook written beside theirs, with if and continueOnBlock"; } || { fail=$((fail+1)); echo "FAIL judge hook: $(cat .claude/settings.json)"; }
import json
s=json.load(open('.claude/settings.json')); groups=s['hooks']['PreToolUse']
assert any(h.get('command')=='echo theirs' for g in groups for h in g['hooks'])
ours=[h for g in groups for h in g['hooks'] if (h.get('statusMessage') or '').startswith('rules: judging')]
assert len(ours)==1 and ours[0]['type']=='prompt' and ours[0]['if']=='Edit(generated/**)' and ours[0]['continueOnBlock'] is True and 'generator' in ours[0]['prompt'], ours
PY
grep -q '^disallowedTools: Edit, Write$' .claude/agents/reviewer.md && grep -q '^tools: Read, Grep$' .claude/agents/reviewer.md && { pass=$((pass+1)); echo "ok   sync: agent frontmatter gained disallowedTools, other lines kept"; } || { fail=$((fail+1)); echo "FAIL agent frontmatter: $(cat .claude/agents/reviewer.md)"; }
out=$(ev sync)
python3 -c "import json;p=json.load(open('.claude/settings.json'))['permissions'];assert p['ask'].count('Bash(git push *)')==1 and p['deny'].count('Bash(git push --force *)')==1" && { pass=$((pass+1)); echo "ok   sync twice does not duplicate"; } || { fail=$((fail+1)); echo "FAIL duplicated on second sync"; }
out=$(ev disable-rule ask-push)
python3 -c "import json;p=json.load(open('.claude/settings.json'))['permissions'];assert 'ask' not in p and 'Read(.env)' in p['deny']" && { pass=$((pass+1)); echo "ok   disabling the ask rule removes only our ask entry"; } || { fail=$((fail+1)); echo "FAIL ask removal: $(cat .claude/settings.json)"; }
(ev enable-rule ask-push >/dev/null)
out=$(CWD="$FIVE" E "$S5" | ev session-start)
has   "session-start returns watchPaths for the watched file" '"watchPaths": ["'"$FIVE"'/data.csv"]' "$out"
printf 'a,b\r\n1,2\r\n' > data.csv
out=$(CWD="$FIVE" E "$S5"',"file_path":"'"$FIVE"'/data.csv"' | ev file-changed)
silent "file-changed itself is silent (no decision control)" "$out"
out=$(CWD="$FIVE" E "$S5" | ev gate stop)
has   "the next Stop reports the failed watch check and blocks" 'data.csv must use LF' "$out"
out=$(CWD="$FIVE" E "$S5" | ev gate stop)
silent "reported once; the next Stop is clear" "$out"
printf 'a,b\n1,2\n' > data.csv
out=$(CWD="$FIVE" E "$S5"',"file_path":"'"$FIVE"'/data.csv"' | ev file-changed)
out=$(CWD="$FIVE" E "$S5" | ev gate stop)
silent "a passing watch check records nothing" "$out"
out=$(ev selftest 2>&1)
has   "selftest: ask rule present" 'ask: Bash(git push *)' "$out"
has   "selftest: judge hook present" 'judge: Files under generated/' "$out"
has   "selftest: agent carries disallowedTools" 'agent: reviewer without Edit, Write' "$out"
has   "selftest: watch file exists" 'watch: data.csv' "$out"
has   "selftest: LSP plugin row" 'go: LSP plugin gopls-lsp' "$out"
lacks "selftest: no FAIL except the missing LSP binary" 'FAIL not in settings' "$out"
out=$(ev list)
has   "list shows ask" 'ask-push' "$out"
has   "list shows judge" 'gen-dir' "$out"
has   "list shows watch" 'csv-lf' "$out"
has   "list shows agent" 'reviewer-readonly' "$out"
has   "list shows lsp" 'go-lsp' "$out"
cd "$REPO"

echo "----"
echo "passed $pass, failed $fail"
[[ $fail -eq 0 ]]
