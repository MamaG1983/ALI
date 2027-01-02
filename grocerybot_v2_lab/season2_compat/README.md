# Season 2: klientpinne og claim-budsjett

Dette er en teknisk kompatibilitetsendring bygget på dagens godkjente MamaG,
commit `9985feb500a5851d208d88895e5a6774e3ab335a`. Ikke en strategi- eller ranked-godkjenning.

- CLI er låst til `0.1.0+18eea09b000d`, motor `grocerybot-s2.0`.
- SHA-256: `97f89071fe36f8571e3164bbf4a2cbd04aad758aa112a62a73beb904fb0267aa`.
- `season = 1` velger den offisielle kompatibilitetshjelpen på **Season 2-motoren**.
  Den skaffer sjåfører og skjuler Flyers/Rovers; den bytter ikke motoren til Season 1.
- Planleggeren deler `rules.max_claims_per_tick` mellom lastebilene. Hver batch
  begrenses av resterende budsjett før den vokser. Bare claims som faktisk sendes,
  bruker budsjettet. Roboter og ruting kjører også når budsjettet er brukt opp.
- Roboter får fortsatt oppgaver fra bekreftede ordrekøer, ikke fra ubekreftede claims.
  Ny test dekker dette. Det er ikke påvist at originalen plukket for ubekreftede claims.
- Budvalg, sjåførstrategi og bruk av Flyers/Rovers endres ikke.

## Kontroll

8 nye stdlib-tester består: global grense, begrenset batchvekst, køkapasitet,
nullstilling per tick, uendret state, null budsjett med eksisterende arbeid,
avviste batchforslag uten budsjettbruk og eldre regelsett. Testene inkluderer
også at åpne claims ikke lager plukkeoppgaver. De vanlige skripttestene (23),
bekreftelsesverktøyets tester (8), hook-testene (14), kompilering og hash-lås består.
Skripttestene bruker falsk ranked-klient; ingen nettkamp startes.

Åpningskontroll: Oslo, medium, seeds 202701–202704, to spillere med byttede startplasser.
Åtte åpningsstates, samme motor og kompatibilitetshjelp for begge. Før: 39
claim-grenseavvisninger samlet. Etter: 0, og aldri mer enn 10 claims i et svar.
Dette er kjente regresjonsfrø, ikke et blindt strategisett.

## Parvis lokal practice

Oslo, medium, Season 2, seed **202701**, 600 ticks, mot samme innebygde reference.
Dagens MamaG og arbeidsgrenen kjøres hver sin gang på samme oppsett. Dette er en
før/etter-diagnose, ikke en stor scorebenchmark eller en kopiliga.

| Mål | Dagens MamaG | Arbeidsgrenen |
|---|---:|---:|
| Poeng | 13 557 | 13 557 |
| Leveranser | 77 | 77 |
| Levert i tide | 71 | 71 |
| Uleverte ved slutt | 0 | 0 |
| Tapte ticks | 0 | 0 |
| Claim-grenseavvisninger | 5 | 0 |
| Kollisjonsavvisninger | 6 | 6 |
| Tapte lovlige ordrebud | 3 | 3 |
| Sjåføravganger via kompatibilitetshjelpen | 37 | 37 |

Ingen protokollfeil eller krasj er observert. Ingen poenggevinst påvises i dette paret.
Begge har fem kollisjoner i botens egne handlinger og én i en handling lagt til av
sjåførhjelpen. Tapte lovlige bud skilles fra ugyldige handlinger. Kollisjonene er
ikke rettet i denne endringen og blokkerer fortsatt den strenge null-avvisning-porten.
Derfor er ingen større benchmark eller byttegodkjenning gjort.

CLI-ens egne `Bot`/`OldBot`, `Match` og `practice` brukes. Et lokalt observasjonsskript
måler svartid og leser raw-rejections/action-indekser; det endrer ikke beslutninger
eller regler. Python 3.12.14. Samme konfigurasjonsstyrte kompatibilitetsmodus for begge.
Denne testen bruker ikke brukerens ukjente kveldseed og påstår ikke å gjenskape 12 068.

```sh
python3 -m unittest discover -s grocerybot_v2_town
python3 -m unittest discover -s .github/scripts
python3 -m unittest discover grocerybot_v2_lab/bekreft
python3 .claude/hooks/test_protect_ranked.py
sha256sum --check .github/ranked-bot.sha256
# Fra hver botmappe, med samme nye CLI og uten API-nøkkel:
python3 /path/to/grocerybot.pyz practice --town oslo --difficulty medium \
  --season 2 --seed 202701 --opponent reference --json --report report.json
```

Ingen ranked-kjøring, workflow-dispatch, merge eller endring av standardgrenen inngår.
CLI-pinne, botfil, kompatibilitetsvalg og oppdatert hash-lås foreslås kun i arbeidsgrenen.
