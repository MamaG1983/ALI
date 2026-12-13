# Grocery Bot v2 – offline grunnlinje (2026-12-09)

Kun offline. Ingen API-nøkkel, ingen ranked, ingen ny botkode. ALI-repoet er ikke endret.

## Verktøy
- CLI: `grocerybot 0.1.0+58ced8f65bec`
- grocerybot.pyz sha256: `974111109173084a99ad628aba794b55d9f0e6967f1af8d8ec11817010da719d` (stemmer med install.sh)
- Installasjonsskriptet ble lest før det kjørte: det laster ned én .pyz, sjekker sha256 og skriver en launcher i `~/.local/bin`. Ingen sudo, ingen endringer i shell-profilen.
- Prosjekt: `grocerybot init gb2-baseline`, laget utenfor ALI (uendret startbot `ai.py`)
- Python 3, Linux-container

## Benchmark: Medium, by kongsberg (standard), seeds 1–10, 600 runder
Kommando: `grocerybot benchmark --difficulty medium --seeds 1-10 --baseline reference --save starter_vs_ref_s1-10 --json`

| seed | startbot | lev. | i tide | tilfr. | referanse | lev. | i tide | tilfr. |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 991 | 7 | 7 | 88 | 8811 | 72 | 41 | 88 |
| 2 | 956 | 7 | 7 | 88 | 9274 | 76 | 35 | 89 |
| 3 | 1048 | 8 | 8 | 89 | 9070 | 72 | 36 | 91 |
| 4 | 1021 | 7 | 6 | 99 | 8308 | 68 | 25 | 87 |
| 5 | 1068 | 7 | 7 | 100 | 8814 | 69 | 34 | 93 |
| 6 | 991 | 7 | 7 | 88 | 8729 | 71 | 30 | 91 |
| 7 | 1107 | 8 | 8 | 89 | 9197 | 75 | 34 | 91 |
| 8 | 1040 | 8 | 7 | 89 | 9106 | 72 | 34 | 90 |
| 9 | 977 | 7 | 7 | 88 | 8997 | 75 | 36 | 89 |
| 10 | 1141 | 9 | 8 | 90 | 9016 | 73 | 35 | 90 |

- Startbot: snitt 1034, standardavvik 59, spenn 956–1141. 0 tapte runder, ingen krasj.
- Referanse: snitt 8932, standardavvik 280, spenn 8308–9274.
- Determinisme: seeds 1–5 ble kjørt to ganger og ga identiske poeng.

## Practice (to spillere mot hverandre): Medium, seed 1, motstander = referanse
`grocerybot practice --difficulty medium --seed 1 --opponent reference --report practice_s1.json`
- Referanse 9961 poeng, 84 levert (40 i tide)
- Startbot 1147 poeng, 9 levert (9 i tide), 0 tapte runder
- Med to spillere scorer begge høyere enn i solo-benchmark på samme seed (991 → 1147 og 8811 → 9961). Med andre ord: solo og to spillere er ikke samme mål.

## Begrensninger
- Ranked spilles i en tilfeldig kvalifiseringsby (Bergen, Bodø, Grimstad, Molde, Oslo, Tromsø, Trondheim) med seed 0 og opptil 10 spillere. Denne grunnlinjen bruker kongsberg og spiller solo/1v1, så den sier ikke hvordan det går i ranked.
## Filer i denne mappen
- `starter_vs_ref_s1-10.json`: benchmark-resultatet. Kan brukes med `grocerybot benchmark --compare` hvis den legges i `.grocerybot-v2/benchmarks/`.
- `practice_s1.json`: rapport fra practice-kampen.
- Startboten og `BOT_PROTOCOL.md` er ikke kopiert inn. Begge lages på nytt med `grocerybot init` med samme CLI-versjon.
