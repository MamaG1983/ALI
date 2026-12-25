"""Fast screening: all variants play in the same match, and rotate through every seat.

  ENGINE=<unpacked grocerybot.pyz> PYTHONHASHSEED=0 python3 rotate.py OUT.jsonl SEEDS TOWNS V1,V2,V3     play
  python3 rotate.py OUT.jsonl V1,V2,V3                                                                   show

9 seats. With K variants, one block (town, seed) is K matches, and every variant sits once in every seat. The result
is strength against each other, not points in a ranked lobby: use it to pick candidates, then run the standard test.
"""
import json, os, statistics as T, sys
import run as W
M = W.M
_rivals = W.rivals


def seats(names, k):
    return [names[(i + k) % len(names)] for i in range(9)]


def rivals(cfg, town):
    if not cfg.startswith("rot|"):
        return _rivals(cfg, town)
    _, names, k = cfg.split("|")
    return seats(names.split(","), int(k))[1:]


M.rivals = rivals


def show(out, names):
    B = {}
    for r in map(json.loads, open(out)):
        _, n, k = r["cfg"].split("|")
        if n == ",".join(names):
            B.setdefault((r["town"], r["seed"]), {})[int(k)] = r
    B = {b: list(m.values()) for b, m in B.items() if len(m) == len(names)}
    def mean(ms, v, f):
        return T.mean(f(r, p) for r in ms for p, n in r["bots"].items() if n == v)
    F = dict(score=lambda r, p: r["scores"][p], place=lambda r, p: 1 + sum(x > r["scores"][p] for x in r["scores"].values()),
             deliv=lambda r, p: sum(o["status"] == "delivered" for o in r["orders"][p]), undel=lambda r, p: sum(o["status"] != "delivered" for o in r["orders"][p]),
             trips=lambda r, p: sum(t[0] == p and bool(t[5]) for t in r["trips"]), dock=lambda r, p: T.mean([t[4] - t[2] for t in r["trips"] if t[0] == p and t[5]]))
    print(len(B), "blocks x", len(names), "matches")
    for v in names:
        d = [mean(ms, v, F["score"]) - mean(ms, names[0], F["score"]) for ms in B.values()]
        se = T.stdev(d) / len(d) ** .5 if len(d) > 1 else 0
        print(f"{v:30} {T.mean(d):+6.0f} SE {se:4.0f} better {sum(x > 0 for x in d):2}/{len(d)} worst {min(d):+6.0f} |", " ".join(f"{k} {T.mean(mean(ms, v, f) for ms in B.values()):.1f}" for k, f in F.items()))


if __name__ == "__main__":
    if len(sys.argv) == 3:
        show(sys.argv[1], sys.argv[2].split(","))
        sys.exit()
    from multiprocessing import Pool
    out, seeds, towns, names = sys.argv[1:5]
    N = names.split(",")
    TW = "bergen bodo oslo tromso trondheim".split() if towns == "all" else towns.split(",")
    done = {(r["cfg"], r["town"], r["seed"]) for r in map(json.loads, open(out))} if os.path.exists(out) else set()
    jobs = [(seats(N, k)[0], f"rot|{names}|{k}", t, int(s)) for s in seeds.split(",") for t in TW for k in range(len(N))]
    with Pool(int(os.environ.get("JOBS", 4))) as pool, open(out, "a") as f:
        for r in pool.imap_unordered(M.play, [j for j in jobs if (j[1], j[2], j[3]) not in done], chunksize=1):
            f.write(json.dumps(r) + "\n"); f.flush()
            print(r["cfg"][-1], r["town"], r["seed"], flush=True)
    show(out, N)
