"""Compare matched results by town, seed and opponent type; never mix unmatched rows."""
from pathlib import Path
from collections import defaultdict
import argparse
import json

def load(paths):
    rows = {}
    for folder in paths:
        for path in Path(folder).glob('*.json'):
            if not path.stat().st_size:
                continue
            row = json.loads(path.read_text())
            if not all(k in row for k in ('town','seed','module','opponents','score')):
                continue
            key = (row['town'], row['seed'], row['opponents'])
            rows[key, row['module']] = row
    return rows

def summary(rows):
    paired=defaultdict(list)
    for (key, module), row in rows.items():
        base=rows.get((key,'town_ai_base'))
        if base and module != 'town_ai_base':
            paired[module].append((key,base,row))
    for module, pairs in sorted(paired.items()):
        pairs.sort(key=lambda x:x[0])
        a=sum(b['score'] for _,b,_ in pairs)
        b=sum(r['score'] for _,_,r in pairs)
        print(f'{module}: n={len(pairs)} base={a/len(pairs):.1f} candidate={b/len(pairs):.1f} delta={(b-a)/len(pairs):+.1f} ({100*(b-a)/a:+.2f}%)')
        print('  won',sum(r['score']>b0['score'] for _,b0,r in pairs),'of',len(pairs))
        print('  contested',sum(b0['contested'] for _,b0,_ in pairs),'->',sum(r['contested'] for _,_,r in pairs),
              'delivered',sum(b0['delivered'] for _,b0,_ in pairs),'->',sum(r['delivered'] for _,_,r in pairs),
              'on time',sum(b0['on_time'] for _,b0,_ in pairs),'->',sum(r['on_time'] for _,_,r in pairs))
        print('  candidate 750ms exceedances',sum(r['over_750ms'] for _,_,r in pairs),'max ms',max(r['max_ms'] for _,_,r in pairs))
        for (town,seed,opp),base,row in pairs:
            print(f'  {town} {seed} {opp}: {base["score"]} -> {row["score"]} ({row["score"]-base["score"]:+})')

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('folders',nargs='+')
    a = p.parse_args()
    summary(load(a.folders))
