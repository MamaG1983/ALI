# Test mot en bot vi ikke har laget selv

Motstander: den åpne boten i `github.com/Oskar-Strand/grocerybot` (MIT), v6, `ai.py` med sha256 `787eaab2…`.
Den kjøres bare i den lokale simulatoren, uten nett. Koden er ikke kopiert hit. **Ranked-boten (`3f20980f`) er uendret.**

## Spørsmål, låst før kjøring (seeds 3441–3443)

1. **Er den bedre enn vår?** Vi bytter én bot i samme sete, `osk` mot ranked-boten, i tre lobbyer: blandet liga (sju byer),
   åtte kopier av ranked-boten (fem byer) og et felt av bare `osk` (sju byer). Den er bedre bare hvis den vinner med minst 2 standardfeil
   i minst to av tre lobbyer og ikke taper i den tredje.
2. **Holder bytte til «mindre kresen» mot fremmede rivaler?** I feltet av `osk`: ranked-boten mot den forrige (`00522e0`).
3. **Er «enda mindre kresen» (`trip-240`) fortsatt dårlig der?** Samme felt, mot ranked-boten.

Er noe klart bedre hos `osk`, ser vi på hvor i kampen forskjellen oppstår før noe bygges. Ingenting herfra går rett til ranked.
