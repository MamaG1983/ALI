# order_value: hvilke ordre lønner det seg å ta?

Ranked-boten og hash-låsen er **ikke** endret av denne mappen. Alle tall er parede, full motor, 600 tick.

## Svar

1. **Ikke vær kresen.** Høyere kjørekostnad eller varekostnad gir litt mer per ordre, men færre ordre og færre poeng.
2. **Dagens innstillinger er omtrent riktige.** lam 5,5 er like god som 7; 8,5 og 10 er klart dårligere.
3. **Kandidat: flerstart (`ms6`).** Boten bygger turen fra de seks beste startordrene, ikke bare den beste, og velger best total.

## Siling (blandet liga, 7 byer, seeds 1001–1002, 14 par)

| Variant | Forskjell | SE | Bedre |
|---|---:|---:|---:|
| ms6 | +504 | 311 | 8 |
| gain-15 | +159 | 262 | 8 |
| lam5.5+mu5 | +117 | 225 | 8 |
| lam5.5 | −80 | 316 | 8 |
| gain15 | −446 | 226 | 4 |
| mu2.5 | −485 | 267 | 5 |
| lam8.5 | −966 | 354 | 2 |
| mu5 | −1 480 | 401 | 2 |
| lam10 | −2 638 | 243 | 0 |
| lam8.5+mu5 | −4 011 | 359 | 0 |

## Sluttest av ms6 (nye seeds 1011–1014)

Krav satt på forhånd: minst +300 samlet, minst 2 SE over null, ikke negativ i noen lobbytype.

| Lobby | Par | Forskjell | SE | Bedre |
|---|---:|---:|---:|---:|
| Blandet liga | 28 | +428 | 214 | 17 |
| 9 spillere (kopier av dagens bot) | 15 | +1 029 | 342 | 12 |
| **Samlet** | **43** | **+638** | **186** | **29** |

Per by: Bergen +1 300, Molde +1 239, Oslo +1 238, Tromsø +427, Grimstad +249, Bodø +156, Trondheim −56.
Svartid med ekte tidsbudsjett, 3 kamper: maks 0,25 s, ingen tick over 0,35 s, likt dagens bot.

## Forbehold

- Ikke kontrollert av en annen økt ennå.
- Gevinsten kom mest i Oslo og Bergen. Trondheim og Tromsø, der de fleste siste ranked-kampene ble spilt, er usikre (få par). Måles nå med 9 spillere, seeds 1021–1030.
- Tapte ordrekappløp ble ikke talt i sluttesten. To kamper i Bodø med 9 spillere ga 269 og 330 for dagens bot, på nivå med ranked 24.12 kl. 19 (333).
- Kampene ble spilt på bot-versjonen før DIAG-endringen i PR 35. Den endringen logger bare.

## Filer

`town_ai_flerstart.py` kandidaten (dagens bot + ms6) · `measure.py` kampene · `summary.py` parret tabell (trenger full logg fra `measure.py`) · `orders.py` ordre- og turanalyse · `timing.py` svartid · `results/` poeng per kamp.
