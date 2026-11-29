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
"""Compare 50 paired local games with the separately installed official engine.

Run: /path/to/official-venv/bin/python compare_official.py output.json
Uses GameSession in-process; CLI subprocess transport is tested separately.
"""
import hashlib
import json
from pathlib import Path
import sys

from game.session import GameSession
from game.version import RULESET_ID

import bot
import bot_v41


STORES = ("easy", "medium", "hard", "expert", "nightmare")
SEED_PAIRS = [(991, 1991)] + [(1000 + i, 2000 + i) for i in range(1, 10)]


def main():
    output = Path(sys.argv[1] if len(sys.argv) > 1 else "official-comparison.json")
    modules = (bot_v41, bot)
    sources = {m.__name__: hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
               for m in modules}
    rows = []
    for store in STORES:
        for seed, (map_seed, order_seed) in enumerate(SEED_PAIRS):
            scores = {}
            for module in modules:
                module.STATS.update(errors=0, not_ok=0, slowest=0.0)
                session = GameSession(store, map_seed, order_seed)
                for rnd in range(session.engine.max_rounds):
                    state = json.loads(json.dumps(session.observe()))
                    session.advance({"round": rnd, "actions": module.safe_actions(state)})
                if module.STATS["errors"]:
                    raise RuntimeError(f"Bot errors: {module.__name__}/{store}/{seed}")
                scores[module.__name__] = session.engine.score
            rows.append({"store": store, "seed": seed, "scores": scores})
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
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({
        "ruleset": RULESET_ID, "source_sha256": sources, "seed_pairs": SEED_PAIRS,
        "transport": "in-process GameSession; not CLI subprocess or ranked play",
        "cases": rows,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
