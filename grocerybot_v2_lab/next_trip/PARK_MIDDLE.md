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
