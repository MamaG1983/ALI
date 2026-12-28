# Uavhengig kontroll av lastekandidaten (PR #49), 27.12.2026

**Dom: bestått på krav 1–4.** Dette er ikke en godkjenning. Bare brukeren godkjenner bytte, merge og nettkamper.

Kandidat: `loading_ceiling/town_ai.py`, sha256 `585110e8…`, hentet uendret. Sammenlignet med ranked-boten `f1e279ac…`.
Planene (`bekreft/planer/lasting-kontroll/plan.json` og `v6_plan.json`) ble pushet før kampene, med egne, tilfeldige seeds.
Alle par teller, og ingenting er lagt til etterpå.

| Krav | Par | Differanse | SE over 0 | Bedre i | Levert i tide | Uleverte | Utfall |
|---|---:|---:|---:|---:|---:|---:|---|
| 1. Kopier samlet | 58 | +497 ± 111 | 4,5 | 37 | 91,3 → 93,0 % | 3,0 → 2,6 | bestått |
| – 9 spillere | 30 | +510 ± 159 | 3,2 | 19 | | | ikke under 0 |
| – 5 spillere | 28 | +484 ± 157 | 3,1 | 18 | | | ikke under 0 |
| 2. Blandet liga | 28 | +650 ± 181 | 3,6 | 21 | 86,5 → 89,2 % | 3,7 → 3,7 | bestått |
| 3. Omvendt test | 28 | +259 ± 151 | 1,7 | 21 | 91,7 → 93,6 % | 2,9 → 2,0 | bestått |
| 4. v6 i alle rivalplassene | 28 | +612 ± 190 | 3,2 | 21 | 88,3 → 90,7 % | 3,6 → 2,6 | bestått |

v6 (`787eaab2…`) meldte ingen feil i de 56 kampene. Filen ligger ikke i repoet.

## Kodegjennomgang
- Bare gangen til robotene (`floor` og hjelpefunksjonene) er endret. Krav, ruter og avganger er like.
- Ingen ulovlig informasjon: planleggingen bruker egne roboter, egne biler og butikkartet.
- Tilfeldigheten er sådd med tikken. To kjøringer av samme kamp med ulik `PYTHONHASHSEED` ga identiske handlinger.
- Ingen robothandlinger ble avvist av motoren i ni egne kamper.

## Svartid (ekte budsjett, egne seeds, med 2–4 kamper samtidig på maskinen)

| | Median | Tregeste tikk per kamp |
|---|---:|---:|
| Dagens bot, 5 kamper | 3–4 ms | 134–449 ms |
| Kandidaten, 8 kamper | 30–44 ms | 162–602 ms |

Vinduet er minst 750 ms. Planleggingen har ingen egen tidsgrense.

**Rettelse, samme kveld:** de høye toppene kommer fra målingen, ikke boten. Simulatoren og rivalene lå i samme prosess, og Pythons
søppeltømming av alt dette minnet tok opptil 906 ms. Når den tilfeldigvis traff botens tikk, så det ut som treghet (Bergen 81003: 383 av 439 ms).
Uten søppeltømmingen var verste tikk 155–189 ms i tre kamper. Actions-maskinen hadde 0 bommede tikk i 14 kamper (kjøring 52153156167, `ff14eae`).

## Bytte-PR #55, commit `b02aaa5`
- `town_ai.py` (`ab8a3132…`) er byte for byte lik min egen fletting av kandidaten inn i dagens fil (`74c4fda0…`, med #50 og #53).
- Identiske handlinger og poeng som den testede kandidaten i tre kamper med loggingen på: Tromsø 81001, Molde 81002 og Bergen 81003.

## Svakheter
- **Omvendt test er ikke påvist over 0** (1,7 SE). Bruker alle kandidaten, kan gevinsten være liten. Bot-økta fikk +74 ± 169.
- Verste par var −1 905 (Bodø, omvendt test), −1 467 (Tromsø, omvendt test) og −1 305 (Bodø, blandet liga). Enkeltkamper er fortsatt støy.
- Tallene per by i `V6.md` bygger på fire par hver og sier lite.
- Motstanderne er våre egne varianter, ReferenceBot og v6. v6 er svakere enn ranked-boten. Toppen i ranked er ikke testet.

## Før et eventuelt bytte
- #50 kom etter at planen ble låst og la til en loggelinje i ranked-boten (`6231baa7…`). Den endrer bare `Diag`, så målingen gjelder fortsatt.
- **Kandidatfilen skal ikke kopieres rett inn**, for da forsvinner #50. Flett endringen inn i dagens fil, vis at den spiller identisk med `585110e8…` på faste seeds, og oppdater hash-låsen i samme PR.
- Følg med på tapte tikk i de første ranked-kampene.
