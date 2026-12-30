# order_value: hvilke ordre lønner det seg å ta?

Ranked-boten og hash-låsen er **ikke** endret av denne mappen. Alle tall er parede, full motor, 600 tick.

## Svar

1. **Ikke vær kresen.** Høyere kjørekostnad eller varekostnad gir litt mer per ordre, men færre ordre og færre poeng.
2. **Dagens innstillinger er omtrent riktige.** lam 5,5 er like god som 7; 8,5 og 10 er klart dårligere.
3. **Flerstart (`ms6`) er IKKE godkjent.** Boten bygger turen fra de seks beste startordrene og velger best total. Den besto testene her, men ikke den uavhengige kontrollen (se under). Skal ikke tas i bruk.

## Uavhengig kontroll av ms6 (kontrolløkta, 24.12, seeds 701–706, blandet liga)

Krav låst på forhånd: minst +300 og minst 2 SE, ikke dårligere med verken 5 eller 9 spillere. **Ikke bestått.**

| Lobby | Par | Forskjell | SE | Bedre |
|---|---:|---:|---:|---:|
| 5 spillere | 35 | +642 | 114 | 29 |
| 9 spillere | 30 | −231 | 216 | 16 |
| **Samlet** | **65** | **+239** | **128** | **45** |

Med 9 spillere økte tapte kappløp 132 → 166 og uleverte ordre 2,97 → 4,47. Verste tap: −3 574.
Økta som eier ranked-boten målte +248 (SE 235, 20 par) med 9 spillere i Trondheim og Tromsø, blandet liga, seeds 1421–1430.

**Hvorfor testene her viste mer:** 9-spillerlobbyene her er bare kopier av dagens bot. Mot ulike motstandere forsvant gevinsten.
Gevinsten med 5 spillere er en delgruppe sett etterpå. Den trenger en egen, låst test på nye seeds før den kan brukes.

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

## Byene fra ranked (9 spillere, nye seeds 1021–1030)

| By | Par | Forskjell | SE | Bedre | Plass, dagens → ms6 | Tapte kappløp, dagens → ms6 |
|---|---:|---:|---:|---:|---:|---:|
| Trondheim | 10 | +309 | 200 | 7 | 4,90 → 4,40 | 265 → 352 |
| Tromsø | 10 | +652 | 153 | 10 | 5,90 → 5,00 | 218 → 274 |
| Bodø | 10 | +180 | 149 | 6 | 5,80 → 5,20 | 330 → 443 |
| **Samlet** | **30** | **+380** | **101** | **23** | 5,53 → 4,87 | 271 → 356 |

Dagens bot tapte 170–338 kappløp i Trondheim, så 333 (ranked 24.12 kl. 19) kan oppstå mot like raske boter.
ms6 taper flere kappløp og får likevel flere poeng: antall tapte kappløp er ikke et mål i seg selv.

## Annen kandidat målt her: `now` (gren `claude/depart-now`, sha256 a0ea4c58…)

Bilen drar straks alt er lastet, i stedet for å vente opptil 5 tick. Samme kopiliga, 9 spillere, seeds 1031–1040.
**Ikke bekreftet:** under kravet (+300 og 2 SE).

| By | Par | Forskjell | SE | Bedre | Turer | Ordre per tur |
|---|---:|---:|---:|---:|---:|---:|
| Trondheim | 10 | +200 | 255 | 5 | 46,5 → 60,3 | 3,61 → 2,83 |
| Tromsø | 10 | +263 | 302 | 5 | 49,0 → 62,4 | 3,37 → 2,68 |
| Bodø | 10 | +162 | 197 | 5 | 51,0 → 68,6 | 3,28 → 2,46 |
| **Samlet** | **30** | **+208** | **142** | **15** | 48,8 → 63,8 | 3,42 → 2,66 |

## Forbehold

- 9-spillerlobbyene er kopier av dagens bot, ikke de ekte motstanderne.
- Kampene ble spilt på bot-versjonen før DIAG-endringen i PR 35. Den endringen logger bare.

## Filer

`town_ai_flerstart.py` kandidaten (dagens bot + ms6) · `measure.py` kampene · `summary.py` parret tabell (trenger full logg fra `measure.py`) · `orders.py` ordre- og turanalyse · `towns.py` tabell per by · `timing.py` svartid · `results/` poeng per kamp.
