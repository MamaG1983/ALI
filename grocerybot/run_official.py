"""Run official CLI suites for frozen v4.0, v4.1 and a no-endgame ablation.

Requires the official grocerybot CLI. Benchmarks are local and need no login.
The bot sources are fingerprinted before/after, and every CLI JSON report is kept.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def fingerprints(root):
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in ("bot_v40.py", "bot.py", "bot_v41_no_endgame.py")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", default="grocerybot")
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    sources = fingerprints(root)
    env = dict(os.environ, GROCERYBOT_DATA_DIR=str(output / "cli-data"),
               GROCERYBOT_CONFIG_DIR=str(output / "cli-config"))
    commands = []
    for suite in ("smoke-v1", "evaluation-v1"):
        baseline = "ali-v40-" + suite
        for label, filename in (("v40", "bot_v40.py"), ("v41", "bot.py"),
                                ("v41-no-endgame", "bot_v41_no_endgame.py")):
            assert fingerprints(root) == sources, "Bot sources changed during comparison"
            command = [args.cli, "--json", "benchmark", "--suite", suite]
            command += ["--save", baseline] if label == "v40" else ["--compare", baseline]
            command += ["--", args.python, "-u", str(root / filename)]
            print(f"Starting {suite} / {label}", flush=True)
            result = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True)
            (output / f"{suite}-{label}.json").write_text(result.stdout)
            if result.stderr:
                (output / f"{suite}-{label}.stderr.txt").write_text(result.stderr)
            commands.append({"suite": suite, "variant": label, "command": command,
                             "exit_code": result.returncode})
            (output / "run-metadata.json").write_text(json.dumps({
                "source_sha256": sources, "commands": commands}, indent=2) + "\n")
            if result.returncode:
                raise SystemExit(f"CLI failed for {suite}/{label}: exit {result.returncode}; inspect saved stderr")
            report = json.loads(result.stdout)["data"]
            assert all(not c["failure"] for c in report["cases"])
            print(json.dumps({"suite": suite, "variant": label, "stores": report["stores"]}), flush=True)
    assert fingerprints(root) == sources


if __name__ == "__main__":
    main()
