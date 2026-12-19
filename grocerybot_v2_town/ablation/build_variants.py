"""Reproduce the three single-change ablations from the pinned base and PR #21."""
from pathlib import Path
import argparse

def replace_once(s, old, new):
    assert s.count(old) == 1, old[:100]
    return s.replace(old, new, 1)

def build(base, combined, out):
    # A: only provisional work from earlier proposed claims this tick.
    b = replace_once(base, '        taken = set()\n        for tid in sorted(plans,',
                     '        taken = set()\n        reserved_work = 0\n        for tid in sorted(plans,')
    b = replace_once(b, '(self.backlog + extra) / self.pick_rate',
                     '(self.backlog + reserved_work + extra) / self.pick_rate')
    b = replace_once(b, '            p["seq"] = seq\n\n        # ---- shop robots ----',
                     '            reserved_work += extra\n            p["seq"] = seq\n\n        # ---- shop robots ----')
    (out / 'town_ai_backlog.py').write_text(b)

    # B: only competition risk, preserving the base's truck ordering and workload.
    tree = combined[combined.index('    def claim_tree('):combined.index('    def fastest(')]
    helpers = combined[combined.index('    def claim_source('):combined.index('    def claims(')]
    r = replace_once(base, '    def fastest(', tree+'    def fastest(')
    r = replace_once(r, '        self.max_cands = 40', '        self.max_cands = 40\n        self.claim_risk_weight = 18.0')
    r = replace_once(r, '    def value(self, seq, dep, orders):', helpers+'    def value(self, seq, dep, orders):')
    r = replace_once(r, '        taken = set()\n        for tid in sorted(plans,',
        '        risk = self.claim_penalties(st, plans, trucks, cands) if cands and any(p["slots"] > 0 for p in plans.values()) else {}\n        taken = set()\n        for tid in sorted(plans,')
    r = replace_once(r, '            added, extra = [], 0','            added, extra, accumulated_risk = [], 0, 0.0')
    r = replace_once(r, '                    v = self.value([o["id"]], d, orders)\n                    best =',
                         '                    v = self.value([o["id"]], d, orders) - risk.get((tid, o["id"]), 0.0)\n                    best =')
    r = replace_once(r, '                cur = seed_v','                accumulated_risk = risk.get((tid, seed), 0.0)\n                cur = seed_v')
    r = replace_once(r, '                    v, s2 = self.insert_best(seq, o["id"], d, orders)\n                    if best',
                         '                    v, s2 = self.insert_best(seq, o["id"], d, orders)\n                    v -= accumulated_risk + risk.get((tid, o["id"]), 0.0)\n                    if best')
    r = replace_once(r, '                extra += len(best[2]["items_required"])',
                         '                extra += len(best[2]["items_required"])\n                accumulated_risk += risk.get((tid, best[2]["id"]), 0.0)')
    # Correct traffic refresh is integral to the risk computation.
    old = next(l for l in base.splitlines() if 'key = (len(slow)' in l)
    new = next(l for l in combined.splitlines() if 'key = (st["tick"] //' in l)
    r = replace_once(r, old, new)
    (out / 'town_ai_risk.py').write_text(r)

    # C: only joint truck choice. No competition risk or added workload.
    start=combined.index('    def claims(')
    end=combined.index('    def value(',start)
    claims=combined[start:end]
    claims=replace_once(claims, '        risk = self.claim_penalties(st, plans, trucks, cands)','        risk = {}')
    claims=replace_once(claims,'(self.backlog + reserved_work + extra) / self.pick_rate','(self.backlog + extra) / self.pick_rate')
    # Keep base's tie behavior for the candidate pool unchanged.
    claims=replace_once(claims,'cands.sort(key=lambda o: (o.get("drive_seconds", 1e9), o["id"]))','cands.sort(key=lambda o: o.get("drive_seconds", 1e9))')
    # The original combined proposal's truck-choice logic, with no risk/workload delta.
    left=base.index('        # ---- claims: build')
    right=base.index('        # ---- shop robots ----',left)
    j=base[:left]+'        # ---- claims: compare available trucks ----\n        actions.extend(self.claims(st, plans, trucks, orders, t_start))\n\n'+base[right:]
    j=replace_once(j,'    def value(self, seq, dep, orders):',claims+'    def value(self, seq, dep, orders):')
    (out / 'town_ai_joint.py').write_text(j)

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--base', type=Path, default=Path('town_ai_base.py'))
    p.add_argument('--combined', type=Path, default=Path('town_ai_combined.py'))
    p.add_argument('--output', type=Path, default=Path('.'))
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    build(a.base.read_text(),a.combined.read_text(),a.output)
