#!/usr/bin/env python3
"""Krav 4 for lastekandidaten: v6 i alle rivalplassene. Bruker next_trip/run.py uendret. Spiller aldri på nett.

  v6.py plan               låser hasher, krav og fire nye tilfeldige seeds (én gang)
  V6=<ai.py> v6.py kjor    spiller kampene uten å vise poeng, kan startes igjen
  v6.py rapport            skriver V6.md når alle kampene er spilt

En kamp der en bot feiler, lagres som ugyldig med feilen. Den spilles ikke på nytt, og paret teller ikke.
"""
import hashlib, json, os, secrets, statistics, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
HERE = Path(__file__).resolve().parent
LAB, ROOT = HERE.parent, HERE.parents[1]
PLAN, OUT = HERE / "v6_plan.json", HERE / "v6_kamper.jsonl"
CAND, RANKED = LAB / "loading_ceiling/town_ai.py", ROOT / "grocerybot_v2_town/town_ai.py"
TOWNS = "bergen bodo grimstad molde oslo tromso trondheim".split()
V6_SHA = "787eaab2156ef4ccfa7931652e8c3d64712ae9dfd8b1135b0c8d9ebd87d44413"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)


def engine():
    sys.path.insert(0, str(LAB / "bekreft"))
    import bekreft
    return bekreft.engine()


def hashes():
    _, eng, maps = engine()
    return dict(kandidat=sha(CAND), ranked=sha(RANKED), v6=V6_SHA, klient=eng, kart=maps, testkode=sha(__file__),
                run=sha(LAB / "next_trip/run.py"), measure=sha(LAB / "order_value/measure.py"))


def plan():
    if PLAN.exists():
        sys.exit("Planen finnes og endres ikke.")
    seeds = sorted(secrets.SystemRandom().sample(range(100_000, 1_000_000), 4))
    PLAN.write_text(json.dumps(dict(laast=datetime.now(timezone.utc).isoformat(timespec="seconds"), seeds=seeds, byer=TOWNS, par=28,
        krav="snittet av kandidat minus dagens ranked-bot er ikke under 0, uansett standardfeil; par der v6 eller en bot feiler er ugyldige; minst 28 gyldige par, ellers er kravet ikke målt",
        lobby="f:osk: v6 i alle rivalplassene, 9 spillere (5 i Grimstad og Molde), GB_DETERMINISTIC=1, PYTHONHASHSEED=0",
        sha256=hashes()), indent=2, ensure_ascii=False) + "\n")


def locked():
    p, rel = json.loads(PLAN.read_text()), str(PLAN.relative_to(ROOT))
    log = git("log", "--format=%H", "--", rel).stdout.split()
    if len(log) != 1 or git("diff", "--quiet", "HEAD", "--", rel).returncode or not git("branch", "-r", "--contains", log[0]).stdout.strip():
        sys.exit("Planen må være committet én gang, uendret og pushet.")
    if p["sha256"] != hashes():
        sys.exit("Noe er endret siden planen ble låst.")
    return p


def one(job):
    import run
    try:
        r = run.M.play(job)
    except Exception as exc:
        return dict(cand=job[0], town=job[2], seed=job[3], feil=repr(exc))
    o = r["orders"]["you"]
    return dict(cand=r["cand"], town=r["town"], seed=r["seed"], score=r["score"], rank=r["rank"], scores=r["scores"], bots=r["bots"],
                delivered=sum(x["status"] == "delivered" for x in o), on_time=sum(x["status"] == "delivered" and not x["late"] for x in o),
                undelivered=sum(x["status"] == "undelivered" for x in o), trips=sum(t[0] == "you" for t in r["trips"]))


def rows():
    return {(r["town"], r["seed"], r["cand"]): r for r in map(json.loads, OUT.read_text().splitlines())} if OUT.exists() else {}


def kjor():
    p = locked()
    v6 = Path(os.environ["V6"]).resolve()
    if v6.is_relative_to(ROOT) or sha(v6) != V6_SHA:
        sys.exit("v6 må ligge utenfor repoet og ha riktig sha256.")
    if any(k.startswith("GB_") for k in os.environ if k != "GB_DETERMINISTIC"):
        sys.exit("GB_-variabler endrer v6. Fjern dem.")
    env = dict(PYTHONHASHSEED="0", GB_DETERMINISTIC="1", ENGINE=str(engine()[0]), OSBOT=str(v6), OTHER=str(CAND))
    if any(os.environ.get(k) != v for k, v in env.items()):
        os.environ.update(env)
        os.execv(sys.executable, [sys.executable, "-u", *sys.argv])
    sys.path.insert(0, str(LAB / "next_trip"))
    from multiprocessing import Pool
    todo = [(c, "f:osk", t, s) for s in p["seeds"] for t in p["byer"] for c in ("base", "T") if (t, s, c) not in rows()]
    with Pool(os.cpu_count(), maxtasksperchild=4) as pool, open(OUT, "a") as f:
        for i, r in enumerate(pool.imap_unordered(one, todo, chunksize=1), 57 - len(todo)):
            f.write(json.dumps(r) + "\n"); f.flush()
            print(f"{i} av 56" + (" UGYLDIG" if "feil" in r else ""), flush=True)
    rapport()


def rapport():
    p, R = json.loads(PLAN.read_text()), rows()
    if len(R) < 56:
        sys.exit("Ikke alle kampene er spilt.")
    allp = [(R[t, s, "base"], R[t, s, "T"]) for s in p["seeds"] for t in p["byer"]]
    ps = [x for x in allp if not any("feil" in r for r in x)]
    d = [b["score"] - a["score"] for a, b in ps]
    m, se = statistics.mean(d), statistics.stdev(d) / len(d) ** .5
    dom = "ikke målt (for få gyldige par)" if len(ps) < 28 else "bestått" if m >= 0 else "STRØKET"
    mean = lambda i, k: statistics.mean(x[i][k] for x in ps)
    tide = lambda i: 100 * sum(x[i]["on_time"] for x in ps) / sum(x[i]["delivered"] + x[i]["undelivered"] for x in ps)
    riv = statistics.mean(v for x in ps for r in x for k, v in r["scores"].items() if k != "you")
    L = ["# Krav 4: v6 i alle rivalplassene", "", f"**{dom}**: {m:+.0f} ± {se:.0f} over {len(ps)} gyldige par, bedre i {sum(x > 0 for x in d)}. Ugyldige par: {28 - len(ps)}.", "",
         "| | Dagens bot | Kandidaten |", "|---|---:|---:|"]
    L += [f"| {n} | {mean(0, k):.1f} | {mean(1, k):.1f} |" for n, k in (("Poeng", "score"), ("Plass", "rank"), ("Turer", "trips"), ("Levert", "delivered"), ("Uleverte ved slutt", "undelivered"))]
    L += [f"| Levert i tide, andel av alle ordrer tatt | {tide(0):.1f} % | {tide(1):.1f} % |", "", f"Snittpoeng for v6: {riv:.0f}.", "", "| By | Par | Diff |", "|---|---:|---:|"]
    for t in p["byer"]:
        q = [b["score"] - a["score"] for a, b in ps if a["town"] == t]
        L.append(f"| {t} | {len(q)} | {statistics.mean(q):+.0f} |" if q else f"| {t} | 0 | – |")
    big = [b["score"] - a["score"] for a, b in ps if a["town"] not in ("grimstad", "molde")]
    L += ["", f"9 spillere (fem byer): {statistics.mean(big):+.0f} ± {statistics.stdev(big) / len(big) ** .5:.0f} over {len(big)} par.", ""]
    (HERE / "V6.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    {"plan": plan, "kjor": kjor, "rapport": rapport}[sys.argv[1]]()
