"""Offline contract test. Compare all replies with and without instrumentation."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import shutil
from test_v3 import policy, state

start = dict(policy().start, type="match_start")
payload = "".join(json.dumps(m) + "\n" for m in
                  [start] + [state(i) for i in range(600)])
for source in ["grocerybot_v2_town", "experiments/v3"]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copy(Path(source)/"town_ai.py", root/"strategy.py")
        shutil.copy("experiments/v3/measure.py", root/"town_ai.py")
        def run(name):
            p = subprocess.run([sys.executable, "-u", name], cwd=root, text=True,
                               input=payload, capture_output=True, check=True, timeout=30)
            if "Traceback" in p.stderr:
                raise ValueError(p.stderr[:500])
            replies = list(map(json.loads, p.stdout.splitlines()))
            if len(replies) != 600 or not all(isinstance(r, dict) and r.get("tick") == i
                    and isinstance(r.get("actions"), list) for i,r in enumerate(replies)):
                raise ValueError("Invalid reply")
            return replies
        if run("strategy.py") != run("town_ai.py"):
            raise ValueError("Instrumentation changed actions")
        m = json.loads((root/"metrics.json").read_text())
        if len(m["ns"]) != 600 or not m["actions"]:
            raise ValueError("Incomplete measurements")
        print(source, "600 matching replies", m["actions"], "actions")
