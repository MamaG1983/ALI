# Bekreftelse: ledige roboter venter i midtgangen

Kandidat fra prosjektleder-økta: grenen `claude/park-middle`, commit `5a3dfe7b`, `town_ai.py` sha256 `07d47850914055…`.
Én linje er endret: ledige roboter venter i raden `h // 2` i stedet for `h - 2` og `h - 3`. Base er ranked-boten `3f20980f`.
**Ranked-boten er uendret.** Kravene er de i `CLAUDE.md` («Bevisstandard for strategiendringer»).

Kjent fra før: robotene ved hyllene på hver side av midtgangen (`park1`) ga ingen ekstra gevinst 25.12
(rotasjonstest, +976 ± 85 mot +1 042 ± 76 uten). Sorteringen i prosjektleder-økta: +395 ± 225 og +627 ± 215 (10 par hver, seeds 1903–1904).

## Plan, låst før kjøring (én kjøring, nye seeds)

| Krav | Lobby | Seeds | Par |
|---|---|---|---:|
| 1. Minst +300 og minst 2 SE samlet, ikke under 0 i noen av de to | Kopier, 9 spillere, fem byer | 3501–3506 | 30 |
| | Kopier, 5 spillere, sju byer | 3511–3514 | 28 |
| 2. Ikke under 0 samlet | Blandet liga, sju byer | 3521–3524 | 28 |
| 3. Ikke under 0 samlet | Felt av kandidat-kopier, sju byer | 3531–3534 | 28 |

Prosjektleder-økta mener krav 3 ikke gjelder. Raskere plukk kan endre når bilene drar og dermed antall ordrer, så vi er i tvil,
og da skal testen kjøres. Den kjøres bare hvis krav 1 og 2 er bestått. Krav 4 (mot v6) måles av kontrolløkta.
Alle par teller, og ingenting legges til etterpå.

## Resultat 26.12: ikke bestått

| Krav | Par | Diff | Bedre i | Utfall |
|---|---:|---:|---:|---|
| 1. Kopier samlet | 58 | +34 ± 114 | 33 | ikke bestått |
| 9 spillere | 30 | −173 ± 166 | 14 | ikke bestått |
| 5 spillere | 28 | +255 ± 147 | 19 | bestått |
| 2. Blandet liga | 28 | +69 ± 169 | 17 | bestått |
| 3. Felt av kandidaten | – | – | – | ikke kjørt, krav 1 falt |

Tid ved kaia 19,7 → 18,5 tick og turer 58,1 → 60,3, men leverte 162,6 → 162,7 (kopier, 58 par). Uleverte 3,0 → 3,0, for sent 11,3 → 10,4.
Hvert par står i `park_middle_pairs.csv`.
