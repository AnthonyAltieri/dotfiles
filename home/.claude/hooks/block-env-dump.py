#!/usr/bin/env python3
"""PreToolUse(Bash) guard: refuse commands that print the process environment.

Blocks: bare `env`/`printenv` (or with only options/assignments), `printenv NAME`,
`export`/`export -p`, `declare`/`typeset` listing forms, bare `set`, and any
reference to /proc/<pid>/environ. `env VAR=x cmd` (running a program) is allowed.
The command is read the way a shell reads it, so text inside quotes, comments and
heredoc bodies is data. Substitutions inside double quotes and unquoted heredocs, and
scripts handed to a shell (`bash -c "..."`, `bash <<EOF`), do run and are checked too.
Fails open on parse errors so it never wedges a session.
"""
import json
import re
import sys

def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason + " Check variables by name only, e.g. [ -n \"$VAR\" ] && echo set.",
    }}))
    sys.exit(0)

WRAPPERS = ("sudo", "command", "builtin", "exec", "nice", "nohup", "time", "timeout", "setsid", "stdbuf", "xargs",
            "if", "then", "else", "elif", "while", "until", "do", "!", "{")
SHELLS = ("bash", "sh", "zsh", "dash", "ksh")


def close(s, i):
    """Index of the `)` that ends the substitution whose body starts at i."""
    depth = 1
    while i < len(s):
        c = s[i]
        if c == "\\":
            i += 1
        elif c == "'":
            i = s.find("'", i + 1)
            if i < 0:
                return len(s)
        elif c == '"':
            i = quoted(s, i + 1, [])[1] - 1
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if not depth:
                return i
        i += 1
    return len(s)


def substitution(s, i, nested):
    """If a command substitution starts at i, note its body and return the index after it."""
    if s.startswith("$((", i):
        end = s.find("))", i)
        return end + 2 if end >= 0 else None
    if s.startswith("$(", i) or (s[i] in "<>" and s.startswith("(", i + 1)):
        end = close(s, i + 2)
        nested.append(s[i + 2:end])
        return end + 1
    if s[i] == "`":
        end = s.find("`", i + 1)
        end = len(s) if end < 0 else end
        nested.append(s[i + 1:end])
        return end + 1
    return None


def quoted(s, i, nested, stop='"'):
    """Read double-quoted text from i; return (text, index after the closing quote)."""
    out = []
    while i < len(s) and s[i] != stop:
        if s[i] == "\\":
            out.append(s[i + 1:i + 2])
            i += 2
            continue
        end = substitution(s, i, nested) if s[i] in "$`" else None
        if end:
            out.append(s[i:end])
            i = end
        else:
            out.append(s[i])
            i += 1
    return "".join(out), i + 1


def commands(s):
    """Return (simple commands as word lists with any heredoc body, scripts run by substitutions)."""
    done, nested, words, word, docs, i = [], [], [], None, [], 0
    current = {"words": words, "stdin": ""}

    def end_word():
        nonlocal word
        if word is not None:
            words.append(word)
            word = None

    def end_command():
        nonlocal words, current
        end_word()
        if words:
            done.append(current)
        words = []
        current = {"words": words, "stdin": ""}

    while i < len(s):
        c = s[i]
        if c == "\\":
            if s[i + 1:i + 2] != "\n":
                word = (word or "") + s[i + 1:i + 2]
            i += 2
        elif c == "'":
            end = s.find("'", i + 1)
            end = len(s) if end < 0 else end
            word = (word or "") + s[i + 1:end]
            i = end + 1
        elif c == '"':
            text, i = quoted(s, i + 1, nested)
            word = (word or "") + text
        elif c == "#" and word is None:
            end = s.find("\n", i)
            i = len(s) if end < 0 else end
        elif s.startswith("<<<", i):
            end_word()
            i += 3
        elif m := re.compile(r"<<(-?)[ \t]*(\\\\?|['\"]?)([^\s'\";|&<>()]+)['\"]?").match(s, i):
            docs.append((current, m[3], bool(m[2]), bool(m[1])))
            i = m.end()
        elif c == "\n":
            end_command()
            i += 1
            for owner, tag, literal, dash in docs:
                body = []
                while i < len(s):
                    end = s.find("\n", i)
                    end = len(s) if end < 0 else end
                    line = s[i:end]
                    i = end + 1
                    if (line.lstrip("\t") if dash else line) == tag:
                        break
                    body.append(line)
                owner["stdin"] += "\n".join(body) + "\n"
                if not literal:
                    quoted("\n".join(body), 0, nested, stop=None)
            docs = []
        elif end := substitution(s, i, nested):
            word = (word or "") + s[i:end]
            i = end
        elif s.startswith("${", i):
            text, end = quoted(s, i + 2, nested, stop="}")
            word = (word or "") + "${" + text + "}"
            i = end
        elif s.startswith("&>", i) or s.startswith(">&", i) or s.startswith("<&", i):
            if word is not None and word.isdigit():
                word = None
            end_word()
            i = re.compile(r"[ \t]*[^\s;|&()<>'\"$`]*").match(s, i + 2).end()
        elif c in ";|&()":
            end_command()
            i += 1
        elif c in " \t":
            end_word()
            i += 1
        elif c in "<>":
            if word is not None and word.isdigit():
                word = None
            end_word()
            m = re.compile(r">?[|]?[ \t]*[^\s;|&()<>'\"$`]*").match(s, i + 1)
            i = m.end()
        else:
            word = (word or "") + c
            i += 1
    end_command()
    return done, nested


def assignments(done):
    """{name: every value the script gives it}, from `X=...`, `export X=...` and `for X in ...`."""
    known = {}
    for cmd in done:
        words = cmd["words"]
        if words[0] in ("export", "local", "readonly", "declare", "typeset"):
            words = words[1:]
        for w in words:
            if not (m := re.match(r"^([A-Za-z_]\w*)=(.*)$", w, re.S)):
                break
            known.setdefault(m[1], []).append(m[2])
        if words[:1] == ["for"] and words[2:3] == ["in"]:
            known.setdefault(words[1], []).extend(words[3:])
        if words[:1] == ["read"]:
            for w in words[1:]:
                known.setdefault(w, []).append("$unknown")
    return known


ENVIRON = r"/proc/[^\s'\"]*environ"


def mentions(done):
    """How often /proc/*/environ is only talked about: echoed, searched for, or written to a file."""
    n = 0
    for cmd in done:
        name = cmd["words"][0].rsplit("/", 1)[-1]
        if name in ("echo", "printf"):
            n += len(re.findall(ENVIRON, "\n".join(cmd["words"])))
        if name in ("cat", "tee"):
            n += len(re.findall(ENVIRON, cmd["stdin"]))
    return n


def dumps(script, known=None, depth=0):
    if depth > 8:
        return None
    done, nested = commands(script)
    known = (known or {}) | assignments(done)
    for cmd in done:
        words = cmd["words"]
        if reason := segment_dumps(words, known):
            return reason
        while words and (words[0] in WRAPPERS or words[0].startswith("-") or re.match(r"^([A-Za-z_]\w*=|[0-9.]+[smhd]?$)", words[0])
                         or words[0].rsplit("/", 1)[-1] == "env"):
            words = words[1:]
        name = words[0].rsplit("/", 1)[-1] if words else ""
        if name in SHELLS:
            for i, w in enumerate(words[1:], 1):
                if re.match(r"^-[a-z]*c[a-z]*$", w):
                    nested += words[i + 1:i + 2]
                    break
            nested.append(cmd["stdin"])
        elif name == "eval":
            nested.append(" ".join(words[1:]))
    for body in nested:
        if body.strip() and (reason := dumps(body, known, depth + 1)):
            return reason
    return None


def segment_dumps(words, known, depth=0):
    if not words:
        return None
    # strip leading assignments and wrappers that run the rest
    while words and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[0]):
        words = words[1:]
    if words[:1] == ["function"]:
        words = words[2:]
    while words and words[0] in WRAPPERS:
        words = words[1:]
        while words and re.match(r"^(-|[0-9.]+[smhd]?$)", words[0]):
            words = words[1:]
    if not words:
        return None
    # A command name built from a parameter
    # expansion ($P, $=P, ${P}, "$P") can expand to a bare `env` that this
    # check never sees. Follow it when the same script assigns it; refuse the rest.
    if m := re.match(r"^\$(?:\{=?|=)?([A-Za-z_]\w*)\}?(.*)$", words[0], re.S):
        name, suffix = m[1], m[2]
        path = re.match(r"^/[\w./-]*$", suffix)
        if path and suffix.rsplit("/", 1)[-1]:
            return segment_dumps([suffix] + words[1:], known, depth + 1)
        values = known.get(name)
        if not values or suffix or depth > 5 or any(re.search(r"[$`]", v.split(None, 1)[0] if v.split() else "") for v in values):
            return "A command name built from a variable ($VAR, $=VAR) can hide an environment dump; use a script or function."
        for v in values:
            if reason := segment_dumps(v.split() + words[1:], known, depth + 1):
                return reason
        return None
    if words[0] == "eval" and any("$" in w for w in words[1:]):
        return "`eval` of a variable can hide an environment dump; use a script or function."
    cmd = words[0].rsplit("/", 1)[-1]
    rest = words[1:]
    if cmd == "env":
        i = 0
        while i < len(rest):
            w = rest[i]
            if w in ("-u", "--unset", "-C", "--chdir", "-S", "--split-string"):
                i += 2
                continue
            if w.startswith("-") or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", w):
                i += 1
                continue
            return None  # env runs a program
        return "`env` with no program prints the whole environment."
    if cmd == "printenv":
        return "`printenv` prints environment values."
    if cmd == "export" and (not rest or all(w.startswith("-") for w in rest)):
        return "`export`/`export -p` prints the environment."
    if cmd in ("declare", "typeset") and (not rest or all(w.startswith("-") for w in rest)):
        return "`declare`/`typeset` with no names prints variables."
    if cmd == "set" and not rest:
        return "Bare `set` prints every shell variable."
    return None

def main():
    try:
        data = json.load(sys.stdin)
        command = data.get("tool_input", {}).get("command", "") or ""
    except Exception:
        sys.exit(0)
    found = len(re.findall(ENVIRON, command))
    if found:
        try:
            found -= mentions(commands(command)[0])
        except (IndexError, RecursionError):
            pass
    if found > 0:
        deny("Reading /proc/*/environ prints process secrets.")
    try:
        reason = dumps(command)
    except (IndexError, RecursionError) as e:
        print(f"block-env-dump could not read this command: {e!r}", file=sys.stderr)
        reason = None
    if reason:
        deny("Blocked: " + reason)
    sys.exit(0)

if __name__ == "__main__":
    main()
