# Enda mindre kresen: ekte gevinst eller nisje?

Prosjektleder-økta fant 26.12 at boten vinner mot åtte kopier av seg selv når den godtar svakere førsteordre
(`min_trip` −80 → −240: +853 ± 299, 10 par, seeds 1701–1702). Kandidaten kan ha vunnet bare fordi den tar ordrer
som kopiene lar ligge. I ranked er rivalene andres boter. **Ranked-boten (`3f20980f`) er uendret.**

Kandidater, bare tall i `town_ai.py`: `trip-240`, `trip-400` og `trip-240+gain-20` (`min_gain` 0 → −20).

## Spørsmål og regler, låst før kjøring

1. **Blandet liga**, seeds 3421–3424, sju byer, 28 par per kandidat mot ranked-boten. Kandidaten faller hvis snittet er negativt.
2. **Felt-test**, seeds 3431–3433, 9 spillere i fem byer, 15 par per kandidat. Alle rivalene er kopier av kandidaten.
   Vi bytter én bot i samme sete: kandidat mot ranked-bot. Vinner kandidaten også her med minst 2 standardfeil, er det ikke
   bare en nisje. Vinner ranked-boten, er gevinsten en nisje som forsvinner når flere spiller slik.

Dette er ikke en godkjenning. Bytte krever fortsatt bekreftelse på nye seeds, uavhengig kontroll og brukerens ja.

## Resultat 26.12: en nisje, alle tre faller

202 kamper. Kandidat minus ranked-bot i samme sete. Hvert par står i `field_pairs.csv`.

| | `trip-240` | `trip-400` | `trip-240+gain-20` |
|---|---:|---:|---:|
| Blandet, 8 spillere (20 par) | −708 ± 248 | −867 ± 240 | −887 ± 280 |
| Blandet, 5 spillere (8 par) | −546 ± 304 | −603 ± 289 | −1 080 ± 376 |
| **Blandet, alle (28 par)** | **−662 ± 195** | **−792 ± 189** | **−942 ± 224** |
| Bedre i, blandet | 11 | 5 | 6 |
| **Felt av kandidatens egne kopier (15 par)** | **−113 ± 288** | **+33 ± 202** | **+313 ± 222** |
| Uleverte ordrer per kamp, blandet | 4,1 → 7,0 | 4,1 → 6,6 | 4,1 → 6,4 |

- Mot blandede motstandere taper alle tre klart. Regel 1 er brutt.
- I et felt av like lite kresne boter er det ingen påvist fordel. Regel 2 er ikke oppfylt.
- Lærdom: en liga med bare kopier av ranked-boten belønner det å være annerledes enn kopiene. Den kan ikke brukes alene
  til å velge hvor kresen boten skal være. Blandet liga må ha vetorett.

## Hvilken liga ligner på ranked?

Ranked-tallene er fra DIAG i åtte kamplogger (17.–25.12). Simulatortallene er dagens ranked-bot i testsetet.

| | Rivalenes krav i samme tikk som ordren kommer | Tapte kappløp for oss | Leverte per spiller |
|---|---:|---:|---:|
| Ranked, 8–9 spillere (7 kamper) | 64–97 %, median 92 % | 63–333, median 104 | 159–166 |
| Blandet liga, 8 spillere | 74 % | 131 | 160 |
| Kopiliga, 9 spillere | 94 % | 258 | 165 |

Ranked varierer og ligger mellom de to ligaene, så en kandidat bør ikke tape i noen av dem. Forbehold: ranked-tallene er stort
sett fra eldre, mer kresne versjoner av boten, som taper færre kappløp. DIAG teller alle krav rivalene vinner, simulatoren bare ordrer som ble levert.
