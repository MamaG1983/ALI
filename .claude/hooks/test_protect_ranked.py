#!/usr/bin/env python3
"""Tests for protect_ranked.py. Nothing here runs the commands: they are only fed to the hook.

Run: python3 .claude/hooks/test_protect_ranked.py
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "protect_ranked.py")
sys.path.insert(0, os.path.dirname(HOOK))
sys.dont_write_bytecode = True
import protect_ranked as hook  # noqa: E402

R = "claude/grocerybot-install-script-sz1wnv"
BOT = "grocerybot_v2_town/town_ai.py"
TOML = "grocerybot_v2_town/grocerybot.toml"
LOCK = ".github/ranked-bot.sha256"
FLOW = ".github/workflows/grocerybot-ranked.yml"
API = "gh api -X POST repos/MamaG1983/ALI/actions/workflows/grocerybot-ranked.yml/dispatches -f ref=" + R
START = API + " -f 'inputs[practice]=false'"     # the command in CLAUDE.md and in the scheduled task


class HookTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = os.path.realpath(cls.tmp.name)
        for rel in (BOT, TOML, LOCK, FLOW, "grocerybot_v2_lab/town_ai.py"):
            path = os.path.join(cls.root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write("x = 1\n")
        for name, target in (("bot.patch", BOT), ("lab.patch", "grocerybot_v2_lab/town_ai.py")):
            with open(os.path.join(cls.root, name), "w") as f:
                f.write(f"--- a/{target}\n+++ b/{target}\n@@ -1 +1 @@\n-x = 1\n+x = 2\n")
        cls.git("init", "-q", "-b", R)
        cls.git("-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                "commit", "-q", "--allow-empty", "-m", "x")
        cls.git("branch", "work")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def git(cls, *args):
        subprocess.run(["git", "-C", cls.root, *args], check=True, capture_output=True)

    def ask_hook(self, tool, tool_input, cwd=None):
        data = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input,
                "cwd": cwd or self.root}
        r = subprocess.run([sys.executable, HOOK], input=json.dumps(data), capture_output=True, text=True,
                           env={**os.environ, "CLAUDE_PROJECT_DIR": self.root})
        self.assertEqual(r.returncode, 0, r.stderr)
        if not r.stdout.strip():
            return None
        return json.loads(r.stdout)["hookSpecificOutput"].get("permissionDecision")

    def check(self, expected, commands, branch="work", cwd=None):
        self.git("switch", "-q", branch)
        for cmd in commands:
            with self.subTest(cmd=cmd, branch=branch):
                self.assertEqual(self.ask_hook("Bash", {"command": cmd}, cwd), expected)

    def test_push_from_ranked_branch_is_denied(self):
        self.check("deny", [
            "git push", "git push origin", "git push origin HEAD", "git push origin @", "git push -u origin HEAD",
            "git -C . push", f"git -C {self.root} push origin HEAD", "git -c a.b=c push", "git push --force origin +HEAD",
            "cd grocerybot_v2_town && git push", "true; git push", "FOO=1 git push", "bash -c 'git push origin HEAD'",
            "git commit -m 'don''t' && git push", "echo \"$(git push)\"",
            "git commit -F - <<'EOF'\nit's done\nEOF\ngit push",
        ], branch=R)

    def test_push_to_ranked_branch_is_denied_from_anywhere(self):
        self.check("deny", [
            f"git push origin {R}", f"git push origin HEAD:{R}", f"git push origin work:refs/heads/{R}",
            f"git push origin +work:{R}", f"git push origin :{R}", f"git push origin --delete {R}",
            f"git push origin '{R}'", "git push --all origin", "git push --mirror", "git push origin 'refs/heads/*'",
            f"timeout 60 git push origin HEAD:{R}", f"sudo -u me git push origin HEAD:{R}",
            f"B={R}; git push origin HEAD:$B", f"git push origin \\\n  HEAD:{R}",
            f"if true; then git push origin HEAD:{R}; fi", f"git checkout {R} && git push", f"git switch {R}; git push origin HEAD",
        ])

    def test_unknown_push_target_asks(self):
        self.check("ask", ["git push origin $B", "git push origin HEAD:$(cat branch)"])

    def test_normal_push_is_silent(self):
        self.check(None, ["git push", "git push -u origin work", "git push origin HEAD", "git -C . push",
                          "git push origin HEAD:refs/heads/work", "git push --tags", "git push -o ci.skip origin work",
                          "git commit -m 'why git push matters'"])
        self.check(None, ["git push origin work", f"git push origin {R}:work",
                          "git switch -c new && git push -u origin HEAD", "git stash push", "git log --grep push"],
                   branch=R)

    def test_shell_writes_to_ranked_bot_ask(self):
        self.check("ask", [
            f"sed -i s/a/b/ {BOT}", f"sed -i.bak 's/a/b/' {BOT}", f"sed -E -i s/a/b/ ./{TOML}",
            f"perl -pi -e s/a/b/ {BOT}", f"cp x.py {BOT}", "cp grocerybot_v2_lab/town_ai.py grocerybot_v2_town/",
            "cp -r other/grocerybot_v2_town .", "cp -t grocerybot_v2_town a/town_ai.py", f"mv x.py {BOT}",
            f"mv {BOT} old.py", f"rm {BOT}", "rm -rf grocerybot_v2_town", f"echo x > {BOT}", f"echo x >> {BOT}",
            f"echo x >{BOT}", f"cat a | tee {BOT}", f"sha256sum {BOT} {TOML} > {LOCK}", f"truncate -s 0 {BOT}",
            f"dd if=x of={BOT}", "cd grocerybot_v2_town && sed -i s/a/b/ town_ai.py", f"sed -i s/a/b/ {self.root}/{BOT}",
            f"sed -i s/a/b/ {FLOW}", f"cat > {BOT} <<'EOF'\nprint(1)\nEOF",
            "git apply bot.patch", "git apply < bot.patch", "patch -p1 < bot.patch", "cat x | git apply",
            f"git checkout HEAD~1 -- {BOT}", f"git restore {BOT}", "git checkout -- .", f"git rm {BOT}",
            f"timeout 5 sed -i s/a/b/ {BOT}", f"find . -name x -exec sed -i s/a/b/ {BOT} \\;",
            f"for f in {BOT}; do sed -i s/a/b/ $f; done", f"F={BOT}; sed -i s/a/b/ \"$F\"", f"curl -o {BOT} https://x",
            f"python3 - <<'EOF'\np = '{BOT}'\ns = open(p).read()\nopen(p, 'w').write(s)\nEOF",
            f"python3 -c \"open('{BOT}','w').write('')\"",
            f"python3 - <<'EOF'\nfrom pathlib import Path\nPath('{BOT}').write_text('')\nEOF",
        ])

    def test_reading_and_testing_the_bot_is_silent(self):
        self.check(None, [
            f"cat {BOT}", f"sed -n 1,5p {BOT}", f"grep -i x {BOT}", f"cp {BOT} /tmp/base.py", f"diff {BOT} x.py",
            f"python3 grocerybot_v2_lab/harness.py {BOT} seeds=11 > /tmp/out.txt 2>&1",
            f"python3 -c \"print(open('{BOT}').read())\"", "sha256sum --check .github/ranked-bot.sha256",
            "sed -i s/a/b/ grocerybot_v2_lab/town_ai.py", "cd grocerybot_v2_lab && sed -i s/a/b/ town_ai.py",
            "git apply lab.patch", "git apply --check bot.patch", f"git add {BOT}", f"git diff -- {BOT}",
            f"python3 - <<'EOF'\ns = open('{BOT}').read()\nopen('/tmp/x.py', 'w').write(s)\nEOF",
            f"python3 - <<'EOF'\nfrom pathlib import Path\ns = Path('{BOT}').read_text().replace('a', 'b')\nEOF",
            "cp -r grocerybot_v2_town /tmp/cand && sed -i s/a/b/ /tmp/cand/town_ai.py", "# don't\nls",
            f"for s in 1 2; do python3 h.py {BOT} seeds=$s; done | tee /tmp/o.txt",
            f"git show origin/{R}:{BOT} > /tmp/b.py",
            f"git restore --staged {BOT}", f"echo 'sed -i s/a/b/ {BOT}'",
        ])

    def test_starting_ranked_asks(self):
        self.check("ask", [
            "gh workflow run grocerybot-ranked.yml -f practice=false", f"{API} --input body.json",
            "gh workflow run grocerybot-ranked.yml --json < body.json",
            "gh run rerun 123", "gh api -X POST repos/MamaG1983/ALI/actions/runs/123/rerun",
        ])

    def decision_at(self, cmd, hour, minute):
        check = hook.BashCheck(self.root, self.root, datetime(2026, 12, 28, hour, minute))
        check.run(cmd)
        return [d for d, _ in check.found]

    def test_the_scheduled_start_passes_only_in_the_window(self):
        listing = ("gh api \"repos/MamaG1983/ALI/actions/workflows/grocerybot-ranked.yml/runs?per_page=10\" "
                   "--jq '.workflow_runs[]|select(.status!=\"completed\")|\"\\(.id) \\(.event)\"'")
        for cmd in (START, f"{listing}\n{START}", START.replace("-f 'inputs", "-F 'inputs")):
            for at in ((14, 35), (14, 40), (14, 58), (18, 35), (18, 40), (18, 58)):
                with self.subTest(cmd=cmd, at=at):
                    self.assertEqual(self.decision_at(cmd, *at), [])
            for at in ((0, 0), (14, 34), (14, 59), (15, 0), (18, 34), (18, 59), (22, 0)):
                with self.subTest(cmd=cmd, at=at):
                    self.assertEqual(self.decision_at(cmd, *at), ["ask"])

    def test_claude_dispatch_at_all_five_check_ins(self):
        # Actions chains matches independently. Only two Claude starts are unattended.
        for match_hour in (11, 13, 15, 19, 21):
            with self.subTest(match_hour=match_hour):
                expected = [] if match_hour in (15, 19) else ["ask"]
                self.assertEqual(self.decision_at(START, match_hour - 1, 45), expected)
                self.assertEqual(self.decision_at("gh run rerun 123", match_hour - 1, 45), ["ask"])

    def test_other_starts_ask_in_the_window_too(self):
        for cmd in (START.replace(R, "work"), START.replace(f" -f ref={R}", ""), f"{START} -f 'inputs[seeds]=1'",
                    f"{START} --input body.json", f"{START} --hostname example.com", f"{API} --input body.json",
                    START.replace("ALI/", "other/"), START.replace("=false", "=$P"),
                    "gh run rerun 123", "gh api -X POST repos/MamaG1983/ALI/actions/runs/123/rerun"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.decision_at(cmd, 14, 40), ["ask"])
        self.assertEqual(self.decision_at(f"{START} && git push origin HEAD:{R}", 14, 40), ["deny"])

    def test_clock_is_oslo_time(self):
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo("Europe/Oslo"))
        self.assertEqual(hook.in_start_window(), hook.in_start_window(now))

    def test_practice_and_reading_runs_is_silent(self):
        self.check(None, [
            "gh workflow run grocerybot-ranked.yml", "gh workflow run grocerybot-ranked.yml -f practice=true",
            f"{API} -f 'inputs[practice]=true' -f 'inputs[seeds]=1-3'", "gh run view 123", "gh run list",
            "gh api repos/MamaG1983/ALI/actions/runs/123", "gh api repos/MamaG1983/ALI/pulls/3",
            "gh api repos/MamaG1983/ALI/pulls -f title=x -f head=work -f base=" + R,
        ])

    def test_merge_and_api_writes(self):
        self.check("ask", ["gh pr merge 36", "gh api -X PUT repos/MamaG1983/ALI/pulls/36/merge",
                           "gh api repos/MamaG1983/ALI/pulls/36/merge -X PUT -f merge_method=squash"])
        self.check("deny", [f"gh api -X PATCH repos/MamaG1983/ALI/git/refs/heads/{R} -f sha=abc",
                            "gh api -X PUT repos/MamaG1983/ALI/contents/x.py -f message=x -f content=eA==",
                            f"gh api -X PUT repos/MamaG1983/ALI/contents/x.py -f branch={R} -f content=eA=="])
        self.check(None, ["gh api -X PUT repos/MamaG1983/ALI/contents/x.py -f branch=work -f content=eA==",
                          f"gh api 'repos/MamaG1983/ALI/contents/{BOT}?ref=work'"])

    def test_edit_tools(self):
        self.assertEqual(self.ask_hook("Edit", {"file_path": os.path.join(self.root, BOT)}), "ask")
        self.assertIsNone(self.ask_hook("Edit", {"file_path": os.path.join(self.root, "README.md")}))


if __name__ == "__main__":
    unittest.main()
