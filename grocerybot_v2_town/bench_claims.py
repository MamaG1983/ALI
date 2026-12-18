"""Offline matched multiplayer benchmark using the checksum-verified player client.

Run baseline and candidate with the same seed/town/player count. Rivals always
use the frozen baseline file; no API key, network connection or ranked slot is
needed. Download a town map first using the official local practice command.
"""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import sys
import time


def load_policy(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Policy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', required=True, help='Path to verified grocerybot.pyz')
    parser.add_argument('--baseline', required=True, type=Path, help='Frozen original town_ai.py')
    parser.add_argument('--candidate', type=Path, default=Path(__file__).with_name('town_ai.py'))
    parser.add_argument('--mode', choices=['baseline', 'candidate'], required=True)
    parser.add_argument('--town', default='molde')
    parser.add_argument('--seed', type=int, default=101)
    parser.add_argument('--players', type=int, default=5)
    parser.add_argument('--ticks', type=int, default=600)
    parser.add_argument('--limit', type=int, default=None, help='Optional early cutoff; not a full game')
    parser.add_argument('--risk-weight', type=float)
    parser.add_argument('--risk-cap', type=float)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(args.client).resolve()))
    from engine.simulation import create_match, match_start, observe, step
    from engine import towns
    towns.CACHE_DIR = Path.home() / '.cache' / 'grocerybot' / 'towns'
    if not towns.map_available(args.town):
        parser.error(f'Town {args.town} is not cached; download with official local practice first.')
    base = load_policy(args.baseline, 'bench_baseline')
    candidate = load_policy(args.candidate, 'bench_candidate') if args.mode == 'candidate' else base
    pids = ['mamag'] + [f'rival{i}' for i in range(1, args.players)]
    s = create_match(seed=args.seed, players=[{'id': p, 'name': p} for p in pids],
                     difficulty='medium', ticks=args.ticks, town=args.town)
    policies = {p: (candidate if p == 'mamag' else base)(match_start(s, p)) for p in pids}
    if args.mode == 'candidate':
        if args.risk_weight is not None:
            policies['mamag'].claim_risk_weight = args.risk_weight
        if args.risk_cap is not None:
            policies['mamag'].claim_risk_cap = args.risk_cap
    rejects = Counter()
    attempted = 0
    timing = []
    start = time.monotonic()
    while not s['finished'] and (args.limit is None or s['tick'] < args.limit):
        batches = {}
        for p in pids:
            obs = observe(s, p, copy=False)
            before = time.monotonic()
            batches[p] = policies[p].act(obs)
            if p == 'mamag':
                timing.append(time.monotonic() - before)
                attempted += sum(a.get('type') == 'claim' for a in batches[p]['actions'])
        s = step(s, batches)
        rejects.update(x['reason'] for x in s['rejected']['mamag'])
        if s['tick'] % 60 == 0:
            p = s['players']['mamag']
            print(f"{args.mode} {s['tick']}/{args.ticks}: {p['score']} pts, {p['delivered']} delivered; "
                  f"{time.monotonic()-start:.1f}s", file=sys.stderr, flush=True)
    p = s['players']['mamag']
    print(json.dumps({'mode': args.mode, 'town': args.town, 'seed': args.seed,
                      'ticks': s['tick'], 'full_match': s['finished'], 'players': args.players,
                      'score': p['score'], 'delivered': p['delivered'], 'on_time': p['on_time'],
                      'attempted_claims': attempted, 'rejections': dict(rejects),
                      'max_policy_ms': round(max(timing, default=0)*1000, 1),
                      'p95_policy_ms': round(sorted(timing)[min(len(timing)-1, int(len(timing)*.95))]*1000, 1) if timing else None,
                      'scores': {k: v['score'] for k, v in s['players'].items()}}))


if __name__ == '__main__':
    main()
