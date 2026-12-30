"""Best case for holding a loaded truck so its deliveries land in rush hour (+20 %).

  python3 rush_wait.py VARIANT RUN_OUTPUT.jsonl [...]     output of next_trip/run.py

Every trip we drove is moved 0-30 ticks later, with hindsight, and keeps its best delay. Rush hour's slower
roads and later deadlines are ignored, so the real gain is smaller. Rush hours: 07-09 and 15-17 in all towns.
"""
import json, statistics as T, sys


def rush(tick):
    clock = 6 + 17 * tick / 600
    return 7 <= clock < 9 or 15 <= clock < 17


runs = [r for f in sys.argv[2:] for r in map(json.loads, open(f)) if r["cand"] == sys.argv[1]]
for price in (0, 3.5, 7, 10):          # points one truck tick is worth; the bot uses 7
    gains = []
    for r in runs:
        done = {o["id"]: o for o in r["orders"]["you"] if o["status"] == "delivered"}
        total = 0
        for trip in r["trips"]:
            stops = [done[i] for i in trip[5] if i in done] if trip[0] == "you" else []
            bonus = lambda d: sum(int((o["points"] - o["bonus"]) * .2) for o in stops if rush(o["got"] + d))
            total += max(bonus(d) - bonus(0) - price * d for d in range(31))
        gains.append(total)
    print(f"price {price:4}: {T.mean(gains):+.0f} per match, SE {T.stdev(gains) / len(gains) ** .5:.0f}, {len(gains)} matches")
