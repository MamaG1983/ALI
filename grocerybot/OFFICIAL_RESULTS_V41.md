# Offisiell offline-test – 05.11.2026

v4.1 slår v4.0 i gjennomsnitt på alle fem nivåer i `evaluation-v1`. Utvalget er tre scenarioer per nivå og beviser ikke generell eller rangert ytelse. En alvorlig stagnasjon gjenstår på Hard, og Nightmare har fortsatt lange perioder uten leveringer. PR-en beholdes som utkast.

## Testgrunnlag

- Offisiell CLI `0.1.0a1`, regelsett `trucks-5249cb9ed78446a2`.
- Wheel hentet fra grocerybot.no, SHA-256 kontrollert mot installasjonsskriptet: `252f48cb329f755800fba5d95699c9e3b6c1cfe2b131ec8b48f1d9d93be15156`.
- Uendret offisiell CLI kjørte `smoke-v1` og `evaluation-v1` lokalt, med JSON-grensesnitt og egen botprosess per scenario.
- Tre varianter: frosset v4.0, uendret v4.1-kandidat fra PR #1 og samme v4.1 med bare sluttspillfilteret deaktivert.
- Totalt 60 CLI-spill (5 + 15 scenarioer × tre varianter), alle fullført uten rapporterte botfeil. Ni supplerende diagnosespill bruker de samme offisielle `GameSession`- og `BotProcess`-komponentene.
- Kildehashene før og etter testene stemmer; bot.py og bot_v40.py ble ikke endret. Ingen nettspill, kontoinnlogging eller sammenslåing.

## Smoke – ett scenario per nivå

| Nivå | v4.0 | v4.1 | Endring | v4.1 uten sluttspillfilter |
|---|---:|---:|---:|---:|
| Easy | 126,00 | 132,00 | 6,00 | 126,00 |
| Medium | 139,00 | 140,00 | 1,00 | 139,00 |
| Hard | 169,00 | 187,00 | 18,00 | 187,00 |
| Expert | 172,00 | 178,00 | 6,00 | 172,00 |
| Nightmare | 25,00 | 25,00 | 0,00 | 25,00 |

## Evaluation – tre scenarioer per nivå

| Nivå | v4.0 | v4.1 | Endring | v4.1 uten sluttspillfilter |
|---|---:|---:|---:|---:|
| Easy | 121,67 | 122,00 | 0,33 | 121,67 |
| Medium | 155,67 | 157,67 | 2,00 | 155,67 |
| Hard | 124,00 | 124,33 | 0,33 | 124,00 |
| Expert | 127,00 | 172,67 | 45,67 | 170,00 |
| Nightmare | 76,00 | 98,67 | 22,67 | 98,67 |

## Hva testen av sluttspillfilteret viser

På evaluation gir filteret i snitt +0,33 / +2,00 / +0,33 / +2,67 / 0,00 poeng på Easy / Medium / Hard / Expert / Nightmare, sammenlignet med samme kandidat uten filter. På smoke gir det +6 / +1 / 0 / +6 / 0. Den store forbedringen på Expert og Nightmare kommer dermed hovedsakelig fra de øvrige v4.1-rettelsene. Denne testen skiller ikke disse øvrige rettelsene fra hverandre.

## Gjenskapte problemer

| Scenario | v4.0 | v4.1 | Siste poeng i v4.1 | Runder uten nye poeng til slutt |
|---|---:|---:|---:|---:|
| Hard 991/1991 | 7 | 7 | 54 | 246 |
| Expert 317/1317 | 24 | 153 | 289 | 11 |
| Nightmare 101/1101 | 12 | 80 | 306 | 194 |

Hard 991/1991 stopper på 7 poeng etter runde 54 med alle tre varianter. Ingen ordre blir fullført. Diagnosen viser gyldige handlinger og ingen avviste flytt, hentinger eller leveringer, men ingen videre poeng i 246 runder. Øyeblikksbildene viser blant annet tre boter tett etter hverandre ved x=5. Dette peker mot koordinasjon og rutevalg; den konkrete rotårsaken er ennå ikke isolert.

Expert 317/1317 forbedres fra 24 til 153, også uten sluttspillfilter. Nightmare 101/1101 forbedres fra 12 til 80, men stopper fortsatt å score etter runde 306. Dette er lengre perioder uten poeng, ikke påstander om at samtlige boter står stille.

## Tid og feil

- v40: høyeste p95 for ett spill 9.88 ms; 0 rapporterte CLI-botfeil; alle 20 sluttårsaker er `completed`.
- v41: høyeste p95 for ett spill 17.08 ms; 0 rapporterte CLI-botfeil; alle 20 sluttårsaker er `completed`.
- v41-no-endgame: høyeste p95 for ett spill 252.52 ms; 0 rapporterte CLI-botfeil; alle 20 sluttårsaker er `completed`.

Testene bruker CLI-ens uendrede grense på 2 sekunder per svar og 120/300 sekunders spillgrense. Tidsmålingene inkluderer prosesskommunikasjon og påvirkes av vertsmaskinen; noen ablasjonsspill og diagnoser overlappet i tid. Alle spill nådde rundetaket.

## Anbefalt neste endring

Isoler og rett Hard 991/1991 først. Behold det som fast regresjonsscenario, og test deretter om samme rettelse hjelper Nightmare. Ikke juster sluttspillfilteret som forklaring på Nightmare-problemet: denne ablasjonen gir samme Nightmare-poeng med og uten filter. Behold PR som utkast inntil koordinasjonsproblemet er forstått og nye testfrø bekrefter endringen.

## Reproduksjon

Installer den verifiserte offisielle wheel-versjonen i et separat Python-miljø. Fra `grocerybot/`:

```sh
python run_official.py --cli /path/to/venv/bin/grocerybot --python /path/to/venv/bin/python --output results/official-rerun
/path/to/venv/bin/python diagnose_official.py --output results/official-rerun/diagnostics.json
```

Bruk en ny output-mappe; CLI overskriver ikke en eksisterende lagret baseline. JSON-rapportene i `results/official/` er de faktiske CLI-resultatene. `run-metadata.json` oppgir kommandoer, kildehash, wheel og regelsett. `diagnostics.json` inneholder gyldige handlingssummer, øyeblikksbilder hver 50. runde og botens sluttlogg. CLI-rapportenes `source_revision` er den lokale arbeidskopiens git-ID; kildehashene identifiserer de testede botfilene entydig.
