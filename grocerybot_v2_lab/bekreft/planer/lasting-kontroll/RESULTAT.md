# Bekreftelse: lasting-kontroll (uavhengig kontroll)

Krav 1–3 er bestått. Krav 4 (v6) måles av kontrolløkta, og bare brukeren godkjenner et bytte.

Kandidat `grocerybot_v2_lab/loading_ceiling/town_ai.py` (`585110e8a6b3f2b5`) mot ranked-boten (`f1e279ac3646a622`). Planen ble låst 2026-12-27 13:25 UTC.

| Test | Par | Differanse | Bedre i | Utfall |
|---|---:|---:|---:|---|
| Krav 1: kopier samlet | 58 | +497 ± 111 | 37 | bestått |
| Kopier, 9 spillere | 30 | +510 ± 159 | 19 | ikke under 0 |
| Kopier, 5 spillere | 28 | +484 ± 157 | 18 | ikke under 0 |
| Krav 2: blandet liga | 28 | +650 ± 181 | 21 | bestått |
| Krav 3: omvendt test | 28 | +259 ± 151 | 21 | bestått |

Dagens bot → kandidaten, snitt per kamp:

| Test | Levert | Levert i tide | Uleverte ved slutt | Tikk ved kaia |
|---|---:|---:|---:|---:|
| Krav 1: kopier samlet | 162,0 → 165,7 | 91,3 % → 93,0 % | 3,0 → 2,6 | 20,0 → 17,6 |
| Krav 2: blandet liga | 186,6 → 191,4 | 86,5 % → 89,2 % | 3,7 → 3,7 | 18,9 → 17,0 |
| Krav 3: omvendt test | 166,3 → 168,0 | 91,7 % → 93,6 % | 2,9 → 2,0 | 20,3 → 18,4 |

«Levert i tide» er andelen av alle ordrene boten hadde tatt og som ble levert eller sto igjen ved slutt.

Dårligste par: −1 905 (bodo 541150, omvendt test), −1 467 (tromso 766924, omvendt test), −1 305 (bodo 376432, blandet liga).
