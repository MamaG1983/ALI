#!/usr/bin/env python3
"""Bekreftelsestesten i CLAUDE.md (krav 1-3) for en kandidat til ranked-boten.

  bekreft.py plan NAVN KANDIDAT.py [--kontroll] [--uten-omvendt "grunn"]   låser kandidat, krav og nye seeds
  bekreft.py kjor NAVN        spiller kampene (kan avbrytes og startes igjen), og skriver rapporten til slutt
  bekreft.py status NAVN      antall spilte kamper, aldri poeng
  bekreft.py rapport NAVN     skriver RESULTAT.md når alle kampene er spilt

Planen må være committet og pushet før `kjor` vil spille. Krav 3 spilles bare når krav 1 og 2 er bestått.
Krav 4 (v6) måles bare av kontrolløkta og er ikke med her. Spiller aldri på nett.
"""
import argparse, collections, fcntl, gc, hashlib, json, os, re, statistics, subprocess, sys, types, urllib.request, zipfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RANKED = ROOT / "grocerybot_v2_town" / "town_ai.py"
CACHE = Path(os.environ.get("BEKREFT_CACHE", Path.home() / ".cache" / "grocerybot-bekreft"))
BIG = ["bergen", "bodo", "oslo", "tromso", "trondheim"]
SMALL = ["grimstad", "molde"]           # fem butikkplasser
ALL = sorted(BIG + SMALL)
# Lobby -> (krav, byer, antall seeds). Hvert krav får minst 28 par.
LOBBIES = {"kopier9": (1, BIG, 6), "kopier5": (1, ALL, 4), "blandet": (2, ALL, 4), "omvendt": (3, ALL, 4)}
MIXED = ["base", "base", "lam6", "ref", "lam8.5", "lam3+gain-40", "lam3+gain-40"]
MIXED_SMALL = ["base", "lam6", "ref", "lam3+gain-40"]
LABEL = {"kopier9": "Kopier, 9 spillere", "kopier5": "Kopier, 5 spillere", "blandet": "Blandet liga", "omvendt": "Omvendt test"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)


# ---------- motoren ----------

def fetch(url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120) as r:
        tmp.write_bytes(r.read())
    tmp.replace(dest)


def engine():
    """Samme klient som ranked-workflowen, pakket ut utenfor repoet. Gir (sti, sha, kart-sha)."""
    want = re.search(r"\bsha=([0-9a-f]{64})", (ROOT / ".github/workflows/grocerybot-ranked.yml").read_text()).group(1)
    pyz, x = CACHE / want / "grocerybot.pyz", CACHE / want / "x"
    if not pyz.exists():
        fetch(f"https://grocerybot.no/grocerybot.pyz?sha256={want}", pyz)
    if sha(pyz) != want:
        pyz.unlink()
        sys.exit("Klienten har feil sha256. Kjør igjen; skjer det på nytt, er klienten endret.")
    if not (x / "engine").exists():
        zipfile.ZipFile(pyz).extractall(x)
    maps = {}
    for t in ALL:
        p = x / "public/data/towns" / t / "map.json"
        if not p.exists():
            fetch(f"https://grocerybot.no/data/towns/{t}/map.json", p)
        maps[t] = sha(p)
    return x, want, maps


# ---------- én kamp ----------

def variant(src, name):
    for part in name.split("+"):
        if part == "base":
            continue
        kind, x = re.fullmatch(r"(lam|gain)(-?[\d.]+)", part).groups()
        a = {"lam": "self.lam = 7.0 ", "gain": "self.min_gain = 0.0"}[kind]
        if src.count(a) != 1:
            raise SystemExit(f"Ranked-boten er endret: fant ikke «{a}» nøyaktig én gang, så rivalen {name} kan ikke lages.")
        src = src.replace(a, a.split("=")[0] + f"= {float(x)} ")
    return src


def rivals(lobby, town):
    n = 4 if lobby == "kopier5" or town in SMALL else 8
    if lobby == "blandet":
        return MIXED_SMALL if town in SMALL else MIXED
    return ["cand" if lobby == "omvendt" else "base"] * n


_trees = {}


def load(name, cand):
    """Veitrærne er dyre og like for alle bilene, så like bots deler dem. Kandidaten deler bare med seg selv."""
    m = types.ModuleType("bot")
    src = Path(cand).read_text() if name == "cand" else variant(RANKED.read_text(), name)
    exec(compile(src, name, "exec"), m.__dict__)
    who = "cand" if name == "cand" else "base"
    for f in ("tree", "_dijkstra"):
        if not hasattr(getattr(m, "Roads", None), f):
            continue
        def shared(self, *a, _f=getattr(m.Roads, f), _n=f, **kw):
            k = (who, _n, len(self.length), self.addr[0], self.addr[-1], a, tuple(sorted(kw.items())))
            if k not in _trees:
                _trees[k] = _f(self, *a, **kw)
            return _trees[k]
        setattr(m.Roads, f, shared)
    return m


def play(job):
    who, lobby, town, seed, cand = job
    from engine.bots import ReferenceBot
    from engine.simulation import create_match, match_start, observe, step
    seats = [("you", who)] + [(f"r{i}", n) for i, n in enumerate(rivals(lobby, town))]
    st = create_match(seed=seed, players=[{"id": p, "name": p} for p, _ in seats], difficulty="medium", town=town)
    bots = {}
    for p, n in seats:
        ms = match_start(st, p)
        if n == "ref":
            bots[p] = ReferenceBot(ms)
        else:
            bots[p] = load(n, cand).Policy(json.loads(json.dumps(ms)))
            bots[p].budget = 1e9        # ingen tidsgrense: samme seed gir alltid samme kamp
    gc.collect(); gc.freeze(); gc.disable()
    docked, dock = {}, []
    while not st["finished"]:
        slow, acts = None, {}
        for p, n in seats:
            if n == "ref":
                acts[p] = bots[p].actions(observe(st, p))
                continue
            o = observe(st, p, copy=False)
            edges = o["traffic"].pop("slow_edges")
            slow = json.loads(json.dumps(edges)) if slow is None else slow
            o = json.loads(json.dumps(o))
            o["traffic"]["slow_edges"] = slow
            acts[p] = {"tick": st["tick"], "actions": (bots[p].act(o) or {}).get("actions", [])}
        st = step(st, acts)
        for tr in st["players"]["you"]["trucks"]:
            k = tr["id"]
            if tr["status"] == "docked":
                docked.setdefault(k, st["tick"])
            elif k in docked:
                dock.append(st["tick"] - docked.pop(k))
    gc.enable(); gc.unfreeze()
    mine = [o for o in st["orders"].values() if o["by"] == "you"]
    done = [o for o in mine if o["status"] == "delivered"]
    score = {p: v["score"] for p, v in st["players"].items()}
    return dict(who=who, lobby=lobby, town=town, seed=seed, score=score["you"], rank=1 + sum(v > score["you"] for v in score.values()),
                delivered=len(done), on_time=sum(not o.get("late_seconds") for o in done),
                undelivered=sum(o["status"] == "undelivered" for o in mine), dock=round(statistics.mean(dock), 2) if dock else None)


# ---------- planen ----------

def folder(name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name):
        sys.exit("NAVN kan bare ha små bokstaver, tall, - og _.")
    return HERE / "planer" / name


def new_seeds():
    """Tilfeldige seeds fra 900 000 mulige, så ingen kan velge dem og de i praksis aldri er brukt før."""
    import secrets
    pool = secrets.SystemRandom().sample(range(100_000, 1_000_000), sum(n for _, _, n in LOBBIES.values()))
    out = {}
    for lobby, (_, _, n) in LOBBIES.items():
        out[lobby], pool = sorted(pool[:n]), pool[n:]
    return out


def make_plan(name, cand, control=False, skip=None):
    d, cand = folder(name), Path(cand).resolve()
    if d.exists():
        sys.exit(f"{d.relative_to(ROOT)} finnes. En låst plan endres ikke; en ny kandidat får nytt navn.")
    if not cand.is_relative_to(ROOT):
        sys.exit("Kandidaten må ligge i repoet, så den kan kontrolleres etterpå.")
    h = sha(cand)
    if h == sha(RANKED):
        sys.exit("Kandidaten er lik ranked-boten.")
    if git("show", f"HEAD:{cand.relative_to(ROOT)}").returncode:
        sys.exit("Commit kandidaten først.")
    if git("diff", "--quiet", "HEAD", "--", str(RANKED), str(cand)).returncode:
        sys.exit("Ranked-boten eller kandidaten har endringer som ikke er committet.")
    for p in sorted(HERE.glob("planer/*/plan.json")):
        old = json.loads(p.read_text())
        if old["kandidat_sha256"] == h and old["kontroll"] == control:
            sys.exit(f"Denne kandidaten har allerede planen «{p.parent.name}». Regelen er én kjøring; nye seeds til samme kandidat er juks.")
    _, eng, maps = engine()
    lobbies = {k: v for k, v in new_seeds().items() if not (skip and k == "omvendt")}
    plan = dict(navn=name, laast=datetime.now(timezone.utc).isoformat(timespec="seconds"), kontroll=control,
                kandidat=str(cand.relative_to(ROOT)), kandidat_sha256=h, ranked_sha256=sha(RANKED), klient_sha256=eng,
                kart_sha256=maps, testkode_sha256=sha(__file__), seeds=lobbies, uten_omvendt=skip,
                krav={"1": "kopier samlet: minst +300 og minst 2 SE, og ikke under 0 med 5 eller 9 spillere",
                      "2": "blandet liga: ikke under 0", "3": "omvendt test: ikke under 0"})
    d.mkdir(parents=True)
    (d / "plan.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n")
    return d / "plan.json"


def read_plan(name):
    p = folder(name) / "plan.json"
    if not p.exists():
        sys.exit(f"Fant ikke {p}. Lag den med: bekreft.py plan {name} KANDIDAT.py")
    return json.loads(p.read_text())


def check_locked(name, plan):
    """Planen skal ligge på GitHub uendret, og alt den låste skal være som da."""
    rel = str((folder(name) / "plan.json").relative_to(ROOT))
    log = git("log", "--format=%H", "--", rel).stdout.split()
    if not log or git("diff", "--quiet", "HEAD", "--", rel).returncode:
        sys.exit("Planen er ikke committet, eller er endret etterpå. Commit og push den før kampene spilles.")
    if len(log) > 1:
        sys.exit("Planen er endret etter at den ble låst. Bruk en ny kandidat og en ny plan.")
    if not git("branch", "-r", "--contains", log[0]).stdout.strip():
        sys.exit("Planen er ikke pushet ennå. Push den før kampene spilles.")
    x, eng, maps = engine()
    now = dict(kandidat_sha256=sha(ROOT / plan["kandidat"]), ranked_sha256=sha(RANKED), klient_sha256=eng, kart_sha256=maps, testkode_sha256=sha(__file__))
    bad = [k for k, v in now.items() if plan[k] != v]
    if bad:
        sys.exit("Endret siden planen ble låst: " + ", ".join(bad))
    return x


# ---------- resultatene ----------

def read_rows(name):
    p, rows = folder(name) / "kamper.jsonl", {}
    if p.exists():
        for line in p.read_text().splitlines():
            try:
                r = json.loads(line)
            except ValueError:          # avbrutt midt i en linje: kampen spilles på nytt
                continue
            rows[r["lobby"], r["town"], r["seed"], r["who"]] = r
    return rows


def jobs(plan, need):
    return [(l, t, s, w) for l, seeds in plan["seeds"].items() if LOBBIES[l][0] in need
            for s in seeds for t in LOBBIES[l][1] for w in ("base", "cand")]


def pairs(plan, rows, lobbies):
    return [(rows[l, t, s, "base"], rows[l, t, s, "cand"]) for l in lobbies if l in plan["seeds"] for s in plan["seeds"][l] for t in LOBBIES[l][1]]


def diff(ps):
    d = [b["score"] - a["score"] for a, b in ps]
    return statistics.mean(d), statistics.stdev(d) / len(d) ** .5


def verdict(plan, rows):
    """Krav -> True, False eller None (ikke spilt)."""
    done = {k: all(j in rows for j in jobs(plan, {k})) and bool(jobs(plan, {k})) for k in (1, 2, 3)}
    out = dict.fromkeys((1, 2, 3))
    if done[1]:
        m, se = diff(pairs(plan, rows, ["kopier9", "kopier5"]))
        out[1] = m >= 300 and m >= 2 * se and all(diff(pairs(plan, rows, [l]))[0] >= 0 for l in ("kopier9", "kopier5"))
    if done[2]:
        out[2] = diff(pairs(plan, rows, ["blandet"]))[0] >= 0
    if done[3]:
        out[3] = diff(pairs(plan, rows, ["omvendt"]))[0] >= 0
    return out


def num(x, d=0):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",").replace("-", "−")


def signed(x):
    return ("+" if round(x) > 0 else "") + num(round(x))


def report(name, plan, rows):
    v = verdict(plan, rows)
    if v[1] is None or v[2] is None or (v[1] and v[2] and v[3] is None and "omvendt" in plan["seeds"]):
        sys.exit("Ikke alle kampene er spilt. Resultatet vises først når alt er ferdig.")
    word = {True: "bestått", False: "**strøket**", None: "ikke spilt"}
    ok = v[1] and v[2] and v[3] is not False
    if ok:
        head = "Krav 1 og 2 er bestått. Krav 3 er ikke målt." if v[3] is None else "Krav 1–3 er bestått."
        head += " Krav 4 (v6) måles av kontrolløkta, og bare brukeren godkjenner et bytte."
    else:
        head = "Kandidaten strøk på krav " + " og ".join(str(k) for k in v if v[k] is False) + ". Den skal ikke inn i ranked."
    L = [f"# Bekreftelse: {name}" + (" (uavhengig kontroll)" if plan["kontroll"] else ""), "", head, "",
         f"Kandidat `{plan['kandidat']}` (`{plan['kandidat_sha256'][:16]}`) mot ranked-boten (`{plan['ranked_sha256'][:16]}`). Planen ble låst {plan['laast'][:16].replace('T', ' ')} UTC.", "",
         "| Test | Par | Differanse | Bedre i | Utfall |", "|---|---:|---:|---:|---|"]
    parts = [("Krav 1: kopier samlet", ["kopier9", "kopier5"], word[v[1]]), ("Kopier, 9 spillere", ["kopier9"], ""), ("Kopier, 5 spillere", ["kopier5"], ""),
             ("Krav 2: blandet liga", ["blandet"], word[v[2]])] + ([("Krav 3: omvendt test", ["omvendt"], word[v[3]])] if v[3] is not None else [])
    for title, ls, res in parts:
        ps = pairs(plan, rows, ls); m, se = diff(ps)
        L.append(f"| {title} | {len(ps)} | {signed(m)} ± {num(se)} | {sum(b['score'] > a['score'] for a, b in ps)} | {res or ('ikke under 0' if m >= 0 else '**under 0**')} |")
    L += ["", "Dagens bot → kandidaten, snitt per kamp:", "", "| Test | Levert | Levert i tide | Uleverte ved slutt | Tikk ved kaia |", "|---|---:|---:|---:|---:|"]
    for title, ls, _ in parts:
        if ls in (["kopier9"], ["kopier5"]):
            continue
        ps = pairs(plan, rows, ls)
        def col(i, f, d=1): return num(statistics.mean(f(p[i]) for p in ps), d)
        def share(i): return num(100 * sum(p[i]["on_time"] for p in ps) / sum(p[i]["delivered"] + p[i]["undelivered"] for p in ps), 1) + " %"
        L.append(f"| {title} | " + " | ".join(f"{a} → {b}" for a, b in [(col(0, lambda r: r['delivered']), col(1, lambda r: r['delivered'])), (share(0), share(1)),
                 (col(0, lambda r: r['undelivered']), col(1, lambda r: r['undelivered'])), (col(0, lambda r: r['dock'] or 0), col(1, lambda r: r['dock'] or 0))]) + " |")
    L += ["", "«Levert i tide» er andelen av alle ordrene boten hadde tatt og som ble levert eller sto igjen ved slutt.", ""]
    worst = sorted(((b["score"] - a["score"], a) for l in plan["seeds"] if (l != "omvendt" or v[3] is not None) for a, b in pairs(plan, rows, [l])), key=lambda x: x[0])
    L += ["Dårligste par: " + ", ".join(f"{signed(d)} ({r['town']} {r['seed']}, {LABEL[r['lobby']].lower()})" for d, r in worst[:3]) + ".", ""]
    if plan["uten_omvendt"]:
        L += [f"Omvendt test er utelatt. Grunn: {plan['uten_omvendt']}", ""]
    elif v[3] is None:
        L += ["Omvendt test ble ikke spilt, fordi krav 1 eller 2 strøk.", ""]
    (folder(name) / "RESULTAT.md").write_text("\n".join(L))
    return "\n".join(L)


def run(name):
    plan = read_plan(name)
    x = check_locked(name, plan)
    if os.environ.get("PYTHONHASHSEED") != "0":     # ellers er kampene ikke like fra gang til gang
        os.environ["PYTHONHASHSEED"] = "0"
        sys.stdout.flush()
        os.execv(sys.executable, [sys.executable, "-u", *sys.argv])
    sys.path.insert(0, str(x))
    from multiprocessing import Pool
    path = folder(name) / "kamper.jsonl"
    with open(path, "a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            sys.exit("Testen kjører allerede.")
        if path.stat().st_size and not path.read_text().endswith("\n"):
            f.write("\n"); f.flush()
        for need in ({1, 2}, {3}):
            rows = read_rows(name)
            if need == {3} and not (verdict(plan, rows)[1] and verdict(plan, rows)[2]):
                break
            todo = [j for j in jobs(plan, need) if j not in rows]
            total = len(jobs(plan, need))
            with Pool(int(os.environ.get("JOBS", os.cpu_count() or 1)), maxtasksperchild=4) as pool:
                args = [(w, l, t, s, str(ROOT / plan["kandidat"])) for l, t, s, w in todo]
                for i, r in enumerate(pool.imap_unordered(play, args, chunksize=1), total - len(todo) + 1):
                    f.write(json.dumps(r) + "\n"); f.flush()
                    print(f"krav {'+'.join(map(str, sorted(need)))}: {i} av {total}", flush=True)
    print(report(name, plan, read_rows(name)))


def status(name):
    plan, rows = read_plan(name), read_rows(name)
    n = collections.Counter(k[0] for k in rows)
    for l, s in plan["seeds"].items():
        print(f"{LABEL[l]:20s} {n[l]:3d} av {2 * len(s) * len(LOBBIES[l][1])}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("navn"); p.add_argument("kandidat")
    p.add_argument("--kontroll", action="store_true", help="kontrolløktas uavhengige kjøring av samme kandidat")
    p.add_argument("--uten-omvendt", metavar="GRUNN", help="bare når endringen ikke kan påvirke hvilke eller hvor mange ordrer boten tar")
    for c in ("kjor", "status", "rapport"):
        sub.add_parser(c).add_argument("navn")
    a = ap.parse_args()
    if a.cmd == "plan":
        path = make_plan(a.navn, a.kandidat, a.kontroll, a.uten_omvendt)
        print(path.read_text() + f"\nCommit og push {path.relative_to(ROOT)} før kampene spilles.")
    elif a.cmd == "kjor":
        run(a.navn)
    elif a.cmd == "status":
        status(a.navn)
    else:
        print(report(a.navn, read_plan(a.navn), read_rows(a.navn)))


if __name__ == "__main__":
    main()
