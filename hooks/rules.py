#!/usr/bin/env python3
"""rules: one script behind every hook the plugin registers.

Events (first argument):
  pre-edit   PreToolUse  on Edit|Write            -> refuse text or paths a rule forbids
  pre-bash   PreToolUse  on Bash                  -> refuse commands a rule forbids
  post-edit  PostToolUse on Edit|Write            -> run the language's checks on the file
  gate stop  Stop                                 -> run the gate; block the stop while it is red
  gate task  TaskCompleted                        -> run the gate; refuse to close the task while red
  selftest   (no stdin)                           -> prove the config: every rule fires, every tool exists
  session-start SessionStart                      -> say which config loaded, how many rules, whether trusted
  prompt-submit UserPromptSubmit                  -> inject the behaviour rules that apply to every reply
  enable     (no stdin)                           -> trust the project config's hash, clear a disable, sync
  disable    (no stdin)                           -> every hook is a no-op for this config until enable
  list       (no stdin)                           -> every rule at both scopes: id, kind, mechanism, on/off
  toggle-rule <id> [on|off]                       -> flip one rule by id (or set it); prints the new state
  toggle [on|off]                                 -> flip the project config on this machine (enable = trust + clear disable)
  enable-rule <id> / disable-rule <id>            -> the same with the state in the name
  sync       (no stdin)                           -> regenerate the Stop prompt hook that judges replies against `check` rules
  checks off|on                                   -> quiet mode: keep every rule delivered, stop (or resume) judging replies

Trust: a project config's `post` and `gate` commands run on this machine. They run only
after `rules.py enable` has recorded the file's hash in <config home>/rules-trusted.json;
until then refuse rules (regexes) still apply and commands are skipped with a notice. A
user-scope config is yours and is trusted as is.

Config: .claude/rules.json in the project, else ~/.claude/rules.json. Schema in
references/rules-json.md. No config means every event exits 0. A repo disabled with
`rules.py disable` behaves as if it had no config until `rules.py enable`.
Rules apply only to files under the project; the project is the `cwd` the event
carries (a worktree, when Claude is in one), else CLAUDE_PROJECT_DIR, else the cwd.
Linux and macOS only.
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

CONFIG_HOME = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
POST_EDIT_BUDGET = 290   # hooks.json gives post-edit 300s; a hook that hits its timeout renders no decision
GATE_BUDGET = 3500       # hooks.json gives gate 3600s; same reason
DEFAULT_CHECK_TIMEOUT = 60


def log(msg):
    path = os.environ.get("CLAUDE_RULES_DEBUG")
    if path:
        with open(path, "a") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")


def norm(path):
    return os.path.abspath(path.replace("\\", "/")).rstrip("/") or "/"


def project_dir(ev):
    # The event's cwd follows Claude: a worktree root after EnterWorktree, and
    # the new directory after a Bash `cd`. The project is that directory's git
    # top level (the worktree's own root, inside a worktree), so a `cd` into a
    # subdirectory does not lose the config. Outside git: CLAUDE_PROJECT_DIR, else cwd.
    # But the git top level can sit above the project (a home directory under
    # git, a monorepo folder with its own .claude), so the nearest directory
    # holding .claude/rules.json between cwd and that top level wins.
    cwd = norm(ev.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    top = None
    try:
        p = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=10)
        if p.returncode == 0 and p.stdout.strip():
            top = norm(p.stdout.strip())
    except (OSError, subprocess.TimeoutExpired):
        pass
    d = cwd
    while True:
        # The user's own .claude is never a project: a cwd under $HOME outside
        # git would otherwise adopt ~/.claude/rules.json at project scope.
        if os.path.join(d, ".claude") != CONFIG_HOME and os.path.isfile(os.path.join(d, ".claude", "rules.json")):
            return d
        if d == top or d == "/" or (top and not d.startswith(top)):
            break
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return top or norm(os.environ.get("CLAUDE_PROJECT_DIR") or cwd)


TRUST_FILE = os.path.join(CONFIG_HOME, "rules-trusted.json")


def file_hash(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def trust_table():
    try:
        with open(TRUST_FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write_trust_table(table):
    os.makedirs(os.path.dirname(TRUST_FILE), exist_ok=True)
    with open(TRUST_FILE, "w") as f:
        json.dump(table, f, indent=2)


def trusted(path):
    return trust_table().get(path) == file_hash(path)


def disabled(path):
    return trust_table().get(path) == "disabled"


def is_on(entry):
    return not isinstance(entry, dict) or entry.get("enabled", True)


def strip_disabled(cfg):
    # Hooks see only enabled rules. The raw file keeps the rest for list/toggle.
    if "bash" in cfg:
        cfg["bash"]["refuse"] = [r for r in cfg["bash"].get("refuse", []) if is_on(r)]
    if "paths" in cfg:
        cfg["paths"]["refuse"] = [r for r in cfg["paths"].get("refuse", []) if is_on(r)]
    for lang in (cfg.get("languages") or {}).values():
        lang["refuse"] = [r for r in lang.get("refuse") or [] if is_on(r)]
        lang["post"] = [c for c in lang.get("post") or [] if is_on(c)]
    if cfg.get("gate") and not is_on(cfg["gate"]):
        cfg["gate"] = {}
    for key in ("behaviour", "judge", "watch", "agents"):
        cfg[key] = [b for b in cfg.get(key) or [] if is_on(b)]
    perms = cfg.get("permissions") or {}
    cfg["permissions"] = {k: [r for r in perms.get(k) or [] if is_on(r)] for k in ("ask", "deny")}
    return cfg


def read_config(path, scope):
    with open(path) as f:
        cfg = json.load(f)
    cfg["_path"] = path
    cfg["_scope"] = scope
    cfg["_disabled"] = disabled(path)
    cfg["_trusted"] = scope == "user" or trusted(path)
    return cfg


def config_paths(project):
    return ((os.path.join(project, ".claude", "rules.json"), "project"), (os.path.join(CONFIG_HOME, "rules.json"), "user"))


def load_config(project, raw=False):
    for path, scope in config_paths(project):
        if os.path.isfile(path):
            cfg = read_config(path, scope)
            return cfg if raw else strip_disabled(cfg)
    return None


def load_all_configs(project):
    # Both scopes, raw. The user config still applies for behaviour rules when a
    # project config exists: a fact about the user is true in every repo.
    return [read_config(p, s) for p, s in config_paths(project) if os.path.isfile(p)]


def save_config(cfg):
    # Writes the file back without the private keys. If the file was trusted,
    # the hash is refreshed: this write is the user's own, made through the skill.
    was_trusted = cfg["_scope"] == "project" and cfg["_trusted"]
    body = {k: v for k, v in cfg.items() if not k.startswith("_")}
    with open(cfg["_path"], "w") as f:
        json.dump(body, f, indent=2)
        f.write("\n")
    if was_trusted:
        table = trust_table()
        table[cfg["_path"]] = file_hash(cfg["_path"])
        write_trust_table(table)


def has_commands(cfg):
    if (cfg.get("gate") or {}).get("command"):
        return True
    if any(w.get("run") for w in cfg.get("watch") or []):
        return True
    return any(lang.get("post") for lang in (cfg.get("languages") or {}).values())


def untrusted_notice(cfg):
    return (f"rules: {cfg['_path']} declares commands but is not trusted on this machine, so its "
            f"post-edit checks and gate are skipped. Read the file, then run: "
            f"python3 <plugin>/hooks/rules.py enable   (from the repo), or /rulez:toggle-rule -repo on")


def count_rules(cfg):
    n = len((cfg.get("bash") or {}).get("refuse", [])) + len((cfg.get("paths") or {}).get("refuse", []))
    for lang in (cfg.get("languages") or {}).values():
        n += len(lang.get("refuse") or []) + len(lang.get("post") or [])
    if (cfg.get("gate") or {}).get("command"):
        n += 1
    for key in ("behaviour", "judge", "watch", "agents"):
        n += len(cfg.get(key) or [])
    perms = cfg.get("permissions") or {}
    n += len(perms.get("ask") or []) + len(perms.get("deny") or [])
    return n


# ---------------------------------------------------------------- behaviour rules
# A behaviour rule is prose the harness delivers at a fixed moment:
#   when: "always"  -> injected at SessionStart (and again after compaction)
#   when: "turn"    -> injected on every UserPromptSubmit, for how replies are written
#   check: true     -> also judged after every reply by a prompt hook on Stop that
#                      `sync` writes into settings.json; a breach sends Claude back to fix it

def behaviour_rules(project, when=None, check=None):
    out = []
    for cfg in load_all_configs(project):
        if cfg["_disabled"]:
            continue
        for b in cfg.get("behaviour") or []:
            if not is_on(b):
                continue
            if when and b.get("when", "always") != when:
                continue
            if check and not b.get("check"):
                continue
            out.append(b)
    return out


def rules_context(rules, label):
    if not rules:
        return None
    return label + "\n" + "\n".join(f"- {b['rule']}" for b in rules)


def session_start(cfg, project):
    if not cfg:
        line = f"rules: no rules.json for {project} or in {CONFIG_HOME}; every hook is a no-op here"
    elif cfg["_disabled"]:
        line = f"rules: {cfg['_path']} is DISABLED for this machine (`rules.py enable` turns it on); every hook is a no-op here"
    else:
        line = (f"rules: {cfg['_scope']} config {cfg['_path']} loaded, {count_rules(cfg)} rules, "
                + ("commands trusted" if cfg["_trusted"] else "NOT trusted: commands skipped until `rules.py enable`"))
    ctx = rules_context(behaviour_rules(project, when="always"), "Standing rules from the user (rules.json), in force for this whole session:")
    out = {"hookEventName": "SessionStart", "additionalContext": line + ("\n\n" + ctx if ctx else "")}
    watched = watch_paths(cfg, project)
    if watched:
        out["watchPaths"] = watched
    print(json.dumps({"systemMessage": line, "hookSpecificOutput": out}))


# ---------------------------------------------------------------- watch (FileChanged)
# A watched file is checked however it changes: Edit, a Bash heredoc, a script,
# an outside process. FileChanged has no decision control, so a failing check
# is recorded and the next Stop or task completion reports it and blocks.

def watch_paths(cfg, project):
    if not cfg or cfg["_disabled"]:
        return []
    out = []
    for w in cfg.get("watch") or []:
        for p in as_list(w.get("paths")):
            out.append(norm(os.path.join(project, p)))
    return out


def watch_state_file(ev, project):
    return state_file(ev, project) + "-watch"


def file_changed(cfg, ev, project):
    changed = ev.get("file_path")
    if not changed:
        return
    rel, abs_path = rel_path(project, changed)
    if rel is None:
        return
    if not cfg["_trusted"]:
        return
    sf = watch_state_file(ev, project)
    pending = read_state(sf)
    for w in cfg.get("watch") or []:
        if not any(norm(os.path.join(project, p)) == abs_path for p in as_list(w.get("paths"))):
            continue
        cmd = substitute(w["run"], project, rel, abs_path)
        rc, out, err = run(cmd, project, w.get("env"), w.get("timeout", DEFAULT_CHECK_TIMEOUT))
        key = f"{w.get('id') or w['run']}::{rel}"
        if rc != 0 or (w.get("failOnOutput") and out.strip()):
            pending[key] = f"$ {cmd}\n{tail(out + err) or f'(exit {rc}, no output)'}\n{w.get('reason', '')}".rstrip()
        else:
            pending.pop(key, None)
    write_state(sf, pending)


def watch_failures(ev, project):
    return read_state(watch_state_file(ev, project))


def is_human_message(m):
    # A `user` entry typed by the user (or a slash command expansion), not a
    # tool result and not hook feedback.
    if m.get("type") != "user":
        return False
    c = (m.get("message") or {}).get("content")
    if isinstance(c, list):
        if any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c):
            return False
        c = " ".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
    if not isinstance(c, str):
        return False
    s = c.strip()
    return bool(s) and not s.startswith(("Stop hook", "<", "[Request interrupted"))


def turn_summary(path, max_calls=80):
    # The turn just finished, compactly: every tool call since the last human
    # message (name + the one input that identifies it) and the final reply.
    # Deterministic, so the judge reads a page, not the transcript.
    entries = []
    with open(path, errors="replace") as f:
        for line in f:
            try:
                entries.append(json.loads(line))
            except ValueError:
                continue
    start = 0
    for i, m in enumerate(entries):
        if is_human_message(m):
            start = i
    def tool_calls(ms):
        out = []
        for m in ms:
            if m.get("type") != "assistant":
                continue
            for x in (m.get("message") or {}).get("content") or []:
                if isinstance(x, dict) and x.get("type") == "tool_use":
                    inp = x.get("input") or {}
                    key = inp.get("file_path") or inp.get("command") or inp.get("pattern") or inp.get("skill") or inp.get("url") or inp.get("prompt") or ""
                    out.append(f"{x.get('name')}: {str(key)[:160]}")
        return out

    calls, reply, human = tool_calls(entries[start:]), "", ""
    c = (entries[start].get("message") or {}).get("content") if entries else ""
    human = c if isinstance(c, str) else " ".join(x.get("text", "") for x in (c or []) if isinstance(x, dict) and x.get("type") == "text")
    for m in entries[start:]:
        if m.get("type") != "assistant":
            continue
        for x in (m.get("message") or {}).get("content") or []:
            if isinstance(x, dict) and x.get("type") == "text" and x.get("text", "").strip():
                reply = x["text"]
    # Evidence gathered earlier in the session counts too: a rule says "read the
    # file", not "read it again this turn". Most recent first, deduplicated.
    earlier, seen = [], set()
    for c in reversed(tool_calls(entries[:start])):
        if c not in seen and c.split(":")[0] in ("Read", "Bash", "Grep", "Glob", "Agent", "WebFetch", "WebSearch"):
            seen.add(c)
            earlier.append(c)
        if len(earlier) >= max_calls:
            break
    lines = [f"HUMAN MESSAGE (start of turn): {human.strip()[:400]}", "", f"TOOL CALLS THIS TURN ({len(calls)}):"]
    lines += [f"  {i + 1}. {c}" for i, c in enumerate(calls[:max_calls])]
    if len(calls) > max_calls:
        lines.append(f"  ... {len(calls) - max_calls} more")
    if not calls:
        lines.append("  (none)")
    lines += ["", f"READ OR RUN EARLIER IN THIS SESSION (most recent first, {len(earlier)} shown):"]
    lines += [f"  - {c}" for c in earlier] or ["  (none)"]
    lines += ["", "FINAL REPLY:", reply.strip()[:6000]]
    return "\n".join(lines)


def prompt_submit(project):
    ctx = rules_context(behaviour_rules(project, when="turn"), "Rules for this reply (rules.json):")
    if ctx:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": ctx}}))


CHECK_MARK = "rules: checking the reply against your rules"
TRANSCRIPT_MARK = "rules: checking the turn's transcript against your rules"


def transcript_prompt(rules, reply_only=0):
    # An agent hook: unlike a prompt hook it can read files, so it judges what
    # Claude did this turn (the tool calls in transcript_path), not only what
    # it said. The first `reply_only` rules are judged on the reply alone.
    # Kept short: Claude Code echoes the prompt in the transcript before the reason.
    lines = "\n".join(f"{i + 1}. {b['rule']}" for i, b in enumerate(rules))
    split = (f"Rules 1-{reply_only} are judged on the reply alone; the rest on what Claude did. "
             if 0 < reply_only < len(rules) else "")
    return (
        "Rules the user set for Claude (in them, 'I' and 'my' mean the user; Claude speaking as "
        "'I' about itself is fine):\n"
        f"{lines}\n\n"
        f"Input: $ARGUMENTS ; last_assistant_message is the reply. {split}"
        "For the rest, run exactly this, with the transcript_path value from the input, and "
        "nothing else: no other command, no file opened:\n"
        f"  python3 {os.path.abspath(__file__)} turn-summary <transcript_path>\n"
        "It prints the message that started the turn, the tool calls this turn, what was read "
        "or run earlier in the session, and the final reply. Judge from that page only.\n\n"
        "You judge whether the evidence was gathered, never whether the claim is right: a "
        "claim about a file is backed if that file was read, or a command that shows it was run, "
        "this turn or earlier in the session. Do not check facts yourself. Completeness is not "
        "a rule: a reply that says work is still running (the input's background_tasks is "
        "non-empty, or the reply says so) is ok. If the input's stop_hook_active is true this "
        "is a retry after a block: ok:true unless the reply repeats the breach with no new "
        "evidence.\n\n"
        "ok:false only when you can quote a claim from the reply and name the read or command "
        "that should back it and appears nowhere on the page, and the reply does not say it is "
        "answering from the conversation. ok:true for a correction, a question to the user, or "
        "a rule that does not apply. Reason: the rule number, the quoted claim, the missing "
        "call, one sentence each, at most three rules."
    )


def check_prompt(rules):
    # Kept short: Claude Code echoes the prompt in the transcript before the reason.
    lines = "\n".join(f"{i + 1}. {b['rule']}" for i, b in enumerate(rules))
    return (
        "Rules the user set for Claude's replies (in them, 'I' and 'my' mean the user; Claude "
        "speaking as 'I' about itself is fine):\n"
        f"{lines}\n\n"
        "Input: $ARGUMENTS ; last_assistant_message is the reply. ok:false only if the reply "
        "clearly breaks a rule; ok:true for a correction, a question to the user, or a rule that "
        "does not apply. Reason: the rule number and the one change to make, one sentence."
    )


def settings_path(scope, project):
    return os.path.join(CONFIG_HOME, "settings.json") if scope == "user" else os.path.join(project, ".claude", "settings.json")


JUDGE_MARK = "rules: judging before it runs: "


def judge_prompt(j):
    return (
        "You are judging one tool call Claude is about to make, before it runs, against one rule "
        "from the user. The hook input JSON is: $ARGUMENTS . tool_name and tool_input describe the call.\n\n"
        f"Rule: {j['rule']}\n\n"
        "Answer ok:false with a reason naming the rule and what to do instead only if this call "
        "clearly breaks it. Answer ok:true if it complies or the rule does not apply to this call. "
        "Never block for something the rule does not say."
    )


def ours(h):
    sm = h.get("statusMessage") or ""
    return sm in (CHECK_MARK, TRANSCRIPT_MARK) or sm.startswith(JUDGE_MARK)


def managed_key(sp):
    return "managed:" + sp


def sync(project):
    # Regenerates, per scope, in that scope's settings.json:
    #   Stop prompt hook       <- behaviour rules with check: true
    #   PreToolUse prompt hooks <- judge rules, one hook group each
    #   permissions.ask / .deny <- the config's permission rules
    # Owns only what it wrote: hooks by their statusMessage, permission strings
    # by the list it recorded last time in the trust table. Everything else in
    # the file is left alone.
    for cfg in load_all_configs(project):
        off = cfg["_disabled"]
        checks = [b for b in cfg.get("behaviour") or [] if is_on(b) and b.get("check") is True] if not off else []
        transcript_checks = [b for b in cfg.get("behaviour") or [] if is_on(b) and b.get("check") == "transcript"] if not off else []
        judges = [j for j in cfg.get("judge") or [] if is_on(j)] if not off else []
        perms = cfg.get("permissions") or {}
        asks = [r["rule"] for r in perms.get("ask") or [] if is_on(r)] if not off else []
        denies = [r["rule"] for r in perms.get("deny") or [] if is_on(r)] if not off else []
        sp = settings_path(cfg["_scope"], project)
        try:
            with open(sp) as f:
                settings = json.load(f)
        except (OSError, ValueError):
            settings = {}

        hooks = settings.setdefault("hooks", {})
        for event in ("Stop", "PreToolUse"):
            kept = [g for g in hooks.get(event, []) if not any(ours(h) for h in g.get("hooks", []))]
            # One Stop hook, never two: two judges means two "hook error" lines per
            # reply and two chances to disagree. An agent hook can read the reply
            # as well as the transcript, so when any transcript rule exists it
            # carries every checked rule; otherwise the cheaper prompt hook does.
            if event == "Stop" and transcript_checks:
                kept.append({"hooks": [{"type": "agent", "prompt": transcript_prompt(checks + transcript_checks, len(checks)), "timeout": 120, "statusMessage": TRANSCRIPT_MARK}]})
            elif event == "Stop" and checks:
                kept.append({"hooks": [{"type": "prompt", "prompt": check_prompt(checks), "timeout": 60, "statusMessage": CHECK_MARK}]})
            if event == "PreToolUse":
                for j in judges:
                    group = {"matcher": j.get("tools", "Edit|Write|Bash"),
                             "hooks": [{"type": "prompt", "prompt": judge_prompt(j), "timeout": 30,
                                        "continueOnBlock": True, "statusMessage": JUDGE_MARK + (j.get("id") or j["rule"][:40])}]}
                    if j.get("if"):
                        group["hooks"][0]["if"] = j["if"]
                    kept.append(group)
            if kept:
                hooks[event] = kept
            else:
                hooks.pop(event, None)
        if not hooks:
            settings.pop("hooks", None)

        table = trust_table()
        previous = table.get(managed_key(sp)) or {}
        permissions = settings.setdefault("permissions", {})
        for kind, wanted in (("ask", asks), ("deny", denies)):
            current = [r for r in permissions.get(kind, []) if r not in (previous.get(kind) or [])]
            current += [r for r in wanted if r not in current]
            if current:
                permissions[kind] = current
            else:
                permissions.pop(kind, None)
        if not permissions:
            settings.pop("permissions", None)
        table[managed_key(sp)] = {"ask": asks, "deny": denies}
        write_trust_table(table)

        # Nothing to hold and no file before: leave no empty settings.json behind.
        if settings or os.path.isfile(sp):
            os.makedirs(os.path.dirname(sp), exist_ok=True)
            with open(sp, "w") as f:
                json.dump(settings, f, indent=2)
                f.write("\n")
        sync_agents(cfg, project)
        print(f"rules sync: {len(checks)} reply check(s), {len(transcript_checks)} transcript check(s), {len(judges)} judge(s), {len(asks)} ask, {len(denies)} deny -> {sp}")


def agent_file(cfg, project, name):
    base = os.path.join(project, ".claude", "agents") if cfg["_scope"] == "project" else os.path.join(CONFIG_HOME, "agents")
    return os.path.join(base, name + ".md")


def sync_agents(cfg, project):
    # Takes tools away from a subagent by writing `disallowedTools` into its
    # frontmatter. Only that line changes. A disabled entry restores nothing:
    # the user removes the line by hand if they want the tools back.
    for a in cfg.get("agents") or []:
        if not is_on(a) or cfg["_disabled"]:
            continue
        path = agent_file(cfg, project, a["agent"])
        if not os.path.isfile(path):
            print(f"rules sync: no agent file {path}; `{a['agent']}` untouched")
            continue
        with open(path) as f:
            text = f.read()
        if not text.startswith("---\n"):
            print(f"rules sync: {path} has no frontmatter; untouched")
            continue
        end = text.find("\n---", 4)
        if end == -1:
            continue
        head, body = text[4:end], text[end:]
        wanted = "disallowedTools: " + ", ".join(as_list(a.get("disallowedTools")))
        lines = [l for l in head.split("\n") if not l.startswith("disallowedTools:")]
        lines.append(wanted)
        new = "---\n" + "\n".join(lines) + body
        if new != text:
            with open(path, "w") as f:
                f.write(new)
            print(f"rules sync: {path}: {wanted}")


# ---------------------------------------------------------------- list and toggles

def all_entries(cfg):
    # (id, kind, mechanism, enabled, entry) for every rule in a raw config.
    out = []
    for r in (cfg.get("bash") or {}).get("refuse", []):
        out.append((r.get("id"), "bash", "PreToolUse deny", is_on(r), r))
    for r in (cfg.get("paths") or {}).get("refuse", []):
        out.append((r.get("id"), "path", "PreToolUse deny on Write", is_on(r), r))
    for name, lang in (cfg.get("languages") or {}).items():
        for r in lang.get("refuse") or []:
            out.append((r.get("id"), name, "PreToolUse deny", is_on(r), r))
        for c in lang.get("post") or []:
            out.append((c.get("id") if isinstance(c, dict) else None, name, "PostToolUse block", is_on(c), c))
    g = cfg.get("gate") or {}
    if g.get("command"):
        out.append((g.get("id", "gate"), "gate", "Stop block / TaskCompleted exit 2", is_on(g), g))
    for b in cfg.get("behaviour") or []:
        mech = {"always": "SessionStart context", "turn": "UserPromptSubmit context"}[b.get("when", "always")]
        if b.get("check"):
            mech += " + Stop transcript check (agent hook)" if b.get("check") == "transcript" else " + Stop prompt-hook check"
        out.append((b.get("id"), "behaviour", mech, is_on(b), b))
    perms = cfg.get("permissions") or {}
    for r in perms.get("ask") or []:
        out.append((r.get("id"), "ask", "permissions.ask (a human decides)", is_on(r), r))
    for r in perms.get("deny") or []:
        out.append((r.get("id"), "deny", "permissions.deny (client, plugin off too)", is_on(r), r))
    for j in cfg.get("judge") or []:
        out.append((j.get("id"), "judge", "PreToolUse prompt hook (a model judges first)", is_on(j), j))
    for w in cfg.get("watch") or []:
        out.append((w.get("id"), "watch", "FileChanged check, reported at Stop", is_on(w), w))
    for a in cfg.get("agents") or []:
        out.append((a.get("id"), "agent", f"disallowedTools on {a.get('agent')}", is_on(a), a))
    for name, lang in (cfg.get("languages") or {}).items():
        if lang.get("lsp"):
            out.append((lang.get("lspId", name + "-lsp"), name, f"LSP plugin {lang['lsp']} (diagnostics after every edit)", True, {"rule": f"{name}: type errors surfaced after every edit"}))
    return out


def describe(entry):
    if isinstance(entry, str):
        return entry
    return entry.get("rule") or entry.get("reason") or entry.get("run") or entry.get("command") or entry.get("pattern") or "?"


def list_rules(project):
    cfgs = load_all_configs(project)
    if not cfgs:
        print(f"rules: no rules.json for {project} or in {CONFIG_HOME}")
        sys.exit(1)
    for cfg in cfgs:
        state = "DISABLED" if cfg["_disabled"] else ("on" if cfg["_trusted"] else "on, commands NOT trusted")
        print(f"{cfg['_scope']}  {cfg['_path']}  [{state}]")
        for rid, kind, mech, on, entry in all_entries(cfg):
            print(f"  {'on ' if on else 'off'}  {(rid or '-').ljust(24)}  {kind.ljust(10)}  {mech.ljust(44)}  {describe(entry)[:70]}")


def toggle_rule(project, rid, on=None):
    # on=None flips the current state. Always prints the resulting state.
    for cfg in load_all_configs(project):
        for entry_id, _, _, was_on, entry in all_entries(cfg):
            if entry_id == rid and isinstance(entry, dict):
                new = (not was_on) if on is None else on
                entry["enabled"] = new
                save_config(cfg)
                print(f"rules: {rid} is now {'ON' if new else 'OFF'} in {cfg['_path']}")
                sync(project)
                return
    print(f"rules: no rule with id {rid!r}; run `rules.py list`")
    sys.exit(1)


def checks(project, on):
    # Quiet mode. `checks off` keeps every behaviour rule delivered (session
    # start, every prompt) but stops judging replies: each rule's `check` is
    # parked in `checkWas`. `checks on` restores it. Grades drop to C/C- while off.
    for cfg in load_all_configs(project):
        changed = 0
        for b in cfg.get("behaviour") or []:
            if not on and b.get("check"):
                b["checkWas"] = b["check"]
                b["check"] = False
                changed += 1
            elif on and b.get("checkWas"):
                b["check"] = b.pop("checkWas")
                changed += 1
        if changed:
            save_config(cfg)
        print(f"rules checks {'on' if on else 'off'}: {changed} rule(s) in {cfg['_path']}")
    sync(project)


def toggle_config(cfg, on=None):
    # The whole project config on this machine: enable (trust + clear disable) or disable.
    if not cfg:
        print("rules: no config found")
        sys.exit(1)
    new = (cfg["_disabled"] or not cfg["_trusted"]) if on is None else on
    if new:
        enable(cfg)
    else:
        disable(cfg)


def enable(cfg):
    # Records the file's hash as trusted (so its commands may run) and clears a
    # disable. A user-scope config is yours: enable only clears a disable.
    if not cfg:
        print("rules enable: no config found")
        sys.exit(1)
    table = trust_table()
    if cfg["_scope"] == "user":
        table.pop(cfg["_path"], None)
        write_trust_table(table)
        print(f"rules enable: {cfg['_path']} is user scope, trusted as yours; enabled")
        return
    table[cfg["_path"]] = file_hash(cfg["_path"])
    write_trust_table(table)
    print(f"rules enable: {cfg['_path']} trusted ({table[cfg['_path']][:12]}) and enabled; recorded in {TRUST_FILE}")


def disable(cfg):
    # Every hook becomes a no-op for this config on this machine until enable.
    if not cfg:
        print("rules disable: no config found")
        sys.exit(1)
    table = trust_table()
    table[cfg["_path"]] = "disabled"
    write_trust_table(table)
    print(f"rules disable: {cfg['_path']} disabled on this machine; `rules.py enable` turns it back on")


def read_event():
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    return json.loads(raw)


def as_list(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


# ---------------------------------------------------------------- globs
# The plugin's own syntax, matched against the project-relative path:
#   **/  any directories (or none)   **  anything   *  within one segment
#   ?    one character               {a,b}  alternatives   [abc]  a character class
# Not gitignore: a bare `*.go` matches only at the root, `src/**` needs a `/`.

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
                out += "(?:" + "|".join(re.escape(a) for a in glob[i + 1:j].split(",")) + ")"
                i = j + 1
        elif c == "[":
            j = glob.find("]", i)
            if j == -1:
                out += re.escape(c)
                i += 1
            else:
                out += glob[i:j + 1]
                i = j + 1
        else:
            out += re.escape(c)
            i += 1
    return re.compile("^" + out + "$")


def matches_any(rel, globs):
    return any(glob_to_regex(g).match(rel) for g in as_list(globs))


def rel_path(project, path):
    # (relative path, absolute path) for a file under the project; None when it
    # is outside: rules never reach the scratchpad or another checkout.
    abs_path = norm(path if os.path.isabs(path.replace("\\", "/")) else os.path.join(project, path))
    if abs_path == project or not abs_path.startswith(project + "/"):
        return None, abs_path
    return abs_path[len(project) + 1:], abs_path


def language_for(cfg, rel):
    for name, lang in (cfg.get("languages") or {}).items():
        if matches_any(rel, lang.get("paths")) and not matches_any(rel, lang.get("exclude")):
            return name, lang
    return None, None


# ---------------------------------------------------------------- pre-edit

def added_lines(tool_name, tool_input, abs_path):
    # The lines this call introduces. For Edit that is new_string; for Write it
    # is every line of content not already in the file, so rewriting a file that
    # carries an old violation is not refused for the old line.
    if tool_name == "Edit":
        return tool_input.get("new_string", "").splitlines()
    if tool_name == "Write":
        new = tool_input.get("content", "").splitlines()
        if os.path.isfile(abs_path):
            try:
                with open(abs_path, errors="replace") as f:
                    existing = set(f.read().splitlines())
                return [l for l in new if l not in existing]
            except OSError:
                pass
        return new
    return []


def first_violation(lines, rules):
    for rule in rules or []:
        pat = re.compile(rule["pattern"])
        unless = [re.compile(u) for u in as_list(rule.get("unless"))]
        for line in lines:
            if pat.search(line) and not any(u.search(line) for u in unless):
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


def pre_edit(cfg, ev, project):
    tool_name = ev.get("tool_name", "")
    tool_input = ev.get("tool_input") or {}
    file_path = tool_input.get("file_path")
    if not file_path:
        return
    rel, abs_path = rel_path(project, file_path)
    if rel is None:
        return

    if tool_name == "Write" and not os.path.exists(abs_path):
        for rule in (cfg.get("paths") or {}).get("refuse", []):
            if matches_any(rel, rule["glob"]) and not matches_any(rel, rule.get("unless")):
                deny(f"rules: refused to create {rel}. {rule['reason']}")

    name, lang = language_for(cfg, rel)
    if not lang:
        return
    rule, line = first_violation(added_lines(tool_name, tool_input, abs_path), lang.get("refuse"))
    if rule:
        deny(f"rules [{name}]: refused edit to {rel}. {rule['reason']}\nOffending line: {line}")


# ---------------------------------------------------------------- pre-bash

def pre_bash(cfg, ev):
    command = (ev.get("tool_input") or {}).get("command", "")
    for rule in (cfg.get("bash") or {}).get("refuse", []):
        if re.search(rule["pattern"], command):
            deny(f"rules [bash]: refused command. {rule['reason']}\nCommand: {command.strip()[:300]}")


# ---------------------------------------------------------------- post-edit

def run(cmd, cwd, env=None, timeout=60):
    # Commands come from the repo's own rules.json, like a Makefile. See the
    # README's security section: an rules.json is code the repo runs on your machine.
    full_env = dict(os.environ)
    full_env.update(env or {})
    try:
        p = subprocess.run(cmd, shell=True, cwd=cwd, env=full_env, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        return 124, "", f"timed out after {timeout}s"


def find_root(project, abs_dir, markers):
    d = abs_dir
    while True:
        if any(os.path.exists(os.path.join(d, m)) for m in as_list(markers)):
            return d
        if d == project or d == "/" or not d.startswith(project):
            return project
        d = os.path.dirname(d)


def substitute(cmd, project, rel, abs_path, roots=None):
    # The file path comes from the tool call, so it is quoted before it meets the shell.
    d = os.path.dirname(rel) or "."
    root = find_root(project, os.path.dirname(abs_path), roots)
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


def post_edit(cfg, ev, project):
    tool_input = ev.get("tool_input") or {}
    file_path = tool_input.get("file_path")
    if not file_path:
        return
    rel, abs_path = rel_path(project, file_path)
    if rel is None:
        return
    name, lang = language_for(cfg, rel)
    if not lang or not lang.get("post"):
        return
    if not cfg["_trusted"]:
        print(json.dumps({"decision": "block", "reason": untrusted_notice(cfg)}))
        return
    failures = []
    deadline = time.monotonic() + POST_EDIT_BUDGET
    for check in lang["post"]:
        if isinstance(check, str):
            check = {"run": check}
        cmd = substitute(check["run"], project, rel, abs_path, lang.get("roots"))
        remaining = deadline - time.monotonic()
        if remaining < 5:
            failures.append(f"$ {cmd}\n(not run: the post-edit budget of {POST_EDIT_BUDGET}s is spent)")
            continue
        rc, out, err = run(cmd, project, check.get("env"), min(check.get("timeout", DEFAULT_CHECK_TIMEOUT), remaining))
        failed = rc != 0 or (check.get("failOnOutput") and out.strip())
        log(f"post-edit {name}: {cmd} rc={rc} failed={bool(failed)}")
        if failed:
            failures.append(f"$ {cmd}\n{tail(out + err) or f'(exit {rc}, no output)'}")
    if failures:
        print(json.dumps({
            "decision": "block",
            "reason": f"rules [{name}]: checks failed on {rel}. Fix before moving on.\n\n" + "\n\n".join(failures),
        }))


# ---------------------------------------------------------------- gate

def git(project, *args):
    rc, out, _ = run("git " + " ".join(shlex.quote(a) for a in args), project, timeout=60)
    return rc, out


def tree_fingerprint(project):
    # What the gate would judge: tracked changes by content, untracked files by
    # name, size and mtime. Same fingerprint, same verdict; the gate is skipped.
    rc, status = git(project, "status", "--porcelain=v1", "--untracked-files=all")
    if rc != 0:
        return None
    _, diff = git(project, "diff", "HEAD")
    h = hashlib.sha256()
    h.update(status.encode())
    h.update(diff.encode())
    for line in status.splitlines():
        if line.startswith("??"):
            p = os.path.join(project, line[3:])
            try:
                st = os.stat(p)
                h.update(f"{p}:{st.st_size}:{st.st_mtime_ns}".encode())
            except OSError:
                pass
    return h.hexdigest()


def tracked_dirty(project):
    rc, status = git(project, "status", "--porcelain=v1", "--untracked-files=no")
    return rc != 0 or bool(status.strip())


def state_file(ev, project):
    base = ev.get("scratchpad_dir") or tempfile.gettempdir()
    key = hashlib.sha256(f"{ev.get('session_id', 'nosession')}:{project}".encode()).hexdigest()[:16]
    return os.path.join(base, f"rules-gate-{key}")


def read_state(sf):
    try:
        with open(sf) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write_state(sf, state):
    with open(sf, "w") as f:
        json.dump(state, f)


def mark_touched(ev, project):
    # Called from pre-edit and pre-bash: something may have changed the tree
    # since the gate last spoke. The gate runs on the next Stop only if this is
    # set AND the tree's fingerprint differs from the last run's.
    sf = state_file(ev, project)
    state = read_state(sf)
    if not state.get("touched"):
        state["touched"] = True
        write_state(sf, state)


def block(mode, reason):
    if mode == "task":
        sys.stderr.write(reason + "\n")
        sys.exit(2)
    print(json.dumps({"decision": "block", "reason": reason}))
    sys.exit(0)


def gate(cfg, ev, project, mode):
    # Watched files first: a failing check recorded by FileChanged blocks here,
    # once, and is cleared so the next Stop after a fix goes through.
    failures = watch_failures(ev, project)
    if failures and cfg["_trusted"]:
        write_state(watch_state_file(ev, project), {})
        block(mode, "rules: a watched file failed its check. Fix it before you are done.\n\n" + "\n\n".join(failures.values()))
    g = cfg.get("gate")
    if not g or not g.get("command"):
        return
    if mode not in as_list(g.get("on") or ["stop", "task"]):
        return
    if not cfg["_trusted"]:
        print(json.dumps({"systemMessage": untrusted_notice(cfg)}))
        return
    when = g.get("when", "changed")
    sf = state_file(ev, project)
    state = read_state(sf)
    if when == "changed":
        # Nothing has been edited or run since the gate last spoke: it has
        # nothing new to say. A turn that only answers a question never runs it.
        if not state.get("touched"):
            return
        fp = tree_fingerprint(project)
        if fp and fp == state.get("fingerprint"):
            state["touched"] = False
            write_state(sf, state)
            return
    elif when == "dirty" and not tracked_dirty(project):
        return

    rc, out, err = run(g["command"], project, g.get("env"), min(g.get("timeout", GATE_BUDGET), GATE_BUDGET))
    if when == "changed":
        # Fingerprint taken after the run: a gate that writes coverage files or
        # caches must not make the tree look changed on the next Stop.
        state = {"touched": False, "fingerprint": tree_fingerprint(project), "rc": rc}
        write_state(sf, state)
    if rc == 0:
        return
    excerpt = tail(out + err, g.get("tailLines", 60))
    reason = f"rules: the gate is red (`{g['command']}` exited {rc}). Fix it before you are done.\n\n{excerpt}"
    if mode == "task":
        sys.stderr.write(reason + "\n")
        sys.exit(2)
    print(json.dumps({"decision": "block", "reason": reason}))


# ---------------------------------------------------------------- selftest

def which(binary):
    if binary in ("echo", "exit", "true", "false", "test", "["):
        return True
    return any(os.access(os.path.join(p, binary), os.X_OK) for p in os.environ.get("PATH", "").split(os.pathsep))


def installed_node_bin(project, tool, max_depth=4):
    for dirpath, dirnames, _ in os.walk(project):
        depth = dirpath[len(project):].count("/")
        if "node_modules" in dirnames and os.access(os.path.join(dirpath, "node_modules", ".bin", tool), os.X_OK):
            return True
        dirnames[:] = [d for d in dirnames if d not in ("node_modules", ".git", "dist", "build") and depth < max_depth]
    return False


def sample_path(glob):
    s = re.sub(r"\{([^}]*)\}", lambda m: m.group(1).split(",")[0], glob)
    s = re.sub(r"\[([^\]])[^\]]*\]", r"\1", s)
    return s.replace("**/", "x/").replace("**", "x").replace("*", "sample").replace("?", "a")


def tool_binary(cmd):
    # The program a check actually runs: past a leading `(`, `cd dir &&`, env
    # assignments and `env`, so the selftest names the tool that must exist.
    for part in re.split(r"\s*(?:&&|;|\|\|)\s*", cmd.strip()):
        toks = part.lstrip("(").split()
        while toks and (toks[0] == "env" or "=" in toks[0]):
            toks = toks[1:]
        if not toks or toks[0] == "cd":
            continue
        return toks[0]
    return cmd.split()[0] if cmd.split() else cmd


def check_tool(project, cmd):
    npx = re.search(r"\bnpx\s+--no-install\s+(\S+)", cmd)
    if npx:
        return "ok" if installed_node_bin(project, npx.group(1)) else \
            f"FAIL `{npx.group(1)}` not in any node_modules/.bin under the project; run npm ci where it is declared"
    binary = tool_binary(cmd)
    if which(binary) or os.access(os.path.join(project, binary), os.X_OK):
        return "ok"
    return f"FAIL `{binary}` not on PATH or executable in the project"


def selftest(cfg, project):
    rows = []
    ok = True

    def row(rule, mechanism, result):
        # SKIP is unproven, not failed: a config with no gate still passes.
        nonlocal ok
        rows.append((rule, mechanism, result))
        if not result.startswith(("ok", "SKIP")):
            ok = False

    for name, lang in (cfg.get("languages") or {}).items():
        paths = as_list(lang.get("paths"))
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
                row(f"{name}:   unless {as_list(rule['unless'])}", "PreToolUse allow", "ok" if not r2 else "FAIL allowed line was refused")
        budget = 0
        for check in lang.get("post") or []:
            cmd = check["run"] if isinstance(check, dict) else check
            budget += check.get("timeout", DEFAULT_CHECK_TIMEOUT) if isinstance(check, dict) else DEFAULT_CHECK_TIMEOUT
            row(f"{name}: post `{cmd}`", "PostToolUse block+reason", check_tool(project, cmd))
        if budget > POST_EDIT_BUDGET:
            row(f"{name}: post timeouts sum to {budget}s", "PostToolUse budget",
                f"FAIL over the {POST_EDIT_BUDGET}s hook budget; a check past it is skipped and reported, not run")

    for rule in (cfg.get("bash") or {}).get("refuse", []):
        probe = rule.get("selftest")
        if not probe:
            row(f"bash: refuse /{rule['pattern']}/", "PreToolUse deny", "SKIP no 'selftest' command in the rule")
        else:
            row(f"bash: refuse /{rule['pattern']}/", "PreToolUse deny",
                "ok" if re.search(rule["pattern"], probe) else "FAIL selftest command did not match")

    for rule in (cfg.get("paths") or {}).get("refuse", []):
        probe = rule.get("selftest")
        if not probe:
            row(f"paths: refuse {rule['glob']}", "PreToolUse deny on Write", "SKIP no 'selftest' path in the rule")
        else:
            hit = matches_any(probe, rule["glob"]) and not matches_any(probe, rule.get("unless"))
            row(f"paths: refuse {rule['glob']}", "PreToolUse deny on Write", "ok" if hit else "FAIL selftest path was not refused")

    g = cfg.get("gate")
    if g and g.get("command"):
        row(f"gate: `{g['command']}` on {as_list(g.get('on') or ['stop', 'task'])}, when={g.get('when', 'changed')}",
            "Stop block / TaskCompleted exit 2", check_tool(project, g["command"]))
        if g.get("timeout", 0) > GATE_BUDGET:
            row(f"gate: timeout {g['timeout']}s", "gate budget", f"FAIL over the {GATE_BUDGET}s hook budget; a gate past it renders no decision")
    else:
        row("gate: none configured", "Stop / TaskCompleted", "SKIP nothing gates 'done'")

    for w in cfg.get("watch") or []:
        for p in as_list(w.get("paths")):
            ap = os.path.join(project, p)
            row(f"watch: {p}", "FileChanged check, reported at Stop",
                "ok" if os.path.isfile(ap) else f"FAIL {p} is not a file (watch takes literal file paths, not globs)")
        if w.get("run"):
            row(f"watch: `{w['run']}`", "FileChanged check", check_tool(project, w["run"]))

    sp_cache = {}
    perms = cfg.get("permissions") or {}
    for kind in ("ask", "deny"):
        for r in perms.get(kind) or []:
            sp = settings_path(cfg["_scope"], project)
            if sp not in sp_cache:
                try:
                    with open(sp) as f:
                        sp_cache[sp] = json.load(f)
                except (OSError, ValueError):
                    sp_cache[sp] = {}
            present = r["rule"] in ((sp_cache[sp].get("permissions") or {}).get(kind) or [])
            shape = re.match(r"^[A-Za-z_]+(\(.*\))?$", r["rule"]) is not None
            row(f"{kind}: {r['rule']}", f"permissions.{kind}",
                "ok" if present and shape else ("FAIL not in settings.json; run `rules.py sync`" if shape else "FAIL not a permission rule (Tool or Tool(pattern))"))

    for j in cfg.get("judge") or []:
        sp = settings_path(cfg["_scope"], project)
        try:
            with open(sp) as f:
                groups = (json.load(f).get("hooks") or {}).get("PreToolUse") or []
        except (OSError, ValueError):
            groups = []
        mark = JUDGE_MARK + (j.get("id") or j["rule"][:40])
        present = any(h.get("statusMessage") == mark for g in groups for h in g.get("hooks", []))
        row(f"judge: {j['rule'][:60]}", "PreToolUse prompt hook", "ok" if present else "FAIL not in settings.json; run `rules.py sync`")

    # A behaviour rule with a check is proven by the Stop hook sync wrote for
    # it; one without a check is delivered only, and the row says so.
    checked = [b for b in cfg.get("behaviour") or [] if b.get("check")]
    if checked:
        sp = settings_path(cfg["_scope"], project)
        try:
            with open(sp) as f:
                stop_marks = {h.get("statusMessage") for g in ((json.load(f).get("hooks") or {}).get("Stop") or []) for h in g.get("hooks", [])}
        except (OSError, ValueError):
            stop_marks = set()
        # One Stop hook carries every checked rule: the agent hook when any
        # transcript rule exists (it judges reply rules too), else the prompt hook.
        for b in checked:
            if b.get("check") == "transcript":
                present, mech = TRANSCRIPT_MARK in stop_marks, "Stop agent hook (transcript)"
            else:
                present, mech = bool(stop_marks & {CHECK_MARK, TRANSCRIPT_MARK}), "Stop hook (reply)"
            row(f"behaviour: {b.get('id') or b['rule'][:40]}", mech,
                "ok" if present else "FAIL not in settings.json; run `rules.py sync`")
    for b in cfg.get("behaviour") or []:
        if not b.get("check"):
            row(f"behaviour: {b.get('id') or b['rule'][:40]}", f"injected ({b.get('when', 'always')})", "SKIP delivered, nothing checks it")

    for a in cfg.get("agents") or []:
        path = agent_file(cfg, project, a["agent"])
        if not os.path.isfile(path):
            row(f"agent: {a['agent']}", "disallowedTools", f"FAIL no agent file at {path}")
            continue
        with open(path) as f:
            head = f.read().split("\n---", 2)[0]
        want = ", ".join(as_list(a.get("disallowedTools")))
        row(f"agent: {a['agent']} without {want}", "disallowedTools",
            "ok" if f"disallowedTools: {want}" in head else "FAIL frontmatter does not carry it; run `rules.py sync`")

    installed = None
    for name, lang in (cfg.get("languages") or {}).items():
        if not lang.get("lsp"):
            continue
        if installed is None:
            rc, out, _ = run("claude plugin list --json", project, timeout=30)
            installed = out if rc == 0 else ""
        plugin = lang["lsp"]
        binary = lang.get("lspBinary")
        ok = plugin.split("@")[0] in installed and (not binary or which(binary))
        row(f"{name}: LSP plugin {plugin}", "diagnostics after every edit",
            "ok" if ok else (f"FAIL plugin not installed: claude plugin install {plugin}@claude-plugins-official" if plugin.split("@")[0] not in installed
                             else f"FAIL `{binary}` not on PATH"))

    if has_commands(cfg):
        row("trust: commands may run on this machine", "rules-trusted.json",
            "ok" if cfg["_trusted"] else "FAIL not trusted; read the commands, then `rules.py enable`")

    width = max(len(r[0]) for r in rows) if rows else 10
    print(f"rules selftest  config={cfg['_path']}  scope={cfg['_scope']}  project={project}")
    for rule, mech, result in rows:
        print(f"  {rule.ljust(width)}  {mech.ljust(34)}  {result}")
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    sys.exit(0 if ok else 1)


# ---------------------------------------------------------------- main

def main():
    if len(sys.argv) < 2:
        sys.stderr.write(__doc__)
        sys.exit(64)
    event = sys.argv[1]
    if event == "turn-summary" and len(sys.argv) > 2:
        print(turn_summary(sys.argv[2]))
        return
    if event in ("selftest", "enable", "disable", "trust", "list", "sync", "checks", "enable-rule", "disable-rule", "toggle-rule", "toggle"):
        project = project_dir({})
        cfg = load_config(project)
        if event in ("enable", "trust"):
            enable(cfg)
            sync(project)
            return
        if event == "disable":
            disable(cfg)
            sync(project)
            return
        if event == "list":
            list_rules(project)
            return
        if event == "checks":
            checks(project, (sys.argv[2] if len(sys.argv) > 2 else "on").lower() in ("on", "true", "1"))
            return
        if event == "sync":
            sync(project)
            return
        if event in ("enable-rule", "disable-rule", "toggle-rule"):
            if len(sys.argv) < 3:
                sys.stderr.write(f"usage: rules.py {event} <id> [on|off]\n")
                sys.exit(64)
            want = {"enable-rule": True, "disable-rule": False}.get(event)
            if len(sys.argv) > 3:
                want = sys.argv[3].lower() in ("on", "true", "1")
            toggle_rule(project, sys.argv[2], want)
            return
        if event == "toggle":
            want = None if len(sys.argv) < 3 else sys.argv[2].lower() in ("on", "true", "1")
            toggle_config(cfg, want)
            sync(project)
            return
        if not cfg:
            print(f"rules selftest: no .claude/rules.json in {project} and none in {CONFIG_HOME}")
            sys.exit(1)
        selftest(cfg, project)
        return
    ev = read_event()
    project = project_dir(ev)
    cfg = load_config(project)
    if event == "session-start":
        session_start(cfg, project)
        return
    if event == "turn-summary":
        print(turn_summary(sys.argv[2] if len(sys.argv) > 2 else ev.get("transcript_path", "")))
        return
    if event == "prompt-submit":
        prompt_submit(project)
        return
    if not cfg or cfg["_disabled"]:
        return
    log(f"{event} tool={ev.get('tool_name')} cfg={cfg['_path']} project={project}")
    if event == "pre-edit":
        mark_touched(ev, project)
        pre_edit(cfg, ev, project)
    elif event == "pre-bash":
        mark_touched(ev, project)
        pre_bash(cfg, ev)
    elif event == "post-edit":
        post_edit(cfg, ev, project)
    elif event == "file-changed":
        file_changed(cfg, ev, project)
    elif event == "gate":
        gate(cfg, ev, project, sys.argv[2] if len(sys.argv) > 2 else "stop")
    else:
        sys.stderr.write(f"rules: unknown event {event}\n")
        sys.exit(64)


def fail_closed(event, exc):
    # A broken config or a crash must not read as "allowed". Exit 2 blocks on
    # PreToolUse, Stop and TaskCompleted; PostToolUse cannot block, so it
    # reports the crash beside the tool result instead.
    msg = f"rules: {event} failed ({type(exc).__name__}: {exc}). Fix .claude/rules.json or the plugin before continuing."
    if event == "session-start":
        print(json.dumps({"systemMessage": msg}))
        sys.exit(0)
    if event == "post-edit":
        print(json.dumps({"decision": "block", "reason": msg}))
        sys.exit(0)
    sys.stderr.write(msg + "\n")
    sys.exit(2)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 - every failure must fail closed
        fail_closed(sys.argv[1] if len(sys.argv) > 1 else "?", exc)
