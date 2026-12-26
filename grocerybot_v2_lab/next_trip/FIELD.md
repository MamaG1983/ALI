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
