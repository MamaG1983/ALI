# Ranked-kamper

Én rad per spilt ranked-kamp. Radene lages fra jobbloggen med `grocerybot_v2_lab/ranked_log/ranked_log.py`.
Hent loggen med `gh api repos/MamaG1983/ALI/actions/jobs/<job_id>/logs > job.log` og kjør
`python3 grocerybot_v2_lab/ranked_log/ranked_log.py job.log --sha <commit>`.

Én kamp er støy, og ratingen svinger ±150 per kamp. Vurder snittplass og avstand til vinneren over mange kamper.

Kolonner:
- **Commit**: commiten workflowen spilte fra. Botfilen kan være lik på tvers av commits.
- **By**: kommer bare fra kamper som logger `DIAG town` (fra 25.12).
- **Mot best**: våre poeng minus beste rival.
- **t600 → slutt**: sluttpoeng minus DIAG-poeng ved tick 600. Negativt tall betyr straff, for eksempel −50 per ulevert ordre. Leveringer helt på slutten trekker tallet opp, så det er ikke et rent antall uleverte.
- **Kai**: andel av biltiden ved kaia (`docked_empty`, `docked_loading` og `docked_ready` i DIAG).

## Bytter av ranked-boten
- 25.12 15:22: «mindre kresen» (PR #41, `0824e03`, town_ai.py `3f20980f…`). Første kamp med den er 25.12 kl. 19.
- 28.12 04:07: robotene planlegger gangen sammen (PR #55, `9e24a76`, town_ai.py `ab8a3132…`). Krav 1–4 bestått (PR #49 og #54). Første kamp med den er 28.12 kl. 15.

## Kamper

| Kamp (Oslo) | Commit | By | Spillere | Plass | Poeng | Beste rival | Mot best | Levert | t600 → slutt | Kai | Rating |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 2026-12-14 19:00 | cdad0ef | – | 9 | 2/9 | 21 890 | 22 073 | -183 | 189 | – | – | – |
| 2026-12-15 15:00 | 4db52ae | – | 9 | 3/9 | 21 170 | 21 758 | -588 | 187 | – | – | – |
| 2026-12-16 15:00 | 7107a95 | – | 9 | 4/9 | 18 939 | 22 588 | -3 649 | 165 | – | – | – |
| 2026-12-17 19:00 | ddc1f68 | – | 8 | 2/8 | 22 279 | 23 120 | -841 | 182 | – | – | +84 → 1100 |
| 2026-12-19 19:00 | 5d757f8 | – | 9 | 5/9 | 19 426 | 21 256 | -1 830 | 162 | – | – | +28 → 1005 |
| 2026-12-20 19:00 | 7cb7ab1 | – | 9 | 4/9 | 20 040 | 21 368 | -1 328 | 175 | – | – | +43 → 1051 |
| 2026-12-21 15:00 | 7cb7ab1 | – | 9 | 9/9 | 16 689 | 22 848 | -6 159 | 141 | – | – | -156 → 895 |
| 2026-12-21 19:00 | cb93fa4 | – | 5 | 4/5 | 18 656 | 23 518 | -4 862 | 152 | – | – | -6 → 889 |
| 2026-12-22 15:00 | 5647aa0 | – | 9 | 5/9 | 20 379 | 24 746 | -4 367 | 160 | +32 | 47 % | +25 → 914 |
| 2026-12-22 19:00 | 5647aa0 | – | 9 | 2/9 | 21 243 | 23 378 | -2 135 | 171 | -450 | 32 % | +53 → 967 |
| 2026-12-23 15:00 | ade73f5 | – | 9 | 4/9 | 20 070 | 23 792 | -3 722 | 158 | +1 | 47 % | +39 → 1006 |
| 2026-12-23 19:00 | ade73f5 | – | 9 | 4/9 | 19 321 | 26 029 | -6 708 | 165 | -200 | 54 % | +38 → 1044 |
| 2026-12-24 15:00 | 6118496 | – | 8 | 4/8 | 20 829 | 22 274 | -1 445 | 176 | -150 | 42 % | +29 → 1073 |
| 2026-12-24 19:00 | 6118496 | – | 9 | 9/9 | 16 990 | 24 357 | -7 367 | 146 | -300 | 51 % | -120 → 953 |
| 2026-12-25 15:00 | 00522e0 | bergen | 8 | 3/8 | 20 401 | 23 413 | -3 012 | 168 | -150 | 44 % | +50 → 1003 |
| 2026-12-25 19:00 | ed2b6b6 | grimstad | 5 | 4/5 | 20 635 | 23 660 | -3 025 | 166 | +24 | 27 % | +0 → 1003 |
| 2026-12-26 15:00 | ed2b6b6 | trondheim | 8 | 2/8 | 20 248 | 23 774 | -3 526 | 168 | -50 | 40 % | +58 → 1061 |
| 2026-12-26 19:00 | f53c182 | bergen | 9 | 2/9 | 22 609 | 26 089 | -3 480 | 187 | -350 | 32 % | +54 → 1115 |
| 2026-12-27 15:00 | 3469a86 | tromso | 8 | 5/8 | 17 871 | 25 677 | -7 806 | 148 | -50 | 45 % | +17 → 1132 |
| 2026-12-27 19:00 | e4ef620 | oslo | 8 | 4/8 | 19 550 | 23 245 | -3 695 | 157 | -50 | 35 % | +31 → 1163 |
| 2026-12-28 15:00 | 73e8844 | tromso | 9 | 8/9 | 16 629 | 25 151 | -8 522 | 141 | +62 | 51 % | -76 → 1087 |
| 2026-12-29 13:00 | 73e8844 | tromso | 9 | 8/9 | 17 948 | 24 256 | -6 308 | 152 | +0 | 43 % | -35 → 1052 |
| 2026-12-29 15:00 | e998d98 | oslo | 10 | 7/10 | 19 208 | 23 533 | -4 325 | 157 | -100 | 39 % | +1 → 1053 |
| 2026-12-29 19:00 | fd45b96 | bergen | 9 | 1/9 | 21 883 | 21 569 | +314 | 178 | +0 | 34 % | +60 → 1113 |
| 2026-12-29 21:00 | fd45b96 | molde | 5 | 3/5 | 20 671 | 22 933 | -2 262 | 158 | -250 | 27 % | +31 → 1144 |

Ikke spilt, fordi ingen kjøring ble startet i tide: 28.12 kl. 19 og 21, og 29.12 kl. 11.

## Utgangspunkt

Før byttet var det 15 kamper (14.12 til 25.12 kl. 15). Snittet var 19 888 poeng mot beste rivals 23 101, altså −3 213, og snittplass 4,3.
Fra 25.12 kl. 19 spiller «mindre kresen». Sammenlign snittene etter omtrent ti kamper, ikke etter én. Husk at by og antall spillere varierer fra kamp til kamp.
