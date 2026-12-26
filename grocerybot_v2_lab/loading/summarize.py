"""Summarize matched complete games. SE is sample SD of paired score deltas/sqrt(n)."""
import argparse,json,math,statistics
from pathlib import Path

def main():
    a=argparse.ArgumentParser();a.add_argument('directory',type=Path);args=a.parse_args()
    pairs=[]
    for file in sorted(args.directory.glob('base-*.json')):
        other=file.with_name(file.name.replace('base-','candidate-',1))
        if not other.exists():continue
        b,c=json.loads(file.read_text()),json.loads(other.read_text())
        for k in ('town','seed','players','league','seat','home'):assert b[k]==c[k],(k,file)
        pairs.append({'base':b,'candidate':c,'score_diff':c['score']-b['score'],'delivered_diff':c['delivered']-b['delivered']})
    def stats(rows):
        d=[r['score_diff'] for r in rows]
        return {'pairs':len(d),'mean_score_diff':statistics.mean(d) if d else None,'standard_error':statistics.stdev(d)/math.sqrt(len(d)) if len(d)>1 else None,'wins':sum(x>0 for x in d),'ties':sum(x==0 for x in d),'mean_delivered_diff':statistics.mean(r['delivered_diff'] for r in rows) if rows else None}
    out={'overall':stats(pairs),'by_players':{str(n):stats([p for p in pairs if p['base']['players']==n]) for n in sorted({p['base']['players'] for p in pairs})},'pair_deltas':[dict({k:p['base'][k] for k in ('town','seed','players','league','seat','home')}, score_diff=p['score_diff'], delivered_diff=p['delivered_diff']) for p in pairs]}
    (args.directory/'summary.json').write_text(json.dumps(out,indent=2))
    print(json.dumps({k:v for k,v in out.items() if k!='pair_deltas'},indent=2))
    for p in pairs:
        b,c=p['base'],p['candidate'];lat=lambda r:r['profile']['stages']['claim_ready']['mean']
        print(f"{b['town']}/{b['seed']}/{b['players']}/{b['league']} score {b['score']} -> {c['score']} ({p['score_diff']:+d}); delivered {b['delivered']} -> {c['delivered']}; claim-ready {lat(b):.2f} -> {lat(c):.2f}; orders/trip {b['profile']['orders_per_trip']:.2f} -> {c['profile']['orders_per_trip']:.2f}")
if __name__=='__main__':main()
