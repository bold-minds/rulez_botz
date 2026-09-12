#!/usr/bin/env bash
# Black-box test of hooks/enforce.py: a throwaway repo, a config, and synthetic
# hook events piped in exactly as Claude Code would send them. Asserts on the
# JSON the script prints and the exit code it returns. No model involved.
set -uo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
PY="${ENFORCE_PY:-$HERE/hooks/enforce.py}"   # override to point the suite at a mutant
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
fail=0
pass=0

check() { # name, expected-substring, actual
  if [[ "$3" == *"$2"* ]]; then pass=$((pass+1)); echo "ok   $1"; else fail=$((fail+1)); echo "FAIL $1"; echo "     expected to contain: $2"; echo "     got: ${3:0:400}"; fi
}

cd "$TMP" && git init -q && mkdir -p .claude x
cat > .claude/enforce.json <<'JSON'
{
  "version": 1,
  "gate": {"command": "./gate.sh", "when": "dirty", "on": ["stop", "task"]},
  "bash": {"refuse": [{"pattern": "\\bsed\\s+(-[a-zA-Z]*i|--in-place)", "reason": "no in-place edits", "selftest": "sed -i 's/a/b/' f"}]},
  "paths": {"refuse": [{"glob": "**/*.md", "unless": ["docs/**"], "reason": "markdown only under docs/", "selftest": "notes/x.md"}]},
  "languages": {
    "go": {
      "paths": ["**/*.go"],
      "exclude": ["**/vendor/**"],
      "refuse": [{"pattern": "^\\s*//", "unless": "^\\s*//go:", "reason": "no comments in Go", "selftest": "// explain", "selftestAllowed": "//go:embed x"}],
      "roots": ["go.mod"],
      "post": [{"run": "gofmt -l {file}", "failOnOutput": true}, {"run": "cd {root} && echo ROOT=$(basename $PWD) PKG={pkg} >&2 && exit 1"}]
    }
  }
}
JSON
mkdir -p mod/inner && printf 'module m\n' > mod/go.mod && printf 'package inner\n' > mod/inner/i.go
printf '#!/bin/sh\nexit "${GATE_RC:-0}"\n' > gate.sh && chmod +x gate.sh
printf 'package x\n\nfunc F() int { return 1 }\n' > x/ok.go
printf 'package x\n\nfunc   F() int {return 1}\n' > x/bad.go
git add -A && git -c user.email=t@t -c user.name=t commit -qm init

export CLAUDE_PROJECT_DIR="$TMP"
ev() { python3 "$PY" "$@"; }

# pre-edit: a Go comment is refused, a go: directive is not, a non-Go file is untouched
out=$(printf '{"tool_name":"Edit","tool_input":{"file_path":"x/ok.go","old_string":"a","new_string":"// why\\nx := 1"}}' | ev pre-edit)
check "go comment refused" '"permissionDecision": "deny"' "$out"
check "go comment reason names the rule" 'no comments in Go' "$out"
out=$(printf '{"tool_name":"Edit","tool_input":{"file_path":"x/ok.go","old_string":"a","new_string":"//go:embed f\\nvar f string"}}' | ev pre-edit)
check "go directive allowed" '' "$out"; [[ -z "$out" ]] || { fail=$((fail+1)); echo "FAIL go directive produced output: $out"; }
out=$(printf '{"tool_name":"Write","tool_input":{"file_path":"x/vendor/v.go","content":"// vendored"}}' | ev pre-edit)
[[ -z "$out" ]] && { pass=$((pass+1)); echo "ok   vendor excluded"; } || { fail=$((fail+1)); echo "FAIL vendor not excluded: $out"; }
out=$(printf '{"tool_name":"Write","tool_input":{"file_path":"x/a.ts","content":"// fine in ts"}}' | ev pre-edit)
[[ -z "$out" ]] && { pass=$((pass+1)); echo "ok   other language untouched"; } || { fail=$((fail+1)); echo "FAIL ts refused: $out"; }

# paths: markdown refused outside docs/, allowed inside
out=$(printf '{"tool_name":"Write","tool_input":{"file_path":"notes/x.md","content":"# hi"}}' | ev pre-edit)
check "markdown outside docs refused" 'markdown only under docs/' "$out"
out=$(printf '{"tool_name":"Write","tool_input":{"file_path":"docs/x.md","content":"# hi"}}' | ev pre-edit)
[[ -z "$out" ]] && { pass=$((pass+1)); echo "ok   markdown under docs allowed"; } || { fail=$((fail+1)); echo "FAIL docs md refused: $out"; }

# pre-bash
out=$(printf '{"tool_name":"Bash","tool_input":{"command":"sed -i s/a/b/ x/ok.go"}}' | ev pre-bash)
check "sed -i refused" 'no in-place edits' "$out"
out=$(printf '{"tool_name":"Bash","tool_input":{"command":"sed -n 1,3p x/ok.go"}}' | ev pre-bash)
[[ -z "$out" ]] && { pass=$((pass+1)); echo "ok   read-only sed allowed"; } || { fail=$((fail+1)); echo "FAIL sed -n refused: $out"; }

# post-edit: gofmt -l on a misformatted file blocks with the file name, a clean file is silent
out=$(printf '{"tool_name":"Edit","tool_input":{"file_path":"x/bad.go"},"tool_response":{}}' | ev post-edit)
check "gofmt failure reported" '"decision": "block"' "$out"
check "gofmt failure names the file" 'bad.go' "$out"
out=$(printf '{"tool_name":"Edit","tool_input":{"file_path":"x/ok.go"},"tool_response":{}}' | ev post-edit)
check "clean file: only the deliberately failing check reports" 'ROOT=' "$out"
[[ "$out" != *"gofmt"*"bad"* ]] && { pass=$((pass+1)); echo "ok   clean file passes gofmt"; } || { fail=$((fail+1)); echo "FAIL gofmt reported a clean file: $out"; }
check "{root} is the project when no go.mod above the file" 'ROOT='"$(basename "$TMP")"' PKG=./x' "$out"
out=$(printf '{"tool_name":"Edit","tool_input":{"file_path":"mod/inner/i.go"},"tool_response":{}}' | ev post-edit)
check "{root} is the nearest go.mod, {pkg} relative to it" 'ROOT=mod PKG=./inner' "$out"

# gate on Stop: clean tree -> skipped; dirty + red -> block; same failure twice with stop_hook_active -> let go
out=$(printf '{"session_id":"s1","scratchpad_dir":"%s"}' "$TMP" | GATE_RC=1 ev gate stop)
[[ -z "$out" ]] && { pass=$((pass+1)); echo "ok   clean tree skips the gate"; } || { fail=$((fail+1)); echo "FAIL gate ran on clean tree: $out"; }
echo dirty >> x/ok.go
out=$(printf '{"session_id":"s1","scratchpad_dir":"%s"}' "$TMP" | GATE_RC=1 ev gate stop)
check "red gate blocks stop" '"decision": "block"' "$out"
out=$(printf '{"session_id":"s1","scratchpad_dir":"%s","stop_hook_active":true}' "$TMP" | GATE_RC=1 ev gate stop)
check "unchanged failure lets Claude stop with a warning" 'still red' "$out"
out=$(printf '{"session_id":"s1","scratchpad_dir":"%s"}' "$TMP" | GATE_RC=0 ev gate stop)
[[ -z "$out" ]] && { pass=$((pass+1)); echo "ok   green gate is silent"; } || { fail=$((fail+1)); echo "FAIL green gate produced output: $out"; }

# gate on TaskCompleted: exit 2 with the reason on stderr
err=$(printf '{"task_id":"t1","task_subject":"x"}' | GATE_RC=1 ev gate task 2>&1 >/dev/null); rc=$?
[[ $rc -eq 2 ]] && { pass=$((pass+1)); echo "ok   red gate refuses task completion (exit 2)"; } || { fail=$((fail+1)); echo "FAIL task gate exit $rc"; }
check "task refusal carries the reason" 'gate is red' "$err"

# selftest
out=$(ev selftest 2>&1); rc=$?
check "selftest passes" 'RESULT: PASS' "$out"
[[ $rc -eq 0 ]] || { fail=$((fail+1)); echo "FAIL selftest exit $rc"; }

# no config: every event is a no-op
rm .claude/enforce.json
out=$(printf '{"tool_name":"Edit","tool_input":{"file_path":"x/ok.go","new_string":"// c"}}' | ev pre-edit)
[[ -z "$out" ]] && { pass=$((pass+1)); echo "ok   no config, no-op"; } || { fail=$((fail+1)); echo "FAIL no-config produced output: $out"; }

echo "----"
echo "passed $pass, failed $fail"
[[ $fail -eq 0 ]]
