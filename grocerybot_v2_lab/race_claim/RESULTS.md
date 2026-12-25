# Resultat: kappløp-bevisst valg av bil ved claim

Målt 25.12.2026 mot ranked-boten `ed2b6b6` (`town_ai.py` sha256 `3f20980f…`).
Blandet liga: base×2, lam6×2, Reference, aggressiv×2. Grimstad og Molde har 5 spillere.
Motor: grocerybot 0.1.0+58ced8f65bec. `PYTHONHASHSEED=0`. Botbudsjett satt høyt for gjentakbare kamper.

## Pilot, seeds 3101–3102, 14 par

| By | Seed | Base | Kandidat | Diff | Plass | Levert | Tapte kappløp |
|---|---:|---:|---:|---:|---|---|---|
| bergen | 3101 | 22387 | 22522 | +135 | 3→2 | 183→183 | 50→47 |
| bergen | 3102 | 23705 | 23842 | +137 | 1→2 | 192→191 | 17→18 |
| bodo | 3101 | 18718 | 18986 | +268 | 6→6 | 159→163 | 306→298 |
| bodo | 3102 | 24121 | 24463 | +342 | 1→1 | 207→211 | 225→244 |
| grimstad | 3101 | 23990 | 24487 | +497 | 1→1 | 189→192 | 42→42 |
| grimstad | 3102 | 23901 | 23697 | −204 | 1→1 | 194→193 | 26→26 |
| molde | 3101 | 22729 | 21801 | −928 | 1→3 | 188→183 | 24→28 |
| molde | 3102 | 23506 | 23675 | +169 | 1→1 | 180→183 | 20→21 |
| oslo | 3101 | 21825 | 22404 | +579 | 3→2 | 177→180 | 87→67 |
| oslo | 3102 | 23165 | 23363 | +198 | 3→3 | 181→180 | 46→42 |
| tromso | 3101 | 23677 | 22382 | −1295 | 2→5 | 200→191 | 102→108 |
| tromso | 3102 | 20654 | 20735 | +81 | 5→5 | 178→178 | 151→161 |
| trondheim | 3101 | 23245 | 23396 | +151 | 1→1 | 190→191 | 109→113 |
| trondheim | 3102 | 19563 | 19543 | −20 | 7→6 | 166→163 | 209→188 |

Snitt: **+8 ± 138**, bedre i 10/14. Plass 2,57 → 2,79. Topp 3: 11/14 → 10/14.
Levert 184,6 → 184,4. Tapte kappløp 101,0 → 100,2. Ordrer per tur 3,99 → 3,99.
Claim sendt fra bil på vei hjem: 159,6 → 152,0. Uleverte 4,2 → 4,4.

## Holdout, seeds 3201–3202, 14 par

| By | Seed | Base | Kandidat | Diff | Plass | Levert | Tapte kappløp |
|---|---:|---:|---:|---:|---|---|---|
| bergen | 3201 | 24313 | 23345 | −968 | 1→3 | 197→188 | 59→78 |
| bergen | 3202 | 19458 | 21038 | +1580 | 5→3 | 170→183 | 109→124 |
| bodo | 3201 | 20900 | 21504 | +604 | 4→3 | 175→180 | 275→221 |
| bodo | 3202 | 23168 | 21910 | −1258 | 1→3 | 201→190 | 301→341 |
| grimstad | 3201 | 23701 | 23468 | −233 | 1→1 | 191→190 | 30→33 |
| grimstad | 3202 | 24059 | 23201 | −858 | 1→1 | 194→187 | 39→31 |
| molde | 3201 | 22829 | 23674 | +845 | 2→1 | 175→181 | 56→59 |
| molde | 3202 | 22844 | 23941 | +1097 | 3→1 | 190→197 | 19→16 |
| oslo | 3201 | 23155 | 21656 | −1499 | 3→4 | 188→179 | 88→92 |
| oslo | 3202 | 23175 | 23546 | +371 | 3→2 | 191→193 | 55→53 |
| tromso | 3201 | 21967 | 22825 | +858 | 3→2 | 187→194 | 98→103 |
| tromso | 3202 | 25314 | 24742 | −572 | 1→1 | 197→191 | 38→54 |
| trondheim | 3201 | 20683 | 21004 | +321 | 5→4 | 177→175 | 240→180 |
| trondheim | 3202 | 24608 | 24085 | −523 | 1→1 | 213→209 | 143→113 |

Snitt: **−17 ± 256**, bedre i 7/14. Plass 2,43 → 2,14. Topp 3: 11/14 → 12/14.
Levert 189,0 → 188,4. Tapte kappløp 110,7 → 107,0. Ordrer per tur 3,99 → 4,05.
Claim fra bil på vei hjem: 165,6 → 158,8. Uleverte 4,6 → 3,4.

## Samlet, 28 par

**−4 ± 143**, bedre i 17/28. Plass 2,50 → 2,46. Topp 3: 22/28 begge.
Levert 186,8 → 186,4. Tapte kappløp 105,9 → 103,6.

5 spillere: +48 ± 263, bedre i 4/8. 8 spillere: −26 ± 174, bedre i 13/20.

Konklusjon: ingen påvist gevinst. Ikke ta inn i ranked-boten.
