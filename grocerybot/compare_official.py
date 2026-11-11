"""Compare local games with the separately installed official engine.

Run: /path/to/official-venv/bin/python compare_official.py output.json
Uses GameSession in-process; CLI subprocess transport is tested separately.
Pass --start-seed and --seeds for a fresh, reproducible validation set.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

from game.session import GameSession
from game.version import RULESET_ID


STORES = ("easy", "medium", "hard", "expert", "nightmare")
SEED_PAIRS = [(991, 1991)] + [(1000 + i, 2000 + i) for i in range(1, 10)]
ROOT = Path(__file__).resolve().parent


def load_bot(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=Path("official-comparison.json"))
    parser.add_argument("--bots", nargs="+", type=Path,
                        default=[ROOT / "bot_v41.py", ROOT / "bot.py"])
    parser.add_argument("--stores", nargs="+", choices=STORES, default=STORES)
    parser.add_argument("--start-seed", type=int)
    parser.add_argument("--seeds", type=int, default=10)
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("--seeds must be positive")
    if args.start_seed is None and args.seeds != 10:
        parser.error("--seeds requires --start-seed")
    if len({p.stem for p in args.bots}) != len(args.bots):
        parser.error("Bot files must have distinct names")
    pairs = (SEED_PAIRS if args.start_seed is None else
             [(i, i + 1000) for i in range(args.start_seed, args.start_seed + args.seeds)])
    modules = [load_bot(p.resolve()) for p in args.bots]
    sources = {m.__name__: hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
               for m in modules}
    rows = []
    for store in args.stores:
        for seed, (map_seed, order_seed) in enumerate(pairs):
            scores, metrics = {}, {}
            for module in modules:
                module.STATS.update(errors=0, not_ok=0, slowest=0.0)
                session = GameSession(store, map_seed, order_seed)
                last_score_round = 0
                started = time.monotonic()
                for rnd in range(session.engine.max_rounds):
                    state = json.loads(json.dumps(session.observe()))
                    old_score = session.engine.score
                    session.advance({"round": rnd, "actions": module.safe_actions(state)})
                    if session.engine.score != old_score:
                        last_score_round = rnd + 1
                if module.STATS["errors"]:
                    raise RuntimeError(f"Bot errors: {module.__name__}/{store}/{seed}")
                scores[module.__name__] = session.engine.score
                metrics[module.__name__] = {
                    "errors": module.STATS["errors"],
                    "decision_ms_max": module.STATS["slowest"] * 1000,
                    "elapsed_s": time.monotonic() - started,
                    "final_score_stagnation_rounds": session.engine.max_rounds - last_score_round,
                }
            rows.append({"store": store, "seed": seed, "map_seed": map_seed,
                         "order_seed": order_seed, "scores": scores, "metrics": metrics})
        selected = [r for r in rows if r["store"] == store]
        means = {m.__name__: sum(r["scores"][m.__name__] for r in selected) / len(selected)
                 for m in modules}
        print(store, means, flush=True)
    for module in modules:
        if hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest() != sources[module.__name__]:
            raise RuntimeError("Bot source changed during comparison")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({
        "ruleset": RULESET_ID, "source_sha256": sources, "seed_pairs": pairs,
        "transport": "in-process GameSession; not CLI subprocess or ranked play",
        "cases": rows,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
