"""Booking the next trip at departure, measured against the ranked bot. Full matches, real engine.

  ENGINE=<unpacked grocerybot.pyz> PYTHONHASHSEED=0 python3 run.py OUT.jsonl SEEDS TOWNS VARIANTS LOBBIES
  e.g.  run.py out.jsonl 2001 bergen,oslo base,N,N+max3 mixed,m9

N = next_trip/town_ai.py. Options: maxK (orders booked), leadK (ticks before return that picking starts),
gainX (smallest value of a booked order), shareX (share of the drive the first booked order pays), keep0 (give orders back as the ranked bot does), lamX.
wX (price of dock time as a share of lam), eta1 (loading estimate from robot positions), idleK (ticks a loaded truck waits),
glob1 (weigh every truck and order together), tripX (lowest value of a first trip), park1 (idle robots wait by the shelves), slackK (ticks a new order must arrive before the end), lastK (truck time is free when it comes home this late), aheadK (an empty truck this close to home always takes an order).
S = scout/town_ai.py (a truck on its way home waits at a good corner). P = stock/town_ai.py (robots hold goods in reserve): stockK (units of each product), freeK (robots kept empty-handed),
learn1 (corrects loading and trip times from its own trips), nearK (ticks before return that reserves are used), stayK (ticks a loaded truck waits), loadK (planned loading time). T = another candidate, OTHER=<its town_ai.py>.
osk = the public bot from github.com/Oskar-Strand/grocerybot (v6, MIT), OSBOT=<its ai.py>; not copied into this repo.
With no options N plays exactly like the ranked bot.
Lobbies: mixed (8 seats, different rivals), m9 (9 seats, different rivals), 9 (8 copies of the ranked bot), 5 (4 copies, all towns),
f:VARIANT (every rival is a copy of VARIANT, 9 seats, 5 in Grimstad and Molde; f:base = copies of the ranked bot).
"""
import json, os, re, sys, types
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "order_value"))
import measure as M
_variant, _rivals = M.variant, M.rivals
KEY = {"stock": ("self.stock = 0 ", "self.stock = {:.0f} "), "free": ("self.stock_free = 4 ", "self.stock_free = {:.0f} "),
       "near": ("self.stock_lead = 6 ", "self.stock_lead = {} "), "stay": ("self.idle_wait = 0 ", "self.idle_wait = {:.0f} "),
       "follow": ("self.follow = 0 ", "self.follow = {:.0f} "),
       "early": ("self.early = 0 ", "self.early = {:.0f} "),
       "smart": ("self.smart = 0 ", "self.smart = {:.0f} "),
       "lane": ("self.lane = 0 ", "self.lane = {:.0f} "),
       "load": ("self.load_eta = 7 ", "self.load_eta = {} "),
       "slack": ("self.end_slack = 0\n", "self.end_slack = {:.0f}\n"), "last": ("self.last_home = 0\n", "self.last_home = {:.0f}\n"),
       "park": ("self.park_mid = False ", "self.park_mid = bool({}) "),
       "trip": ("self.min_trip = 0.0", "self.min_trip = {}"),
       "scouts": ("self.scouts = 1 ", "self.scouts = {:.0f} "), "full": ("self.scout_full = 4 ", "self.scout_full = {:.0f} "),
       "wait": ("self.scout_max = 15 ", "self.scout_max = {:.0f} "), "det": ("self.scout_detour = 8 ", "self.scout_detour = {} "),
       "tau": ("self.scout_tau = 150.0 ", "self.scout_tau = {} "),
       "max": ("self.pre_max = 0 ", "self.pre_max = {:.0f} "), "lead": ("self.pre_lead = 16 ", "self.pre_lead = {} "),
       "gain": ("self.pre_gain = 0.0 ", "self.pre_gain = {} "), "keep": ("self.pre_keep = False ", "self.pre_keep = bool({}) "),
       "share": ("self.pre_share = 0.5 ", "self.pre_share = {} "),
       "w": ("self.wait_cost = 0.0 ", "self.wait_cost = {} "), "eta": ("self.real_eta = False ", "self.real_eta = bool({}) "),
       "glob": ("self.global_claims = False ", "self.global_claims = bool({}) "), "ahead": ("self.ahead = 20 ", "self.ahead = {} "),
       "learn": ("self.learn = 0 ", "self.learn = {:.0f} "),
       "idle": ("self.idle_wait = 5 ", "self.idle_wait = {:.0f} "),
       "lam": ("self.lam = 7.0 ", "self.lam = {} ")}


def variant(name):
    if name == "T":             # another candidate's town_ai.py, OTHER=<path>
        return Path(os.environ["OTHER"]).read_text()
    if name[0] not in "NSP":
        return _variant(name)
    src = (HERE.parent / {"N": "next_trip", "S": "scout", "P": "stock"}[name[0]] / "town_ai.py").read_text()
    for part in name.split("+")[1:]:
        k, x = re.fullmatch(r"([a-z]+)(-?[\d.]+)", part).groups()
        a, b = KEY[k]
        assert src.count(a) == 1, part
        src = src.replace(a, b.format(float(x)))
    return src


_load, _shared = M.load, {}


class Rival:
    """Our interface around the public bot in the file OSBOT (its Bot class). A fault in it stops the match."""
    def __init__(self, start):
        if "m" not in _rival:
            os.environ["GB_DETERMINISTIC"] = "1"
            _rival["m"] = types.ModuleType("rival_bot")
            exec(compile(Path(os.environ["OSBOT"]).read_text(), "rival_bot", "exec"), _rival["m"].__dict__)
        self.bot = _rival["m"].Bot(start)

    def act(self, state):
        actions = self.bot.actions(state)
        if getattr(self.bot, "errors", 0):
            raise RuntimeError("the rival bot failed, see the traceback above")
        return {"tick": state["tick"], "actions": actions}


_rival = {}


def load(name, i):
    """Free-flow road trees are the same for every bot in a town: compute them once per process."""
    if name == "osk":
        return types.SimpleNamespace(Policy=Rival)
    m = _load(name, i)
    tree, dijkstra = m.Roads.tree, m.Roads._dijkstra
    def key(r, *a):
        return (len(r.length), r.addr[0], r.addr[-1], *a)
    def shared_tree(self, src, reverse=False):
        k = key(self, "t", src, reverse)
        if k not in _shared:
            _shared[k] = tree(self, src, reverse)
        return _shared[k]
    def shared_dijkstra(self, src):
        k = key(self, "d", src)
        if k not in _shared:
            d = dijkstra(self, src)
            _shared[k] = d
        return _shared[k]
    m.Roads.tree, m.Roads._dijkstra = shared_tree, shared_dijkstra
    return m


M.load = load


def rivals(cfg, town):
    if cfg.startswith("f:"):
        return [cfg[2:]] * (4 if town in M.SMALL else 8)
    return M.RIV + ["base"] if cfg == "m9" else _rivals(cfg, town)


M.variant, M.rivals = variant, rivals

if __name__ == "__main__":
    from multiprocessing import Pool
    out, seeds, towns, names, cfg = sys.argv[1:6]
    TW = "bergen bodo grimstad molde oslo tromso trondheim".split() if towns == "all" else towns.split(",")
    done = {(r["cand"], r["cfg"], r["town"], r["seed"]) for r in map(json.loads, open(out))} if os.path.exists(out) else set()
    jobs = [(m, g, t, int(s)) for s in seeds.split(",") for t in TW for g in cfg.split(",") for m in names.split(",") if g in ("mixed", "5") or g.startswith("f:") or t not in M.SMALL]
    with Pool(int(os.environ.get("JOBS", 4))) as pool, open(out, "a") as f:
        for r in pool.imap_unordered(M.play, [j for j in jobs if j not in done], chunksize=1):
            f.write(json.dumps(r) + "\n"); f.flush()
            print(r["cand"], r["cfg"], r["town"], r["seed"], r["score"], r["rank"], flush=True)
