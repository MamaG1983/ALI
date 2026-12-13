# Grocery Bot v2: flåtebot (`ai_fleet.py`)

Offisiell CLI `0.1.0+58ced8f65bec`, protokoll `grocerybot.v2`, engine `grocerybot-v2.11`, Medium.
Alt kjørt offline. Ingen API-nøkkel og ingen ranked-kamper.

## Hva boten gjør
- Bruker alle 5 lastebiler og alle 20 roboter.
- **Samler ordrer:** inntil 5 per tur. Den første ordren velges etter poeng per tidsenhet. Deretter legges det til ordrer som gir lite ekstra kjøring (ALPHA 0,5).
- **Fyller på:** en lastebil som fortsatt plukkes til, kan ta en nær ordre til, så lenge den gir minst 1,5 × poeng per tid for turen (TOPUP_ALPHA).
- **Robotene deler jobbene dynamisk:** hver robot henter inntil 3 varer til én lastebil, med nærmeste hylle først. Ledige roboter parkerer nederst i butikken. Roboter som har varer til en lastebil som er ute, venter unna toppkorridoren. Roboter som står fast tar et tilfeldig sidesteg.
- **Raske ruter:** Dijkstra på reisetid med fartsgrenser, by-kalibrering, trafikk og stengte veier. Rutene sendes ved hvert nytt mål og når trafikken endrer seg.
- **Stoppe-rekkefølge:** alle rekkefølger prøves (opptil 5! = 120), og den som gir mest poeng etter forsinkelsestrekk velges.
- **Tar ikke ordrer** som ikke rekker å bli levert før kampslutt.
- **Sikringer for ranked:** et unntak i en runde gir en tom handlingsliste i stedet for at boten krasjer. Hvis tidsbruken på å ta ordrer passerer 0,35 s, utsettes resten til neste runde. Maks 40 kandidater vurderes per tur.

Bare standardbiblioteket. Justerbare parametere ligger i miljøvariabler (`GB_BATCH`, `GB_ALPHA`, `GB_TOPUP`, `GB_TOPUP_ALPHA`, `GB_ROUTES` m.fl.).

## Resultater

### Justering (Kongsberg, seeds 1–5)
| Versjon | Snitt |
|---|---:|
| Startbot | 1 017 |
| To-lagsbot (zip) | 2 733 |
| Referanse | 8 855 |
| Flåte uten påfylling | 16 650 |
| Flåte med påfylling (1,5) | 18 028 |

Hvor mange ordrer som samles per tur og når de samles, betydde lite: alle varianter med 4–5 ordrer lå på 16,2–16,9k, mens samme oppsett varierte med ±500 mellom seeds. Derfor ble standardverdiene beholdt. Maks 3 ordrer per tur er tydelig dårligere (~15,7k).

### Kontroll på data som ikke ble brukt til justering (26 kamper)
| By | Seeds | Uten påfylling | Med påfylling | Referanse |
|---|---|---:|---:|---:|
| Kongsberg | 6–10 | 16 988 | 17 894 | 9 009 |
| Bergen | 0–2 | 13 384 | 13 225 | 7 825 |
| Bodø | 0–2 | 16 247 | 16 930 | 8 590 |
| Grimstad | 0–2 | 15 801 | 16 171 | 8 307 |
| Molde | 0–2 | 15 471 | 15 889 | 8 413 |
| Oslo | 0–2 | 14 038 | 14 272 | 8 897 |
| Tromsø | 0–2 | 14 687 | 15 375 | 8 442 |
| Trondheim | 0–2 | 15 732 | 15 988 | 8 604 |
| **Alle** | | **15 424** | **15 885** | **8 549** |

- Boten slo referansen i 26 av 26 kamper.
- Påfylling ga +3 % på disse nye dataene, mot +8 % på justeringsseedene, og var bedre i 18 av 26 kamper. Gevinsten er reell, men mindre enn justeringen antydet.

### Dueller mot referansen (to spillere, nye seeds)
| By, seed | Flåte | Referanse | Forhold |
|---|---:|---:|---:|
| Kongsberg 11 | 19 961 | 9 065 | 2,20 |
| Kongsberg 12 | 18 915 | 8 948 | 2,11 |
| Bergen 5 | 16 120 | 8 581 | 1,88 |
| Bodø 5 | 17 379 | 9 970 | 1,74 |
| Grimstad 5 | 19 095 | 8 363 | 2,28 |
| Molde 5 | 18 379 | 9 435 | 1,95 |
| Oslo 5 | 14 533 | 8 969 | 1,62 |
| Tromsø 5 | 18 685 | 8 630 | 2,17 |
| Trondheim 5 | 18 659 | 9 060 | 2,06 |

- Boten vant 9 av 9 dueller.
- Ingen runder ble tapt. Tregeste runde tok 300 ms (Oslo, med tre kamper kjørt samtidig). Grensen er 750–1000 ms.
- Boten tapte 4–12 ordrer per kamp til referansen fordi begge prøvde å ta samme ordre.

## Begrensninger
- **Lobbyer med mer enn 2 spillere er ikke testet.** Offline-verktøyet støtter maks 2 spillere. Ranked har opptil 10.
- **Andre deltakeres boter er ukjente.** At boten slår referansen, betyr ikke at den kommer på topp 3.
- **Bergen og Oslo er svakest**, sannsynligvis på grunn av lengre kjøreavstander.
- **3–8 ordrer per kamp blir tatt, men ikke levert** (−50 poeng hver), mest mot slutten. Det er en kjent forbedring.
- Rundt 60 % av leveringene er sene, men det koster bare noen få prosent av poengene.

## Kjøre
```sh
cd grocerybot/v2_fleet
python3 -m unittest -v test_fleet
grocerybot benchmark --difficulty medium --seeds 1-5 --baseline reference
grocerybot practice --difficulty medium --seed 7 --opponent reference
```
