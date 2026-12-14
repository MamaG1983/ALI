"""Paired comparison of a candidate bot against a base bot in full lobbies.

For every (town, seed) it plays one lobby with only base bots and one where the candidate
takes seat seed % N. The candidate's score is compared with the base bot's score in the
same seat of the same match, which removes the large seat and town effects.

usage:
  python3 compare.py --base ../grocerybot_v2_town/town_ai.py --cand my_bot.py \
      [--cand-env TA_X=1,TA_Y=2] [--seats 9] [--seeds 601,602] [--towns bergen,oslo] [--jobs 4]
"""
import argparse
import hashlib
import json
import os
import statistics as st
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
RANKED_TOWNS = "bergen,bodo,oslo,tromso,trondheim"  # Grimstad and Molde do not fit 9 shops


CACHE = os.environ.get("LOBBY_CACHE", os.path.join(HERE, ".cache"))


def cached_lobby(town, seed, seats):
    """Lobbies are deterministic: reuse a result if the same bot files played the same match."""
    h = hashlib.sha256(json.dumps([town, seed, seats]).encode())
    for path in sorted({s.split("=", 1)[1].split(":", 1)[0] for s in seats}):
        h.update(open(path, "rb").read())
    path = os.path.join(CACHE, h.hexdigest()[:24] + ".json")
    if os.path.exists(path):
        return json.load(open(path))
    result = lobby(town, seed, seats)
    if "error" not in result:
        os.makedirs(CACHE, exist_ok=True)
        json.dump(result, open(path, "w"))
    return result


def lobby(town, seed, seats):
    out = subprocess.run([sys.executable, os.path.join(HERE, "lobby.py"), town, str(seed), *seats],
                         capture_output=True, text=True)
    if out.returncode:
        return {"error": out.stderr.strip().splitlines()[-1] if out.stderr else "failed", "town": town, "seed": seed}
    return json.loads(out.stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--cand", required=True)
    ap.add_argument("--cand-env", default="")
    ap.add_argument("--seats", type=int, default=9)
    ap.add_argument("--seeds", default="601,602")
    ap.add_argument("--towns", default=RANKED_TOWNS)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    cand = f"cand={a.cand}" + (f":{a.cand_env}" if a.cand_env else "")
    jobs = []
    for town in a.towns.split(","):
        for seed in map(int, a.seeds.split(",")):
            k = seed % a.seats
            base = [f"b{i}={a.base}" for i in range(a.seats)]
            mixed = [cand if i == k else s for i, s in enumerate(base)]
            jobs.append((town, seed, k, base, mixed))
    with ThreadPoolExecutor(a.jobs) as pool:
        futures = [(j, pool.submit(cached_lobby, j[0], j[1], j[3]), pool.submit(cached_lobby, j[0], j[1], j[4])) for j in jobs]
        diffs = []
        for (town, seed, k, _, _), fb, fc in futures:
            b, c = fb.result(), fc.result()
            if "error" in b or "error" in c:
                print(f"{town} {seed}: skipped ({b.get('error') or c.get('error')})")
                continue
            bs, cs = b["seats"][k], c["seats"][k]
            diffs.append(cs["score"] - bs["score"])
            print(f"{town:10} {seed}  seat {k}: base {bs['score']:6} ({bs['delivered']} del, {bs['contested_lost']} lost)"
                  f"  cand {cs['score']:6} ({cs['delivered']} del, {cs['contested_lost']} lost, {cs['crashes']} crashes,"
                  f" {cs['slowest_ms']} ms)  {diffs[-1]:+d}", flush=True)
    if len(diffs) > 1:
        se = st.stdev(diffs) / len(diffs) ** 0.5
        print(f"\ncandidate - base: {st.mean(diffs):+.0f} ± {se:.0f} over {len(diffs)} lobbies, "
              f"better in {sum(d > 0 for d in diffs)}")


if __name__ == "__main__":
    main()
