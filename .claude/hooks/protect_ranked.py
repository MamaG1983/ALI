#!/usr/bin/env python3
"""Claude Code hook: protect the ranked Grocery Bot.

PreToolUse  Bash            -> deny pushes to the ranked branch; ask before merging a PR, changing the
                               ranked files from the shell, or starting a real ranked match outside
                               the start window.
PreToolUse  Edit|Write|...  -> ask before changing the ranked bot, its hash lock or the workflow.
PostToolUse Edit|Write|...  -> after such a change: compile town_ai.py and check the hash lock
                               (warning only, the edit is never undone).
"""
import fnmatch
import json
import os
import re
import shlex
import subprocess
import sys
from datetime import datetime

RANKED_BRANCH = "claude/grocerybot-install-script-sz1wnv"
PROTECTED = (
    "grocerybot_v2_town/town_ai.py",
    "grocerybot_v2_town/grocerybot.toml",
    ".github/ranked-bot.sha256",
    ".github/workflows/grocerybot-ranked.yml",
)


def repo_root():
    root = os.environ.get("CLAUDE_PROJECT_DIR")
    if root:
        return root
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except Exception:
        return os.getcwd()


def current_branch(root):
    try:
        return subprocess.check_output(
            ["git", "-C", root, "rev-parse", "--abbrev-ref", "HEAD"],
            text=True, stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:
        return ""


def out(event, decision=None, reason="", context=""):
    spec = {"hookEventName": event}
    if decision:
        spec["permissionDecision"] = decision
        spec["permissionDecisionReason"] = reason
    if context:
        spec["additionalContext"] = context
    print(json.dumps({"hookSpecificOutput": spec}))
    sys.exit(0)


def protected_rel(path, root):
    if not path:
        return None
    p = os.path.normpath(os.path.join(root, path)) if not os.path.isabs(path) else os.path.normpath(path)
    for rel in PROTECTED:
        if p == os.path.normpath(os.path.join(root, rel)) or p.endswith(os.sep + rel):
            return rel
    return None


# --- Bash commands -----------------------------------------------------------------------------
# The command is split into simple commands, so that `git -C . push`, `cd x && sed -i ...` and
# `bash -c '...'` are judged by what they do. It is a guard against mistakes, not a sandbox: a
# script file that pushes or edits is not seen. Branch protection on GitHub is the real lock.

SEPARATORS = set(";&|()\n")
WRAPPERS = {"sudo", "env", "time", "timeout", "nice", "nohup", "command", "exec", "xargs", "builtin",
            "then", "do", "else", "if", "while", "until", "!", "{"}
SHELLS = {"bash", "sh", "zsh", "dash"}
CHECKED = SHELLS | {"git", "gh", "eval", "cd", "python", "python3", "node", "ruby", "sed", "perl", "cp", "mv", "install",
                    "rsync", "ln", "tee", "truncate", "rm", "unlink", "shred", "dd", "patch", "find", "curl", "wget"}
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n(.*?)(?:\n[ \t]*\2[ \t]*(?=\n|$)|\Z)", re.S)
PRIORITY = {"deny": 2, "ask": 1}

MSG_PUSH = (f"Blokkert: push til ranked-grenen {RANKED_BRANCH}. Ranked-boten endres bare via PR "
            "som brukeren merger. Push til arbeidsgrenen og lag en PR.")
MSG_UNKNOWN = f"Kan ikke lese hvor denne pushen går. Den må ikke gå til {RANKED_BRANCH}."
MSG_MERGE = "Merge av PR endrer ranked-grenen. Gjør det bare når brukeren selv har bedt om det."
MSG_WRITE = ("Kommandoen endrer {} som er en del av ranked-boten. Endring krever parret test i blandet "
             "liga og ny .github/ranked-bot.sha256 i samme PR.")
MSG_RANKED = ("Dette kan starte en ekte ranked-kamp. Sjekk at brukeren vil det, at tiden er riktig "
              "(ca. 14:35–14:50 eller 18:35–18:50) og at ingen annen kjøring er i gang.")


# A scheduled session starts ranked at 14:40 and 18:40 Oslo time with nobody there to answer a question,
# so exactly that command passes in the start window. Everything else that can start a match still asks.
START_WINDOWS = (((14, 35), (14, 58)), ((18, 35), (18, 58)))
START_PATH = re.compile(r"/?repos/MamaG1983/ALI/actions/workflows/grocerybot-ranked\.yml/dispatches", re.I)
START_FIELDS = ["inputs[practice]=false", f"ref={RANKED_BRANCH}"]


def in_start_window(now=None):
    if now is None:
        try:
            from zoneinfo import ZoneInfo
            now = datetime.now(ZoneInfo("Europe/Oslo"))
        except Exception:       # no time zone data: ask rather than guess
            return False
    return any(start <= (now.hour, now.minute) <= end for start, end in START_WINDOWS)


def is_normal_start(args):
    """`gh api -X POST .../grocerybot-ranked.yml/dispatches -f ref=<ranked> -f inputs[practice]=false`, nothing more."""
    fields, plain, i = [], [], 0
    while i < len(args):
        if args[i] in ("-X", "--method") and args[i + 1:i + 2] == ["POST"]:
            i += 1
        elif args[i] in ("-f", "-F", "--field", "--raw-field") and i + 1 < len(args):
            i += 1
            fields.append(args[i])
        else:
            plain.append(args[i])
        i += 1
    return (len(plain) == 2 and plain[0] == "api" and bool(START_PATH.fullmatch(plain[1]))
            and sorted(fields) == START_FIELDS)


def split_commands(text):
    """Simple commands as word lists; redirections stay in the list as their own words."""
    lex = shlex.shlex(text.replace("\\\n", " "), posix=True, punctuation_chars=";&|()<>\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    words = []
    for word in lex:
        if word[0] in SEPARATORS and set(word) <= SEPARATORS | set("<>") and word not in ("&>", "&>>"):
            if words and words[-1] in (">", ">>") or word in (">&", "<&"):
                words.append(word)
                continue
            if words:
                yield words
            words = []
        else:
            words.append(word)
    if words:
        yield words


class BashCheck:
    def __init__(self, root, cwd, now=None):
        self.root = root
        self.cwd = cwd
        self.now = now          # Oslo time, only given by the tests
        self.branch = {}        # git folder -> branch after a `git switch` earlier in the command
        self.vars = {}          # shell variables set earlier in the command: NAME=x, for NAME in ...
        self.found = []

    def add(self, decision, reason):
        self.found.append((decision, reason))

    # paths
    def full(self, path):
        return os.path.normpath(os.path.join(self.cwd, os.path.expanduser(path)))

    def touches(self, path):
        """The protected file that `path` is, or contains when it is a folder."""
        p = self.full(path)
        for rel in PROTECTED:
            target = os.path.normpath(os.path.join(self.root, rel))
            if p == target or target.startswith(p.rstrip(os.sep) + os.sep) or p.endswith(os.sep + rel):
                return rel
        return None

    def written(self, *paths):
        for path in paths:
            rel = self.touches(path)
            if rel:
                self.add("ask", MSG_WRITE.format(rel))
                return

    # running
    def run(self, text, depth=0):
        if depth > 4:
            return
        bodies = []

        def drop(m):
            bodies.append((text[text.rfind("\n", 0, m.start()) + 1:m.start()], m.group(4)))
            return m.group(3) + "\n"

        text_only = re.sub(r"^[ \t]*#.*$", "", HEREDOC.sub(drop, text), flags=re.M)
        for cmd in split_commands(text_only):
            self.simple(cmd, depth)
        for line, body in bodies:
            if re.search(r"\b(?:bash|sh|zsh)\b", line):
                self.run(body, depth + 1)
            elif re.search(r"\b(?:python[\d.]*|node|ruby|perl)\b", line):
                self.code(body)
            elif re.search(r"\bgit\b.*\bapply\b|\bpatch\b", line):
                self.patch_text(body)

    def simple(self, words, depth):
        words = self.redirects([w for word in words for w in self.expand(word)])
        if words[:1] == ["for"] and words[2:3] == ["in"]:
            self.vars[words[1]] = words[3:]
            return
        while words and (re.match(r"\w+=", words[0]) or words[0] in WRAPPERS):
            first, words = words[0], words[1:]
            if first not in WRAPPERS:
                self.vars.update([(first.split("=", 1)[0], [first.split("=", 1)[1]])])
            else:               # skip the wrapper's own arguments: timeout 60 git, sudo -u me git
                start = next((i for i, w in enumerate(words) if os.path.basename(w) in CHECKED), None)
                words = words[start:] if start is not None else words
        for word in words:      # "$(git push)" inside double quotes arrives as one word
            for inner in re.findall(r"\$\(([^()]*)\)|`([^`]*)`", word):
                self.run(inner[0] or inner[1], depth + 1)
        if not words:
            return
        name, args = os.path.basename(words[0]), words[1:]
        opts = [a for a in args if a.startswith("-") and a != "-"]
        rest = [a for a in args if not a.startswith("-")]
        if name == "cd":
            self.cwd = self.full(rest[0]) if rest else os.path.expanduser("~")
        elif name == "git":
            self.git(args)
        elif name == "gh":
            self.gh(args)
        elif name in SHELLS or name == "eval":
            if name == "eval":
                self.run(" ".join(args), depth + 1)
            elif any(re.fullmatch(r"-\w*c", a) for a in opts) and rest:
                self.run(rest[0], depth + 1)
        elif re.fullmatch(r"python[\d.]*|node|ruby", name):
            for flag, code in zip(args, args[1:]):
                if flag in ("-c", "-e"):
                    self.code(code)
        elif name in ("sed", "perl"):
            if any(re.match(r"-[a-zA-Z]*i|--in-place", a) for a in opts):
                self.written(*rest)
        elif name in ("cp", "mv", "install", "rsync", "ln"):
            self.copy(name, args, rest)
        elif name in ("tee", "truncate", "rm", "unlink", "shred"):
            self.written(*rest)
        elif name == "dd":
            self.written(*[a[3:] for a in args if a.startswith("of=")])
        elif name in ("curl", "wget"):
            self.written(*[b for a, b in zip(args, args[1:]) if a in ("-o", "-O", "--output", "--output-document")])
        elif name == "find":
            for i, a in enumerate(args):
                if a in ("-exec", "-execdir", "-ok"):
                    self.simple(args[i + 1:], depth + 1)
        elif name == "patch" and "--dry-run" not in opts:
            self.patch_files([self.stdin] if self.stdin else rest[1:] or [None])
            self.written(*rest[:1])

    def expand(self, word):
        m = re.search(r"\$(?:\{(\w+)\}|(\w+))", word)
        values = self.vars.get(m.group(1) or m.group(2)) if m else None
        if not values:
            return [word]
        return [word[:m.start()] + v + word[m.end():] for v in values]

    def redirects(self, words):
        self.stdin, kept, i = None, [], 0
        while i < len(words):
            w = words[i]
            if w and set(w) <= set("<>&|") and set(w) & set("<>"):
                target = words[i + 1] if i + 1 < len(words) else ""
                if ">" in w and w != ">&":
                    self.written(target)
                elif w == "<":
                    self.stdin = target
                i += 2
            else:
                kept.append(w)
                i += 1
        return kept

    def code(self, text):
        """Inline Python/Node: ask when a protected path, or a variable naming one, is written to."""
        for rel in PROTECTED:
            if rel not in text:
                continue
            quoted = r"['\"][^'\"\n]*" + re.escape(rel) + r"['\"]"
            names = re.findall(r"\b(\w+)\s*=\s*(?:[\w.]+\()?" + quoted + r"\)?\s*(?:[;\n]|$)", text)
            path = "(?:" + "|".join([quoted] + [rf"\b{n}\b" for n in names]) + ")"
            if re.search(rf"open\(\s*{path}\s*,\s*(?:mode=)?['\"]\w*[wax+]|{path}\)?\.(?:write_|unlink|rename|replace\(|open\(['\"][wa])|"
                         rf"(?:shutil\.\w+|os\.(?:replace|rename))\([^\n]*,\s*{path}|os\.(?:remove|unlink)\(\s*{path}|"
                         rf"writeFile\w*\(\s*{path}", text):
                self.add("ask", MSG_WRITE.format(rel))
                return

    def copy(self, name, args, rest):
        dest, sources = (rest[-1], rest[:-1]) if len(rest) > 1 else (None, rest)
        for i, a in enumerate(args):
            if a in ("-t", "--target-directory") and i + 1 < len(args):
                dest, sources = args[i + 1], [r for r in rest if r != args[i + 1]]
            elif a.startswith("--target-directory="):
                dest, sources = a.split("=", 1)[1], rest
        if name == "mv":
            self.written(*sources)
        if not dest:
            return
        if os.path.isdir(self.full(dest)) or dest.endswith("/"):
            for s in sources:
                whole = s.endswith(("/", "/.")) or "*" in s or s == "."
                self.written(dest if whole else os.path.join(dest, os.path.basename(s)))
        else:
            self.written(dest)

    def patch_files(self, files):
        for path in files:
            try:
                with open(self.full(path), encoding="utf-8", errors="replace") as f:
                    self.patch_text(f.read())
            except (OSError, TypeError):
                self.add("ask", "Kan ikke lese patchen på forhånd. Sjekk at den ikke endrer ranked-boten.")

    def patch_text(self, text):
        for rel in PROTECTED:
            if re.search(r"^(?:\+\+\+|---|diff|rename|copy) .*" + re.escape(rel), text, re.M):
                self.add("ask", MSG_WRITE.format(rel))
                return

    # git
    def git(self, args):
        folder, args = self.cwd, list(args)
        while args and args[0].startswith("-"):
            opt = args.pop(0)
            if opt in ("-C", "-c", "--git-dir", "--work-tree", "--namespace") and args:
                value = args.pop(0)
                if opt in ("-C", "--work-tree"):
                    folder = os.path.normpath(os.path.join(folder, os.path.expanduser(value)))
        if not args:
            return
        sub, args = args[0], args[1:]
        old, self.cwd = self.cwd, folder
        try:
            self.git_sub(sub, args, folder)
        finally:
            self.cwd = old

    def git_sub(self, sub, args, folder):
        rest = [a for a in args if not a.startswith("-")]
        if sub == "push":
            self.push(args, folder)
        elif sub in ("switch", "checkout", "restore"):
            if sub == "restore":
                if not ({"--staged", "-S"} & set(args)) or {"--worktree", "-W"} & set(args):
                    self.written(*rest)
            elif "--" in args:
                self.written(*args[args.index("--") + 1:])
            elif {"-b", "-B", "-c", "-C", "--create", "--orphan"} & set(args):
                self.branch[folder] = rest[0] if rest else ""
            elif rest:
                known = subprocess.run(["git", "-C", folder, "rev-parse", "-q", "--verify", "refs/heads/" + rest[0]],
                                       capture_output=True).returncode == 0
                if known or rest[0] == RANKED_BRANCH:
                    self.branch[folder] = rest[0]
                if sub == "checkout":
                    self.written(*rest[0 if not known else 1:])
        elif sub in ("rm", "mv"):
            if "--cached" not in args:
                self.written(*rest)
        elif sub == "apply":
            if not {"--check", "--stat", "--numstat", "--summary"} & set(args) or "--apply" in args:
                files = [a for a in rest if a != "-"]
                self.patch_files(files or [self.stdin])

    def push(self, args, folder):
        words, flags, i = [], set(), 0
        while i < len(args):
            a = args[i]
            if a in ("-o", "--push-option", "--receive-pack", "--exec", "--repo"):
                i += 1
            elif a.startswith("-") and a != "-":
                flags.add(a)
            else:
                words.append(a)
            i += 1
        if {"--dry-run", "-n"} & flags:
            return
        if {"--all", "--branches", "--mirror"} & flags:
            return self.add("deny", MSG_PUSH)
        here = self.branch.get(folder)
        if here is None:
            here = current_branch(folder)
        specs = words[1:]
        if not specs:
            if "--tags" not in flags and here == RANKED_BRANCH:
                self.add("deny", MSG_PUSH)
            return
        for spec in specs:
            dest = spec.lstrip("+").split(":", 1)[-1]
            if dest in ("HEAD", "@", ""):
                dest = here
            dest = re.sub(r"^refs/heads/", "", dest)
            if "$" in dest or "`" in dest:
                self.add("ask", MSG_UNKNOWN)
            elif fnmatch.fnmatchcase(RANKED_BRANCH, dest):
                self.add("deny", MSG_PUSH)

    # GitHub CLI
    def gh(self, args):
        rest = [a for a in args if not a.startswith("-")]
        text = " ".join(args)
        body = {"--input", "--json"} & {a.split("=")[0] for a in args}
        no_practice = re.search(r"practice\]?=(?!true\b)", text)
        if rest[:2] == ["pr", "merge"]:
            self.add("ask", MSG_MERGE)
        elif rest[:2] == ["run", "rerun"]:
            self.add("ask", MSG_RANKED)
        elif rest[:2] == ["workflow", "run"]:
            if no_practice or body:
                self.add("ask", MSG_RANKED)
        elif rest[:1] == ["api"]:
            method = re.search(r"(?:^| )(?:-X ?|--method[ =])(\w+)", text)
            fields = any(re.match(r"-[fF]|--(?:raw-)?field|--input", a) for a in args)
            if (method.group(1).upper() if method else "POST" if fields else "GET") == "GET":
                return
            if re.search(r"pulls/\d+/(?:merge|ccr/auto_merge)\b|/merges\b", text):
                self.add("ask", MSG_MERGE)
            elif re.search(r"git/refs/heads/" + re.escape(RANKED_BRANCH), text):
                self.add("deny", MSG_PUSH)
            elif re.search(r"/contents/", text):
                # Without a branch the API writes to the default branch, which is the ranked one.
                target = re.search(r"\bbranch=(\S+)", text)
                if not target or target.group(1) == RANKED_BRANCH:
                    self.add("deny", MSG_PUSH)
            elif re.search(r"/actions/(?:runs|jobs)/\d+/rerun", text):
                self.add("ask", MSG_RANKED)
            elif re.search(r"/dispatches\b", text) and (no_practice or body):
                if not (is_normal_start(args) and in_start_window(self.now)):
                    self.add("ask", MSG_RANKED)


def check_bash(cmd, root, cwd):
    check = BashCheck(root, cwd)
    try:
        check.run(cmd)
    except Exception:   # unreadable quoting: never let that be a way past the guard
        if re.search(r"\bgit\b[^\n]*\bpush\b", cmd):
            if RANKED_BRANCH in cmd or current_branch(cwd) == RANKED_BRANCH:
                check.add("deny", MSG_PUSH)
            else:
                check.add("ask", MSG_UNKNOWN)
        if re.search(r"pr\s+merge|pulls/\d+/merge", cmd):
            check.add("ask", MSG_MERGE)
        if any(rel in cmd for rel in PROTECTED):
            check.add("ask", "Kan ikke tolke kommandoen, og den nevner en fil i ranked-boten.")
    if check.found:
        out("PreToolUse", *max(check.found, key=lambda f: PRIORITY[f[0]]))
    out("PreToolUse")


def check_edit_pre(path, root):
    rel = protected_rel(path, root)
    if rel:
        out("PreToolUse", "ask",
            f"{rel} er en del av ranked-boten. Endring krever parret test i blandet liga og ny "
            ".github/ranked-bot.sha256 i samme PR.")
    out("PreToolUse")


def check_edit_post(path, root):
    rel = protected_rel(path, root)
    if not rel:
        sys.exit(0)
    notes = []
    bot = os.path.join(root, "grocerybot_v2_town/town_ai.py")
    r = subprocess.run([sys.executable, "-m", "py_compile", bot], capture_output=True, text=True)
    if r.returncode != 0:
        notes.append("town_ai.py kompilerer IKKE:\n" + (r.stderr or r.stdout).strip())
    r = subprocess.run(["sha256sum", "--check", "--quiet", ".github/ranked-bot.sha256"],
                       cwd=root, capture_output=True, text=True)
    if r.returncode != 0:
        notes.append("Hash-låsen stemmer ikke lenger (forventet hvis boten er endret med vilje). "
                     "Oppdater med: sha256sum grocerybot_v2_town/town_ai.py "
                     "grocerybot_v2_town/grocerybot.toml > .github/ranked-bot.sha256\n"
                     + (r.stdout + r.stderr).strip())
    if notes:
        msg = "\n\n".join(notes)
        print(json.dumps({"systemMessage": msg,
                          "hookSpecificOutput": {"hookEventName": "PostToolUse",
                                                 "additionalContext": msg}}))
    sys.exit(0)


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    event = data.get("hook_event_name", "PreToolUse")
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    root = repo_root()
    if tool == "Bash":
        if event == "PreToolUse":
            check_bash(ti.get("command", ""), root, data.get("cwd") or root)
        sys.exit(0)
    path = ti.get("file_path") or ti.get("notebook_path") or ""
    if event == "PreToolUse":
        check_edit_pre(path, root)
    elif event == "PostToolUse":
        check_edit_post(path, root)
    sys.exit(0)


if __name__ == "__main__":
    main()
