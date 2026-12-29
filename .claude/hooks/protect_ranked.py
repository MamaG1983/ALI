#!/usr/bin/env python3
"""Claude Code hook: protect the ranked Grocery Bot.

PreToolUse  Bash            -> deny `git push` to the ranked branch; ask before merging a PR.
PreToolUse  Edit|Write|...  -> ask before changing the ranked bot, its hash lock or the workflow.
PostToolUse Edit|Write|...  -> after such a change: compile town_ai.py and check the hash lock
                               (warning only, the edit is never undone).
"""
import json
import os
import re
import subprocess
import sys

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


def check_bash(cmd, root):
    pushes = re.findall(r"\bgit\b(?:\s+-C\s+\S+)?\s+push\b[^;&|\n]*", cmd)
    for push in pushes:
        if RANKED_BRANCH in push:
            out("PreToolUse", "deny",
                f"Blokkert: push til ranked-grenen {RANKED_BRANCH}. Ranked-boten endres bare via PR "
                "som brukeren merger. Push til arbeidsgrenen og lag en PR.")
        args = [a for a in push.split()[2:] if not a.startswith("-")]
        # `git push` / `git push origin` with no refspec pushes the current branch.
        if len(args) <= 1 and current_branch(root) == RANKED_BRANCH:
            out("PreToolUse", "deny",
                f"Blokkert: du står på ranked-grenen {RANKED_BRANCH}, og denne pushen ville gått dit.")
    if re.search(r"\bgh\s+api\b.*pulls/\d+/merge\b", cmd) or re.search(r"\bgh\s+pr\s+merge\b", cmd):
        out("PreToolUse", "ask",
            "Merge av PR endrer ranked-grenen. Gjør det bare når brukeren selv har bedt om det.")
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
            check_bash(ti.get("command", ""), root)
        sys.exit(0)
    path = ti.get("file_path") or ti.get("notebook_path") or ""
    if event == "PreToolUse":
        check_edit_pre(path, root)
    elif event == "PostToolUse":
        check_edit_post(path, root)
    sys.exit(0)


if __name__ == "__main__":
    main()
