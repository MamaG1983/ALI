# Kan boten lære sine egne tider?

Forslag 26.12: la boten lære av egen leveringstid og forutse når hver bil blir ledig. **Ranked-boten er uendret.**

## Hvor mye bommer tidene i dag?

`time_error.py`, ranked-boten i alle seter, seed 3401, 55 butikker i alle sju byene. Snitt av bommen i tikk, uten fortegn:

| Tid | Antall | I dag | Fast korreksjon | Lært i kampen (beste av fire læringstakter) |
|---|---:|---:|---:|---:|
| Siste kunde → kaia | 3 162 | 0,57 | 0,57 | 0,57 |
| Hele turen | 3 169 | 1,99 | 1,43 | 1,54 |
| Siste krav → avgang | 3 282 | 5,20 | 4,81 | 4,88 |

Boten vet allerede når en bil er hjemme. Læring er ikke bedre enn et fast tall. Det usikre er lastingen, og den bommen er nesten bare støy.

## Test i spill: krav låst før kjøring

To kandidater, én om gangen mot ranked-boten (`base`), samme seeds:

- `P+learn1`: retter laste- og turtid etter egne turer, fra start på snittene fra de første 46 butikkene (−3,0 og +1,8 tikk).
- `P+eta1`: regner lastetiden fra hvor robotene står. Ga +350 ± 265 (10 par) mot den forrige ranked-boten, aldri fulgt opp.

1. **Sortering**, seeds 3411–3412: blandet liga i sju byer (14 par) og åtte kopier av ranked-boten i fem byer (10 par).
   Går videre bare med minst +150 i snitt over de 24 parene.
2. **Bekreftelse** på nye seeds (3421 og oppover): minst +300, minst 2 standardfeil, ikke negativ i noen lobby.
   Ingen par mer enn 30 % under ranked-boten uten at kampen er undersøkt.

## Resultat 26.12: begge strøk i sorteringen

72 kamper, 24 par per kandidat. Hvert par står i `time_pairs.csv`.

| Lobby | Par | `learn1` | `eta1` |
|---|---:|---:|---:|
| Blandet, 8 spillere | 10 | +125 ± 207 | −481 ± 298 |
| Blandet, 5 spillere | 4 | +115 ± 555 | +89 ± 528 |
| Kopier, 9 spillere | 10 | −38 ± 243 | +8 ± 331 |
| **Alle** | **24** | **+55 ± 154** | **−182 ± 203** |
| 95 % intervall for snittet | | −247 til +337 | −558 til +224 |
| Bedre i | | 14 av 24 | 8 av 24 |
| Leverte ordrer | | 176,5 → 177,2 | 176,5 → 175,4 |

Ingen nådde +150, så bekreftelsen er ikke kjørt. En liten gevinst av `learn1` er ikke utelukket, men den er heller ikke påvist.
Den forrige målingen av `eta1` (+350 ± 265) holdt ikke.

## Er lastetid fra robotposisjoner mer presis? (låst før kjøring 26.12)

`eta1` ble bare målt i poeng, aldri i presisjon. Den bruker dessuten faktisk avstand bare for roboter som har en oppgave.
`load_error.py` skriver ned tre anslag i samme øyeblikk i ranked-botens egne kamper, uten å endre spillet: `now` (dagens),
`eta1` og `walk` (hver robot følges fra der den står, gjennom oppgaven og videre til neste varer).
Fasit er når alle ordrene i bilens kø på det tidspunktet er lastet.

- Seed 3601 gir den faste korreksjonen (snittbommen), seed 3602 er testen. Alle sju byer, alle seter.
- **Klart mer presis** = snittbommen uten fortegn er minst 20 % lavere enn for `now` etter fast korreksjon, i alt og i minst fem byer.
- En regresjon på alle tallene boten har, viser omtrent hvor mye som i det hele tatt kan forutses. Den er bare til diagnose.
- Klart mer presis `walk` gir en ny kandidat til sortering. Ellers legges lastetid bort.

### Resultat 26.12: mer presist, men under grensen

14 kamper, 6 742 anslag til korreksjonen og 6 665 i testen. Snittbom i tikk etter fast korreksjon (`load_error_report.py`):

| | `now` | `eta1` | `walk` | regresjon |
|---|---:|---:|---:|---:|
| Alle | 3,82 | 3,46 (−10 %) | 3,13 (−18 %) | 2,80 (−27 %) |
| Bilen står ved kaia | 3,91 | 3,75 (−4 %) | 3,28 (−16 %) | 2,83 (−28 %) |
| Bilen er på vei hjem | 3,67 | 2,96 (−19 %) | 2,87 (−22 %) | 2,75 (−25 %) |

`walk` er bedre enn `now` i 54 av 55 butikker, men bare tre av sju byer (Bergen, Grimstad, Molde) når 20 %. **Kravet er ikke nådd**, og lastetid legges bort.
Gevinsten er 0,7 tikk per anslag. `eta1` var også mer presis enn dagens og ga ikke poeng (−182 ± 203).
Den gamle bommen på 5,2 tikk målte noe annet: siste krav → avgang, ikke når varene er lastet.
