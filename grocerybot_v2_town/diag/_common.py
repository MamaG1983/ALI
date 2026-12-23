"""Shared setup for the offline diagnostics: engine import, bot loading and the mixed league.

The engine comes from the official client: extract grocerybot.pyz (it is a zip) and point
GB_ENGINE at the folder that contains `engine/`. Town maps must be in
<GB_ENGINE>/public/data/towns/<town>/map.json (the client caches them in ~/.cache/grocerybot/towns).
"""
import importlib.util, json, os, re, sys, tempfile

ENGINE = os.environ.get("GB_ENGINE")
if not ENGINE or not os.path.isdir(os.path.join(ENGINE, "engine")):
    sys.exit("Set GB_ENGINE to an extracted grocerybot.pyz folder (it must contain engine/).")
sys.path.insert(0, ENGINE)
from engine.simulation import create_match, match_start, observe, step  # noqa: E402
from engine.bots import ReferenceBot  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RANKED = os.path.join(HERE, "..", "town_ai.py")
TOWNS = "bergen bodo grimstad molde oslo tromso trondheim".split()
SMALL = ("grimstad", "molde")   # at most 5 players

# Mixed league (seats 2..9): variants of the ranked bot made by patching its parameters,
# plus the engine's ReferenceBot. "agg" claims far more (lam 3, min_gain -40).
LEAGUE = ["lam7", "REF", "agg", "lam6", "agg", "lam8.5", "lam7", "lam6"]
VARIANTS = {"lam7": {}, "lam6": {"lam": 6.0}, "lam8.5": {"lam": 8.5}, "agg": {"lam": 3.0, "min_gain": -40.0}}
_cache = {}


def load(path, tag):
    spec = importlib.util.spec_from_file_location(tag, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def variant(name):
    """Module for a league variant of the ranked bot (patched copy in a temp folder)."""
    if name not in _cache:
        src = open(RANKED).read()
        for key, val in VARIANTS[name].items():
            src, n = re.subn(rf"(self\.{key} = )[-0-9.]+", rf"\g<1>{val}", src, count=1)
            assert n == 1, f"cannot patch {key}"
        path = os.path.join(tempfile.mkdtemp(), f"v_{name.replace('.', '_')}.py")
        open(path, "w").write(src)
        _cache[name] = load(path, f"v_{name.replace('.', '_')}")
    return _cache[name]


class Ref:
    def __init__(self, ms):
        self.b = ReferenceBot(ms)

    def act(self, ob):
        return {"actions": self.b.actions(ob)}


def make_match(cand_path, town, seed, n):
    """Candidate in seat 'you', league opponents in the other seats. Returns (state, policies, labels)."""
    if town in SMALL:
        n = min(n, 5)
    ids = ["you"] + [f"p{i}" for i in range(2, n + 1)]
    st = create_match(seed=seed, players=[{"id": i, "name": i} for i in ids], difficulty="medium", town=town)
    pols = {"you": load(cand_path, "cand").Policy(json.loads(json.dumps(match_start(st, "you"))))}
    labels = {"you": "cand"}
    for i, name in zip(ids[1:], LEAGUE):
        ms = json.loads(json.dumps(match_start(st, i)))
        pols[i] = Ref(ms) if name == "REF" else variant(name).Policy(ms)
        labels[i] = name
    return st, pols, labels


def actions_for(st, pols):
    acts = {}
    for i, p in pols.items():
        r = p.act(json.loads(json.dumps(observe(st, i)))) or {}
        acts[i] = {"tick": st["tick"], "actions": r.get("actions", []) if isinstance(r, dict) else r}
    return acts
