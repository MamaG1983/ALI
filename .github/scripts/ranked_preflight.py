"""Offline sanity check only. Never authorizes live play or calls the CLI."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import tomllib

ROOT = Path(__file__).resolve().parents[2]
BOT = Path("grocerybot_v2_town")
FILES = ("town_ai.py", "grocerybot.toml")


def check(root=ROOT):
    approved = (root / ".github/ranked-bot.sha256").read_text().splitlines()
    hashes = {}
    with tempfile.TemporaryDirectory() as folder:
        for name in FILES:
            path = BOT / name
            data = (root / path).read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            if f"{digest}  {path}" not in approved:
                raise ValueError(f"Unapproved file: {path}")
            hashes[name] = digest
            (Path(folder) / name).write_bytes(data)
        config = tomllib.loads((Path(folder) / FILES[1]).read_text())
        if config != {"schema_version": 1, "grocerybot": {
                "command": ["python3", "-u", "town_ai.py"]}}:
            raise ValueError("Unexpected bot configuration")
        start = dict(type="match_start", you=0, rules={"allowance_kmh": 40},
                     ticks=600, tick_seconds=60, home=0,
                     map=dict(nodes=[[0, 0, 0]], edges=[]),
                     shop=dict(grid=dict(width=5, height=5, walls=[]),
                               spawn=[1, 1], items=[], bays=[]))
        states = [dict(type="state", tick=i, orders=[], trucks=[], bots=[])
                  for i in range(2)]
        payload = "".join(json.dumps(m) + "\n" for m in [start, *states])
        before = time.perf_counter_ns()
        result = subprocess.run([sys.executable, "-I", "-u", FILES[0]],
                                cwd=folder, env={"PATH": os.defpath},
                                input=payload, text=True, capture_output=True,
                                timeout=5, check=True)
        elapsed = time.perf_counter_ns() - before
        if result.stderr or len(result.stdout.splitlines()) != len(states):
            raise ValueError("Diagnostics or unexpected reply count: " + result.stderr[:400])
        for i, line in enumerate(result.stdout.splitlines()):
            reply = json.loads(line)
            if reply != {"tick": i, "actions": []} or type(reply["tick"]) is not int:
                raise ValueError("Unexpected response to empty synthetic state")
    return dict(local_smoke="passed", synthetic_ticks=len(states),
                process_ns=elapsed, sha256=hashes, live_verified=False)


if __name__ == "__main__":
    print(json.dumps(check()))
