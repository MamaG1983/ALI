# Lastetid: robotene er i veien for hverandre ved kaia

**Ranked-boten er uendret.** Kandidaten er `town_ai.py` i denne mappa, bygget på `f53c182`. Endringene står i `changes.diff`.

## Hva er nytt mot #29, #31, #32 og #43?

#43 målte kø til 1 % av kaitiden. Den tellingen fanget bare roboter som sto stille, ikke omveier.
Her får våre roboter i stedet gå gjennom hverandre (`ceiling.py`, `@ghost`), og alt annet er likt:

| Blandet liga, 14 par, seeds 5002–5003, sju byer | Dagens bot | Uten kollisjoner |
|---|---:|---:|
| Poeng | | **+1 032 ± 245**, bedre i 13 |
| Opphold ved kaia, tikk | 18,2 | 15,8 |

Dette er et tak, ikke en oppnåelig gevinst.

## Testbenk

`bench.py` tar øyeblikksbilder fra ekte kamper (554 fra seed 5004) og lar hver variant laste de samme ordrene fra de samme
robotposisjonene. Standardfeilen er under 0,1 tikk på et halvt minutt.

Hvor trengselen sitter (`zones.py`, kollisjoner opphevet ett område om gangen, annethvert bilde): kaiplassene −0,97 tikk,
plassene ved hyllene −0,33, resten av gulvet −0,73, alt −1,54.

## Kandidaten

Bare `floor` er endret (hvordan robotene går). Krav, lam, fordeling av varer, avganger og ruter er like.

1. Robotene planlegger 6 steg (3 tikk) fram i prioritert rekkefølge (kooperativ A*), med motorens regel om at de flytter i id-rekkefølge.
2. Boten prøver opptil 18 andre rekkefølger og beholder den der bilene blir ferdig lastet først. Tilfeldigheten er sådd med tikken, så samme kamp gir samme spill.
3. Finnes ingen plan, brukes dagens styring.

| Variant (hver tredje av bildene, brukt i utviklingen) | Tikk per bil mot dagens bot |
|---|---:|
| Bare 1, 12 steg | −0,17 ± 0,08 |
| Bare 1, 6 steg | −0,29 ± 0,08 |
| 1 + 8 rekkefølger | −0,66 ± 0,07 |
| **1 + 8 + 10 tilfeldige (valgt)** | **−0,80 ± 0,08** |
| 1 + 8 + 30 tilfeldige | −0,82 ± 0,08 |
| Kømodell ved kaia når varer fordeles | ingen gevinst, tatt ut |
| **Valgt, på 185 bilder som ikke var brukt** | **−0,97 ± 0,08** |

Taket på de siste bildene er −1,95 ± 0,13.

## Sortering: bestått

Regel satt før kjøring: minst +150 over 24 par, seeds 5101–5102.

| Lobby | Par | Diff | Bedre i |
|---|---:|---:|---:|
| Blandet liga, sju byer | 14 | +837 ± 195 | 12 |
| Kopier, 9 spillere, fem byer | 10 | +149 ± 228 | 6 |
| Alle | 24 | +550 ± 161 | 18 |

Opphold ved kaia 20,0 → 17,3 tikk, turer 53,2 → 57,2, levert 173,7 → 178,0, uleverte 3,5 → 2,8.

## Bekreftelse: plan, låst før kjøring (én kjøring, nye seeds)

Kravene er de i `CLAUDE.md`. Kandidat: sha256 `585110e8a6b3f2b5…`.

| Krav | Lobby | Seeds | Par |
|---|---|---|---:|
| 1. Minst +300 og minst 2 SE samlet, ikke under 0 med 5 eller 9 spillere | Kopier, 9 spillere, fem byer | 5201–5206 | 30 |
| | Kopier, 5 spillere, sju byer | 5211–5214 | 28 |
| 2. Ikke under 0 samlet | Blandet liga, sju byer | 5221–5224 | 28 |
| 3. Ikke under 0 samlet | Alle rivaler er kopier av kandidaten, sju byer | 5231–5234 | 28 |

Krav 3 kjøres bare hvis 1 og 2 er bestått. Krav 4 (v6) måles av kontrolløkta. Alle par teller, og ingenting legges til etterpå.

### Resultat 27.12, krav 1 og 2: bestått

| Krav | Par | Diff | Bedre i | Utfall |
|---|---:|---:|---:|---|
| 1. Kopier samlet | 58 | **+374 ± 124** (3,0 SE) | 37 | bestått |
| 9 spillere | 30 | +160 ± 186 | 17 | ikke under 0 |
| 5 spillere | 28 | +604 ± 154 | 20 | ikke under 0 |
| 2. Blandet liga | 28 | **+601 ± 192** | 19 | bestått |

Kopier, 58 par: opphold ved kaia 19,9 → 17,9 tikk, turer 58,5 → 61,6, levert 161,1 → 163,6, uleverte 3,2 → 2,3.
Med 9 spillere er gevinsten ikke påvist alene. Hvert par står i `confirmation_pairs.csv`.

### Resultat 27.12, krav 3 (omvendt test): bestått, men gevinsten er ikke påvist

28 par, alle rivaler er kopier av kandidaten: **+74 ± 169**, bedre i 16. Kravet var at snittet ikke er under 0.
Opphold ved kaia 20,1 → 18,0 tikk, turer 58,2 → 61,8, levert 166,2 → 166,7, uleverte 2,8 → 2,2.
Når alle laster raskere, er det altså lite eller ingenting igjen av fordelen. Det passer med at tilbudet av ordrer er grensen.

### Offisiell klient

Alene på kartet, Trondheim og Oslo, seeds 1–3: **0 tapte tikk** i alle seks kampene. Dette er målt her, ikke på Actions-maskinen.
Poeng mot dagens bot: Trondheim +275, +683, +115. Oslo −154, −30, −1 768. For få kamper til å si noe om styrken.

### Mangler

- Andel levert i tide ble ikke lagret i bekreftelsen, enda `CLAUDE.md` ber om det. Kampene er deterministiske, så tallet kan hentes ved å spille dem om igjen.
- Krav 4 (v6) og den uavhengige kontrollen, som kontrolløkta gjør.
