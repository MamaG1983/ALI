"""Run from repo root with a verified local pyz and one town."""
import json
import pathlib
import shutil
import subprocess
import sys
from statistics import mean

Path = pathlib.Path
subprocess.run([sys.executable, "experiments/v3/test_measure.py"], check=True)
cli = Path(sys.argv[1]).resolve()
town = sys.argv[2]
out = Path("results") / town
out.mkdir(parents=True, exist_ok=False)
rows = []
for seed in range(101, 111):
    pair = {}
    for label, source in [("original", "grocerybot_v2_town"), ("v3", "experiments/v3")][::1 if seed%2 else -1]:
        folder = out / f"{seed}-{label}"
        folder.mkdir()
        shutil.copy(Path(source)/"town_ai.py", folder/"strategy.py")
        shutil.copy(Path(source)/"grocerybot.toml", folder)
        shutil.copy("experiments/v3/measure.py", folder/"town_ai.py")
        cmd = [sys.executable, str(cli), "benchmark", "--town", town,
               "--seeds", str(seed), "--baseline", "none", "--json"]
        (folder/"command.json").write_text(json.dumps(cmd))
        with (folder/"raw.json").open("w") as stdout, (folder/"log.txt").open("w") as stderr:
            subprocess.run(cmd, cwd=folder, stdout=stdout, stderr=stderr, check=True, timeout=900)
        if "Invalid bot output" in (folder/"log.txt").read_text():
            raise ValueError("Invalid bot output")
        r, = json.loads((folder/"raw.json").read_text())["rows"]
        if "seed" in r and int(r["seed"]) != seed:
            raise ValueError("Wrong seed")
        metrics = json.loads((folder/"metrics.json").read_text())
        ns = sorted(metrics.pop("ns"))
        if len(ns) != 600 or r["missedTicks"] != 0:
            raise ValueError("Missing ticks")
        pair[label] = dict(score=r["score"], delivered=r["delivered"], onTime=r["onTime"],
                           missedTicks=r["missedTicks"], p50_ms=ns[299]/1e6,
                           p95_ms=ns[569]/1e6, **metrics)
    rows.append(pair)
    print("PAIR", town, seed, json.dumps(pair), flush=True)
    (out/"pairs.json").write_text(json.dumps(rows))
print("SUMMARY", town, json.dumps({label:{key:mean(p[label][key] for p in rows)
    for key in rows[0][label]} for label in rows[0]}))
