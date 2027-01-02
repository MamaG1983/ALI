# Bekreftelse: hjem

Kandidaten strøk på krav 1. Den skal ikke inn i ranked.

Kandidat `grocerybot_v2_lab/homeward/town_ai.py` (`b357bf1dcf4021c7`) mot ranked-boten (`ab8a3132c1a6329d`). Planen ble låst 2026-12-30 13:40 UTC.

| Test | Par | Differanse | Bedre i | Utfall |
|---|---:|---:|---:|---|
| Krav 1: kopier samlet | 58 | +149 ± 101 | 29 | **strøket** |
| Kopier, 9 spillere | 30 | +103 ± 147 | 15 | ikke under 0 |
| Kopier, 5 spillere | 28 | +198 ± 138 | 14 | ikke under 0 |
| Krav 2: blandet liga | 28 | +48 ± 142 | 13 | bestått |

Dagens bot → kandidaten, snitt per kamp:

| Test | Levert | Levert i tide | Uleverte ved slutt | Tikk ved kaia |
|---|---:|---:|---:|---:|
| Krav 1: kopier samlet | 160,8 → 162,2 | 93,2 % → 94,1 % | 2,1 → 2,2 | 17,6 → 16,8 |
| Krav 2: blandet liga | 194,1 → 194,1 | 89,4 % → 89,6 % | 3,2 → 3,4 | 16,7 → 16,0 |

«Levert i tide» er andelen av alle ordrene boten hadde tatt og som ble levert eller sto igjen ved slutt.

Dårligste par: −1 523 (bodo 768887, kopier, 9 spillere), −1 490 (bodo 467077, kopier, 9 spillere), −1 308 (bodo 625270, blandet liga).

Omvendt test ble ikke spilt, fordi krav 1 eller 2 strøk.
