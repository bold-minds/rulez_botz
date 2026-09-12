#!/usr/bin/env python3
"""enforce: one script behind every hook the plugin registers.

Events (first argument):
  pre-edit   PreToolUse  on Edit|Write|MultiEdit  -> refuse text or paths a rule forbids
  pre-bash   PreToolUse  on Bash                  -> refuse commands a rule forbids
  post-edit  PostToolUse on Edit|Write|MultiEdit  -> run the language's checks on the file
  gate stop  Stop                                 -> run the gate; block the stop while it is red
  gate task  TaskCompleted                        -> run the gate; refuse to close the task while red
  selftest   (no stdin)                           -> prove the config: every rule fires, every tool exists

Config: .claude/enforce.json in the project, else ~/.claude/enforce.json. Schema in
skills/configure/references/enforce-json.md. No config means every event exits 0.
"""
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time

PROJECT = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
HOME = os.path.expanduser("~")


def log(msg):
    path = os.environ.get("CLAUDE_ENFORCE_DEBUG")
    if path:
        with open(path, "a") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")


def load_config():
    for base in (os.path.join(PROJECT, ".claude"), os.path.join(HOME, ".claude")):
        path = os.path.join(base, "enforce.json")
        if os.path.isfile(path):
            with open(path) as f:
                cfg = json.load(f)
            cfg["_path"] = path
            cfg["_scope"] = "project" if base.startswith(PROJECT) else "user"
            return cfg
    return None


def read_event():
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    return json.loads(raw)


def glob_to_regex(glob):
    out = ""
    i = 0
    while i < len(glob):
        c = glob[i]
        if glob.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif glob.startswith("**", i):
            out += ".*"
            i += 2
        elif c == "*":
            out += "[^/]*"
            i += 1
        elif c == "?":
            out += "[^/]"
            i += 1
        elif c == "{":
            j = glob.find("}", i)
            if j == -1:
                out += re.escape(c)
                i += 1
            else:
                alts = glob[i + 1:j].split(",")
                out += "(?:" + "|".join(re.escape(a) for a in alts) + ")"
                i = j + 1
        else:
            out += re.escape(c)
            i += 1
    return re.compile("^" + out + "$")


def rel_path(path):
    path = path.replace("\\", "/")
    abs_path = os.path.abspath(os.path.join(PROJECT, path)) if not os.path.isabs(path) else path
    if abs_path.startswith(PROJECT.rstrip("/") + "/"):
        return abs_path[len(PROJECT.rstrip("/")) + 1:], abs_path
    return abs_path.lstrip("/"), abs_path


def matches_any(rel, globs):
    return any(glob_to_regex(g).match(rel) for g in globs or [])


def language_for(cfg, rel):
    for name, lang in (cfg.get("languages") or {}).items():
        if matches_any(rel, lang.get("paths")) and not matches_any(rel, lang.get("exclude")):
            return name, lang
    return None, None


def edited_texts(tool_name, tool_input):
    if tool_name == "Write":
        return [tool_input.get("content", "")]
    if tool_name == "Edit":
        return [tool_input.get("new_string", "")]
    if tool_name == "MultiEdit":
        return [e.get("new_string", "") for e in tool_input.get("edits", [])]
    return []


def first_violation(texts, rules):
    for rule in rules or []:
        pat = re.compile(rule["pattern"], re.M)
        unless = re.compile(rule["unless"], re.M) if rule.get("unless") else None
        for text in texts:
            for line in text.splitlines():
                if pat.search(line) and not (unless and unless.search(line)):
                    return rule, line.strip()
    return None, None


def deny(reason):
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))
    sys.exit(0)


# ---------------------------------------------------------------- pre-edit

def pre_edit(cfg, ev):
    tool_name = ev.get("tool_name", "")
    tool_input = ev.get("tool_input") or {}
    file_path = tool_input.get("file_path")
    if not file_path:
        return
    rel, _ = rel_path(file_path)

    if tool_name == "Write":
        for rule in (cfg.get("paths") or {}).get("refuse", []):
            if matches_any(rel, [rule["glob"]]) and not matches_any(rel, rule.get("unless")):
                deny(f"enforce: refused to create {rel}. {rule['reason']}")

    name, lang = language_for(cfg, rel)
    if not lang:
        return
    rule, line = first_violation(edited_texts(tool_name, tool_input), lang.get("refuse"))
    if rule:
        deny(f"enforce [{name}]: refused edit to {rel}. {rule['reason']}\nOffending line: {line}")


# ---------------------------------------------------------------- pre-bash

def pre_bash(cfg, ev):
    command = (ev.get("tool_input") or {}).get("command", "")
    for rule in (cfg.get("bash") or {}).get("refuse", []):
        if re.search(rule["pattern"], command):
            deny(f"enforce [bash]: refused command. {rule['reason']}\nCommand: {command.strip()[:300]}")


# ---------------------------------------------------------------- post-edit

def run(cmd, cwd, env=None, timeout=60):
    full_env = dict(os.environ)
    full_env.update(env or {})
    try:
        p = subprocess.run(cmd, shell=True, cwd=cwd, env=full_env, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout}s"


def find_root(abs_dir, markers):
    # Nearest ancestor of the file, up to the project, holding one of the
    # language's manifest files (go.mod, package.json, ...). A repo with several
    # modules and no workspace file needs its tools run from the module, not the root.
    d = abs_dir
    top = PROJECT.rstrip("/")
    while True:
        if any(os.path.exists(os.path.join(d, m)) for m in markers or []):
            return d
        if d == top or d == "/" or not d.startswith(top):
            return top
        d = os.path.dirname(d)


def substitute(cmd, rel, abs_path, roots=None):
    # Commands come from the repo's own enforce.json, like a Makefile; the file
    # path comes from the tool call, so it is quoted before it meets the shell.
    d = os.path.dirname(rel) or "."
    root = find_root(os.path.dirname(abs_path), roots)
    pkg_dir = os.path.relpath(os.path.dirname(abs_path), root)
    pkg = "." if pkg_dir == "." else "./" + pkg_dir
    return (cmd.replace("{file}", shlex.quote(abs_path))
               .replace("{relfile}", shlex.quote(rel))
               .replace("{dir}", shlex.quote(d))
               .replace("{root}", shlex.quote(root))
               .replace("{pkg}", shlex.quote(pkg)))


def tail(text, n=40):
    lines = text.rstrip().splitlines()
    return "\n".join(lines[-n:])


def post_edit(cfg, ev):
    tool_input = ev.get("tool_input") or {}
    file_path = tool_input.get("file_path")
    if not file_path:
        return
    rel, abs_path = rel_path(file_path)
    name, lang = language_for(cfg, rel)
    if not lang or not lang.get("post"):
        return
    failures = []
    for check in lang["post"]:
        if isinstance(check, str):
            check = {"run": check}
        cmd = substitute(check["run"], rel, abs_path, lang.get("roots"))
        rc, out = run(cmd, PROJECT, check.get("env"), check.get("timeout", 120))
        failed = rc != 0 or (check.get("failOnOutput") and out.strip())
        log(f"post-edit {name}: {cmd} rc={rc} failed={failed}")
        if failed:
            failures.append(f"$ {cmd}\n{tail(out) or f'(exit {rc}, no output)'}")
    if failures:
        print(json.dumps({
            "decision": "block",
            "reason": f"enforce [{name}]: checks failed on {rel}. Fix before moving on.\n\n" + "\n\n".join(failures),
        }))


# ---------------------------------------------------------------- gate

def state_file(ev):
    base = ev.get("scratchpad_dir") or tempfile.gettempdir()
    return os.path.join(base, f"enforce-gate-{ev.get('session_id', 'nosession')}")


def tree_dirty():
    rc, out = run("git status --porcelain --untracked-files=all", PROJECT, timeout=30)
    if rc != 0:
        return True
    return bool(out.strip())


def gate(cfg, ev, mode):
    g = cfg.get("gate")
    if not g or not g.get("command"):
        return
    if mode not in (g.get("on") or ["stop", "task"]):
        return
    if g.get("when", "dirty") == "dirty" and not tree_dirty():
        return
    rc, out = run(g["command"], PROJECT, g.get("env"), g.get("timeout", 1800))
    if rc == 0:
        return
    excerpt = tail(out, g.get("tailLines", 60))
    reason = f"enforce: the gate is red (`{g['command']}` exited {rc}). Fix it before you are done.\n\n{excerpt}"

    if mode == "task":
        sys.stderr.write(reason + "\n")
        sys.exit(2)

    digest = hashlib.sha256(excerpt.encode()).hexdigest()
    sf = state_file(ev)
    previous = None
    if os.path.isfile(sf):
        with open(sf) as f:
            previous = f.read().strip()
    with open(sf, "w") as f:
        f.write(digest)
    if ev.get("stop_hook_active") and previous == digest:
        print(json.dumps({
            "systemMessage": "enforce: the gate is still red and the failure has not changed since the last block; letting Claude stop. The work is NOT done.",
        }))
        return
    print(json.dumps({"decision": "block", "reason": reason}))


# ---------------------------------------------------------------- selftest

def which(binary):
    if binary in ("echo", "exit", "true", "false", "test", "["):
        return True
    return any(os.access(os.path.join(p, binary), os.X_OK) for p in os.environ.get("PATH", "").split(os.pathsep))


def installed_node_bin(tool, max_depth=4):
    # `npx --no-install tool` only works where node_modules/.bin/tool exists;
    # PATH cannot answer that, the tree can.
    top = PROJECT.rstrip("/")
    for dirpath, dirnames, _ in os.walk(top):
        depth = dirpath[len(top):].count("/")
        if "node_modules" in dirnames:
            if os.access(os.path.join(dirpath, "node_modules", ".bin", tool), os.X_OK):
                return True
        dirnames[:] = [d for d in dirnames if d not in ("node_modules", ".git", "dist", "build") and depth < max_depth]
    return False


def sample_path(glob):
    # One concrete path the glob matches, so the selftest can prove routing:
    # `apps/**/*.{ts,svelte}` -> `apps/x/sample.ts`.
    s = re.sub(r"\{([^}]*)\}", lambda m: m.group(1).split(",")[0], glob)
    s = s.replace("**/", "x/").replace("**", "x").replace("*", "sample").replace("?", "a")
    return s


def tool_binary(cmd):
    # The program a check actually runs: skip a leading `cd dir &&`, env
    # assignments, and `env`, so the selftest names the tool that must exist.
    parts = re.split(r"\s*(?:&&|;|\|\|)\s*", cmd.strip())
    for part in parts:
        toks = part.split()
        while toks and (toks[0] == "env" or "=" in toks[0]):
            toks = toks[1:]
        if not toks or toks[0] == "cd":
            continue
        return toks[0]
    return cmd.split()[0] if cmd.split() else cmd


def selftest(cfg):
    rows = []
    ok = True

    def row(rule, mechanism, result):
        nonlocal ok
        rows.append((rule, mechanism, result))
        if not result.startswith("ok"):
            ok = False

    for name, lang in (cfg.get("languages") or {}).items():
        paths = lang.get("paths") or []
        if not paths:
            row(f"{name}: paths []", "PreToolUse/PostToolUse", "FAIL no paths glob")
            continue
        sample = sample_path(paths[0])
        n2, _ = language_for(cfg, sample)
        row(f"{name}: {sample} is routed to {name}", "glob -> language", "ok" if n2 == name else f"FAIL routed to {n2}")
        for rule in lang.get("refuse") or []:
            probe = rule.get("selftest")
            if not probe:
                row(f"{name}: refuse /{rule['pattern']}/", "PreToolUse deny", "SKIP no 'selftest' line in the rule")
                continue
            r, _ = first_violation([probe], [rule])
            row(f"{name}: refuse /{rule['pattern']}/", "PreToolUse deny", "ok" if r else "FAIL selftest line did not trigger the rule")
            if rule.get("unless") and rule.get("selftestAllowed"):
                r2, _ = first_violation([rule["selftestAllowed"]], [rule])
                row(f"{name}:   unless /{rule['unless']}/", "PreToolUse allow", "ok" if not r2 else "FAIL allowed line was refused")
        for check in lang.get("post") or []:
            cmd = check["run"] if isinstance(check, dict) else check
            binary = tool_binary(cmd)
            npx = re.search(r"\bnpx\s+--no-install\s+(\S+)", cmd)
            if npx:
                found = installed_node_bin(npx.group(1))
                verdict = "ok" if found else f"FAIL `{npx.group(1)}` not in any node_modules/.bin under the project; run npm ci where it is declared"
            else:
                verdict = "ok" if which(binary) else f"FAIL `{binary}` not on PATH"
            row(f"{name}: post `{cmd}`", "PostToolUse block+reason", verdict)

    for rule in (cfg.get("bash") or {}).get("refuse", []):
        probe = rule.get("selftest")
        if not probe:
            row(f"bash: refuse /{rule['pattern']}/", "PreToolUse deny", "SKIP no 'selftest' command in the rule")
        else:
            hit = bool(re.search(rule["pattern"], probe))
            row(f"bash: refuse /{rule['pattern']}/", "PreToolUse deny", "ok" if hit else "FAIL selftest command did not match")

    for rule in (cfg.get("paths") or {}).get("refuse", []):
        probe = rule.get("selftest")
        if not probe:
            row(f"paths: refuse {rule['glob']}", "PreToolUse deny on Write", "SKIP no 'selftest' path in the rule")
        else:
            hit = matches_any(probe, [rule["glob"]]) and not matches_any(probe, rule.get("unless"))
            row(f"paths: refuse {rule['glob']}", "PreToolUse deny on Write", "ok" if hit else "FAIL selftest path was not refused")

    g = cfg.get("gate")
    if g and g.get("command"):
        binary = g["command"].split()[0]
        exists = which(binary) or os.access(os.path.join(PROJECT, binary), os.X_OK)
        row(f"gate: `{g['command']}` on {g.get('on') or ['stop', 'task']}", "Stop block / TaskCompleted exit 2",
            "ok" if exists else f"FAIL `{binary}` not found or not executable")
    else:
        row("gate: none configured", "Stop / TaskCompleted", "SKIP nothing gates 'done'")

    width = max(len(r[0]) for r in rows) if rows else 10
    print(f"enforce selftest  config={cfg['_path']}  scope={cfg['_scope']}")
    for rule, mech, result in rows:
        print(f"  {rule.ljust(width)}  {mech.ljust(30)}  {result}")
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    sys.exit(0 if ok else 1)


# ---------------------------------------------------------------- main

def main():
    if len(sys.argv) < 2:
        sys.stderr.write(__doc__)
        sys.exit(64)
    event = sys.argv[1]
    cfg = load_config()
    if event == "selftest":
        if not cfg:
            print("enforce selftest: no .claude/enforce.json in the project and none in ~/.claude")
            sys.exit(1)
        selftest(cfg)
        return
    if not cfg:
        return
    ev = read_event()
    log(f"{event} tool={ev.get('tool_name')} cfg={cfg['_path']}")
    if event == "pre-edit":
        pre_edit(cfg, ev)
    elif event == "pre-bash":
        pre_bash(cfg, ev)
    elif event == "post-edit":
        post_edit(cfg, ev)
    elif event == "gate":
        gate(cfg, ev, sys.argv[2] if len(sys.argv) > 2 else "stop")
    else:
        sys.stderr.write(f"enforce: unknown event {event}\n")
        sys.exit(64)


if __name__ == "__main__":
    main()
