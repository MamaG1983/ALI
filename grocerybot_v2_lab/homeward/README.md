# «hjem»: biler på vei hjem velger ordrer først

**Forkastet 30.12: strøk på krav 1 i bekreftelsen (+149 ± 101 over 58 par, kravet var +300).** Ranked-boten er uendret.
 Én linje i kravløkka i `act`: biler som er høyst 10 tikk hjemmefra, velger før de andre.

Utforskende sortering mot `ab8a3132…`, ikke bevis:

| Runde | Par | Differanse | Bedre i |
|---|---:|---:|---:|
| Kopier, 9 spillere, seeds 93001–93003 (gjorde at den ble valgt) | 15 | +423 ± 187 | 10 |
| Kopier, 9 spillere, seeds 94001–94003 | 15 | +179 ± 263 | 8 |
| Blandet liga, seeds 94001–94003 | 15 | +289 ± 207 | 9 |

Svakhet: mot kopier sto bilene tomme oftere på de nye seedene. Bekreftelsen ligger i `../bekreft/planer/hjem/`. Én kjøring, ingen tuning.

## Bekreftelse
Kopier, 9 spillere +103 ± 147 (30 par), 5 spillere +198 ± 138 (28 par), blandet liga +48 ± 142 (28 par). Omvendt test ble ikke spilt.
Kaitiden gikk ned 0,7–0,8 tikk, men antall leveringer var nesten uendret. Kjøringen ble stoppet én gang av en tidsgrense og fortsatte med samme plan.
