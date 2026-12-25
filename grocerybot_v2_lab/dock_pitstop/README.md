# Pitstop ved kaien (lab, ikke ranked)

Kandidat mot gjeldende ranked-bot (`ed2b6b6`, sha256 `3f20980f…`).
`lam` 7,0, `min_trip` −80 og avgang straks lasten er klar er uendret.
Ranked-boten og `.github/ranked-bot.sha256` er urørt.

## Mekanisme

Robot som har plukket ferdig, går først til pit-raden rett innenfor egen kai (y = 2)
og deretter inn på en av de tre lastecellene. Etter lasting forlater roboten cellen
på neste handling. Lasting skjer bare på egen bils celler når bilen står ved kai.

Harde kø-varianter (reserverte celler, hold-plasser) ble forkastet i røyktester:
de låste roboter på fremmede lasteceller eller hindret innkjøring.

## Måling

Blandet liga, samme seeds og sete som grunnlinjen. 8 seter (5 i Grimstad og Molde):
lam 7 ×2, lam 6 ×2, Reference, aggressiv ×2. Motor `grocerybot.pyz` 0.1.0+58ced8f65bec.

| Sett | Par | Poeng mot base | Standardfeil | Bedre i | Levert | Plass base → kand | Topp 3 |
|---|---:|---:|---:|---:|---:|---|---|
| Seeds 3101–3104 | 28 | +332 | 122 | 20/28 | +2,7 | 3,00 → 2,86 | 19/28 → 18/28 |
| Holdout 3201–3203 | 21 | −173 | 141 | 8/21 | −1,2 | 2,86 → 2,71 | 14/21 → 16/21 |
| Samlet | 49 | +116 | 98 | 28/49 | +1,0 | 2,94 → 2,80 | 33/49 → 34/49 |

Holdout bekreftet ikke gevinsten. Kai-tid flyttet seg knapt (holdout: opphold 16,8 → 16,9 tick;
ordre claimet ≥ 8 tick før ankomst klare 8,85 → 8,61 tick etter ankomst).

Kandidaten skal ikke inn i ranked.

## Kommandoer

```
ENGINE=/tmp/engine PYTHONHASHSEED=0 PROCS=3 python3 diag.py RESULTAT.jsonl SEEDS all base,cand mixed
python3 pairs.py RESULTAT.jsonl
python3 summary.py RESULTAT.jsonl
python3 visits.py RESULTAT.jsonl
```
