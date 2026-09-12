#!/usr/bin/env bash
# Black-box test of hooks/enforce.py: a throwaway repo, a config, and synthetic
# hook events piped in exactly as Claude Code would send them. Asserts on the
# JSON the script prints and the exit code it returns. No model involved.
# Every assertion names a substring that must appear (or, for silence, checks
# the output is empty); there is no assertion that cannot fail.
set -uo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
PY="${ENFORCE_PY:-$HERE/hooks/enforce.py}"   # override to point the suite at a mutant
TMP="$(mktemp -d)"
export HOME="$TMP/home"; mkdir -p "$HOME/.claude"
trap 'rm -rf "$TMP"' EXIT
fail=0; pass=0

has()    { [[ "$3" == *"$2"* ]] && { pass=$((pass+1)); echo "ok   $1"; } || { fail=$((fail+1)); echo "FAIL $1"; echo "     wanted: $2"; echo "     got: ${3:0:400}"; }; }
lacks()  { [[ "$3" != *"$2"* ]] && { pass=$((pass+1)); echo "ok   $1"; } || { fail=$((fail+1)); echo "FAIL $1"; echo "     must not contain: $2"; echo "     got: ${3:0:400}"; }; }
silent() { [[ -z "$2" ]] && { pass=$((pass+1)); echo "ok   $1"; } || { fail=$((fail+1)); echo "FAIL $1"; echo "     expected no output, got: ${2:0:400}"; }; }

REPO="$TMP/repo"; mkdir -p "$REPO" && cd "$REPO" && git init -q && mkdir -p .claude x docs
cat > .claude/enforce.json <<'JSON'
{
  "version": 1,
  "gate": {"command": "./gate.sh", "env": {"GATE_RC_FROM_ENV": "7"}, "on": ["stop", "task"], "tailLines": 2},
  "bash": {"refuse": [{"pattern": "\\bsed\\s+(-[a-zA-Z]*i|--in-place)", "reason": "no in-place edits", "selftest": "sed -i 's/a/b/' f"}]},
  "paths": {"refuse": [{"glob": "**/*.md", "unless": ["docs/**"], "reason": "markdown only under docs/", "selftest": "notes/x.md"}]},
  "languages": {
    "go": {
      "paths": ["**/*.go"],
      "exclude": ["**/vendor/**"],
      "roots": ["go.mod"],
      "refuse": [{"pattern": "^\\s*//", "unless": "^\\s*//go:", "reason": "no comments in Go", "selftest": "// explain", "selftestAllowed": "//go:embed x"}],
      "post": [{"run": "gofmt -l {file}", "failOnOutput": true}]
    },
    "web": {
      "paths": ["site/**/*.{ts,svelte}"],
      "roots": ["package.json"],
      "post": [
        {"run": "cd {root} && echo ROOT=$(basename \"$PWD\") PKG={pkg} && exit 5", "timeout": 30},
        {"run": "echo passing-output", "failOnOutput": false, "timeout": 30},
        {"run": "echo noise-on-stderr >&2", "failOnOutput": true, "timeout": 30},
        {"run": "exit 3", "timeout": 30}
      ]
    }
  }
}
JSON
cat > gate.sh <<'SH'
#!/bin/sh
echo "gate line 1"; echo "gate line 2"; echo "gate line 3"
[ -n "${GATE_RC_FROM_ENV:-}" ] && echo "env reached the gate"
exit "${GATE_RC:-0}"
SH
chmod +x gate.sh
printf 'package x\n\nfunc F() int { return 1 }\n' > x/ok.go
printf 'package x\n\nfunc   F() int {return 1}\n' > x/bad.go
printf 'package x\n\n// old comment\nfunc G() {}\n' > x/legacy.go
mkdir -p site/mod/inner && printf '{}' > site/mod/package.json && printf '' > site/mod/inner/a.ts
git add -A && git -c user.email=t@t -c user.name=t commit -qm init

ev() { python3 "$PY" "$@"; }
E() { # event-json-body...  -> adds cwd so the script resolves the project like Claude Code would
  printf '{"cwd":"%s",%s}' "$REPO" "$1"
}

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
out=$(E '"tool_name":"Write","tool_input":{"file_path":"x/a.ts","content":"// fine in ts"}' | ev pre-edit)
silent "another language is untouched" "$out"

echo "# paths"
out=$(E '"tool_name":"Write","tool_input":{"file_path":"notes/x.md","content":"# hi"}' | ev pre-edit)
has   "markdown outside docs refused" 'markdown only under docs/' "$out"
out=$(E '"tool_name":"Write","tool_input":{"file_path":"docs/x.md","content":"# hi"}' | ev pre-edit)
silent "markdown under docs allowed (unless list)" "$out"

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

echo "# gate"
S='"session_id":"s1","scratchpad_dir":"'"$TMP"'"'
out=$(E "$S" | GATE_RC=0 ev gate stop)
silent "green gate is silent" "$out"
out=$(E "$S" | GATE_RC=1 ev gate stop)
silent "unchanged tree after a green run: gate skipped even if it would be red now" "$out"
echo dirty >> x/ok.go
out=$(E "$S" | GATE_RC=1 ev gate stop)
has   "changed tree + red gate blocks the stop" '"decision": "block"' "$out"
has   "reason carries only tailLines of output" 'gate line 3' "$out"
lacks "tailLines drops the earlier lines" 'gate line 1' "$out"
has   "gate env reaches the command" 'env reached the gate' "$out"
out=$(E "$S"',"stop_hook_active":true' | GATE_RC=1 ev gate stop)
has   "still red on the retry: still blocked (the cap is Claude Code's, not ours)" '"decision": "block"' "$out"
out=$(E "$S" | GATE_RC=0 ev gate stop)
silent "changed tree + green gate is silent and records the fingerprint" "$out"
out=$(E "$S" | GATE_RC=1 ev gate stop)
silent "same tree again: skipped" "$out"
err=$(E '"task_id":"t1","task_subject":"x"' | GATE_RC=1 ev gate task 2>&1 >/dev/null); rc=$?
[[ $rc -eq 2 ]] && { pass=$((pass+1)); echo "ok   task: red gate exits 2 (task is not run through the fingerprint of the last stop)"; } || { fail=$((fail+1)); echo "FAIL task gate exit $rc: $err"; }
has   "task: refusal carries the reason on stderr" 'gate is red' "$err"
out=$(E "$S" | GATE_RC=1 ev gate other)
silent "an event not in gate.on is ignored" "$out"

echo "# selftest"
out=$(cd "$REPO" && CLAUDE_PROJECT_DIR="$REPO" ev selftest 2>&1); rc=$?
has   "selftest passes on this config" 'RESULT: PASS' "$out"
[[ $rc -eq 0 ]] && { pass=$((pass+1)); echo "ok   selftest exit 0"; } || { fail=$((fail+1)); echo "FAIL selftest exit $rc"; }
has   "selftest proves the unless line" 'unless' "$out"

echo "# scope"
mv .claude/enforce.json "$HOME/.claude/enforce.json"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/ok.go","old_string":"a","new_string":"// c"}' | ev pre-edit)
has   "user-scope ~/.claude/enforce.json is the fallback" '"permissionDecision": "deny"' "$out"
rm "$HOME/.claude/enforce.json"
out=$(E '"tool_name":"Edit","tool_input":{"file_path":"x/ok.go","old_string":"a","new_string":"// c"}' | ev pre-edit)
silent "no config anywhere: every event is a no-op" "$out"

echo "----"
echo "passed $pass, failed $fail"
[[ $fail -eq 0 ]]
