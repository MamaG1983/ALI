"""Paired offline comparisons. Synthetic engines; never calls online services.

python3 benchmark.py --start 0 --seeds 20 --output results/development.json
"""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import statistics
import time


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int((len(ordered) - 1) * fraction))]


def measure(module, engine, store, seed, null_countdown):
    for name in ("STATIC_CACHE", "LAST_POS", "LAST_ACT", "STUCK_COUNT",
                 "PREV_TARGET", "PREV_COMMIT", "TABU"):
        getattr(module, name).clear()
    module.STATS.update(errors=0, not_ok=0, slowest=0.0)
    times = []
    original = module.safe_actions

    def timed(state):
        start = time.perf_counter()
        result = original(state)
        times.append(time.perf_counter() - start)
        return result

    module.safe_actions = timed
    try:
        score, _, errors = engine.run(module, store, seed, null_countdown)
    finally:
        module.safe_actions = original
    return {"score": score, "errors": errors,
            "decision_ms_median": 1000 * statistics.median(times),
            "decision_ms_p95": 1000 * percentile(times, 0.95),
            "decision_ms_max": 1000 * max(times)}


def compare(old, new, engines, stores, start, seeds, null_countdown):
    rows = []
    for engine_name in engines:
        engine = importlib.import_module(engine_name)
        for store in stores:
            games = []
            for seed in range(start, start + seeds):
                pair = {"seed": seed}
                for label, module in (("old", old), ("new", new)):
                    pair[label] = measure(module, engine, store, seed, null_countdown)
                games.append(pair)
            deltas = [g["new"]["score"] - g["old"]["score"] for g in games]
            row = {"engine": engine_name, "store": store, "games": games,
                   "old_mean": statistics.mean(g["old"]["score"] for g in games),
                   "new_mean": statistics.mean(g["new"]["score"] for g in games),
                   "mean_delta": statistics.mean(deltas),
                   "wins": sum(d > 0 for d in deltas),
                   "ties": sum(d == 0 for d in deltas),
                   "losses": sum(d < 0 for d in deltas)}
            rows.append(row)
            print(f"{engine_name} {store}: {row['old_mean']:.1f} -> {row['new_mean']:.1f} "
                  f"W/T/L={row['wins']}/{row['ties']}/{row['losses']}", flush=True)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old", default="bot_v40")
    parser.add_argument("--new", default="bot")
    parser.add_argument("--engines", nargs="+", default=["minisim", "minisim_protocol"])
    parser.add_argument("--stores", nargs="+", default=["easy", "medium", "hard", "expert", "nightmare"])
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--null-countdown", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("--seeds must be positive")
    sources = {name: hashlib.sha256(Path(importlib.import_module(name).__file__).read_bytes()).hexdigest()
               for name in [args.old, args.new] + args.engines}
    rows = compare(importlib.import_module(args.old), importlib.import_module(args.new),
                   args.engines, args.stores, args.start, args.seeds, args.null_countdown)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"start_seed": args.start, "seeds": args.seeds,
        "null_countdown": args.null_countdown, "old": args.old, "new": args.new,
        "source_sha256": sources,
        "warning": "Synthetic offline simulations, not official engine or ranked results.",
        "results": rows}, indent=2) + "\n")


if __name__ == "__main__":
    main()
