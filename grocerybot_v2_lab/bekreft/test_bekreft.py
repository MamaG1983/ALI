"""Raske tester av reglene (ingen kamper): python3 -m unittest discover grocerybot_v2_lab/bekreft"""
import subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bekreft as B

PLAN = dict(seeds=B.new_seeds(), kontroll=False, kandidat="k.py", kandidat_sha256="a" * 64, ranked_sha256="b" * 64, laast="2026-12-27T00:00:00", uten_omvendt=None)


def rows(gain, need=(1, 2, 3), swing=10):
    """gain: lobby -> gevinst. Annethvert par ligger swing over og under."""
    out, n = {}, 0
    for l, t, s, w in B.jobs(PLAN, set(need)):
        n += w == "cand"
        score = 20000 + (gain[l] + (swing if n % 2 else -swing) if w == "cand" else 0)
        out[l, t, s, w] = dict(lobby=l, town=t, seed=s, who=w, score=score, delivered=100, on_time=80, undelivered=2, dock=20)
    return out


GOOD = dict(kopier9=300, kopier5=500, blandet=100, omvendt=5)


class Rules(unittest.TestCase):
    def test_at_least_28_pairs_and_no_shared_seeds(self):
        for k in (1, 2, 3):
            self.assertGreaterEqual(len(B.jobs(PLAN, {k})) / 2, 28)
        s = sum(PLAN["seeds"].values(), [])
        self.assertEqual(len(s), len(set(s)))

    def test_pass(self):
        self.assertEqual(B.verdict(PLAN, rows(GOOD)), {1: True, 2: True, 3: True})

    def test_each_requirement_can_fail(self):
        for change, k in ((dict(kopier9=0), 1), (dict(kopier9=-1, kopier5=900), 1), (dict(blandet=-1), 2), (dict(omvendt=-1), 3)):
            self.assertIs(B.verdict(PLAN, rows({**GOOD, **change}))[k], False, change)

    def test_two_standard_errors(self):
        self.assertIs(B.verdict(PLAN, rows(GOOD, swing=5000))[1], False)

    def test_missing_match_gives_no_verdict_and_no_report(self):
        r = rows(GOOD); r.pop(next(iter(r)))
        self.assertIsNone(B.verdict(PLAN, r)[1])
        with self.assertRaises(SystemExit):
            B.report("x", PLAN, r)

    def test_report(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(B, "folder", lambda n: Path(d)):
            self.assertIn("Krav 1–3 er bestått", B.report("x", PLAN, rows(GOOD)))
            self.assertIn("78,4 %", B.report("x", PLAN, rows(GOOD)))
            bad = B.report("x", PLAN, rows({**GOOD, "blandet": -50}, need=(1, 2)))
            self.assertIn("strøk på krav 2", bad)
            self.assertIn("−50", bad)


class Lock(unittest.TestCase):
    """Låsen, i et eget lite repo med en remote."""
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); r = Path(self.t.name) / "r"
        (r / "bot").mkdir(parents=True); (r / "bot/ranked.py").write_text("1"); (r / "bot/k.py").write_text("2")
        self.g = lambda *a: subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a], check=True, capture_output=True)
        subprocess.run(["git", "init", "-q", "--bare", self.t.name + "/o"], check=True)
        self.g("init", "-q", "-b", "m"); self.g("remote", "add", "origin", self.t.name + "/o"); self.g("add", "."); self.g("commit", "-qm", "a")
        for k, v in dict(ROOT=r, HERE=r / "lab", RANKED=r / "bot/ranked.py", engine=lambda: (r, "e", {})).items():
            p = mock.patch.object(B, k, v); p.start(); self.addCleanup(p.stop)
        self.addCleanup(self.t.cleanup); self.r = r

    def stops(self, text, f, *a, **k):
        with self.assertRaises(SystemExit) as e:
            f(*a, **k)
        self.assertIn(text, str(e.exception))

    def test_must_be_pushed_and_unchanged(self):
        p = B.make_plan("a", self.r / "bot/k.py")
        check = lambda: B.check_locked("a", B.read_plan("a"))
        self.stops("ikke committet", check)
        self.g("add", "."); self.g("commit", "-qm", "plan"); self.stops("ikke pushet", check)
        self.g("push", "-q", "origin", "m"); check()
        (self.r / "bot/k.py").write_text("3"); self.stops("kandidat_sha256", check)
        self.g("checkout", "bot/k.py"); p.write_text(p.read_text() + " "); self.stops("endret etterpå", check)
        self.g("commit", "-qam", "endret"); self.g("push", "-q", "origin", "m"); self.stops("etter at den ble låst", check)

    def test_one_run_per_candidate(self):
        B.make_plan("a", self.r / "bot/k.py")
        self.stops("én kjøring", B.make_plan, "b", self.r / "bot/k.py")
        B.make_plan("c", self.r / "bot/k.py", control=True)
        self.stops("lik ranked", B.make_plan, "d", self.r / "bot/ranked.py")


if __name__ == "__main__":
    unittest.main()
