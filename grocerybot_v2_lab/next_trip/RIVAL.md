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

## Resultat 26.12

156 kamper uten feil fra boten hans. Hvert sete står i `rival_pairs.csv`.

**1. Nei, den er klart svakere enn ranked-boten.** `osk` minus ranked-boten i samme sete:

| Lobby | Par | Diff | Bedre i | Leverte | Turer |
|---|---:|---:|---:|---:|---:|
| Blandet liga | 21 | −1 810 ± 221 | 1 | 186,5 → 171,5 | 49,6 → 40,9 |
| Kopier av ranked-boten | 15 | −1 404 ± 357 | 3 | 168,6 → 154,9 | 58,6 → 40,1 |
| Felt av bare `osk` | 21 | −973 ± 273 | 4 | 171,3 → 161,9 | 51,6 → 41,3 |

Poeng per levering er like. Forskjellen er antall leveringer, og rundt halvparten eller mer kommer i de første 200 tikkene.
Boten hans har færre uleverte ordrer på slutten (1,0–2,0 mot 2,2–3,6 per kamp).

**2. Ja, byttet til «mindre kresen» holder:** +565 ± 251 mot `00522e0` i feltet av `osk` (21 par). 9 spillere +802 ± 319, 5 spillere −25 ± 269.
Kontrolløkta fikk +907 ± 148 over 41 par.

**3. `trip-240` er nøytral her:** +22 ± 161 (21 par). Den er fortsatt forkastet på grunn av blandet liga.

Boten hans er brukt til diagnose. Ingen kandidat er valgt eller tunet mot den.
