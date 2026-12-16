# grocerybot_v2_lab: lokale forsøk (ikke ranked)

GitHub Actions spiller `grocerybot_v2_town/town_ai.py`. Ingenting i denne mappa brukes i ranked.

## harness.py

Spiller Policy-boter (town_ai-stil) i prosess med motoren fra `grocerybot.pyz` 0.1.0.
Krever at pyz er pakket ut og at byenes `map.json` ligger i `public/data/towns/<by>/`
(stien `PYZ` øverst i fila må peke dit). Kjør med `PYTHONHASHSEED=0`.

```
python3 harness.py BOT.py seeds=11,12 [towns=all] [opp=reference|STI_TIL_BOT.py] [nopp=4] [drop=0.05] [v=1]
```

- `opp=STI nopp=4`: selvspill, lobby med 5 spillere der motstanderne er kopier av en bot.
- `drop=p`: hvert svar fra boten går tapt med sannsynlighet p. Serveren spiller da neste
  liste fra `plan`, slik protokollen beskriver.
- Utskriften viser snitt, dårligste, beste motstander, snittplassering og antall seire.

## town_ai_plan.py: `plan` som reserve ved tidsavbrudd

Samme som ranked-boten, men hvert svar har med `plan`: robotenes flyttinger fra denne
ticken gjentatt i 2 ticks (`TA_PLAN`). Går et svar tapt, fortsetter robotene samme vei
i stedet for å stå stille. Ugyldige flyttinger avvises av serveren. Endringen: `plan.diff`.

7 rangerte byer, seeds 11 og 12, mot reference (14 kamper):

| | Ingen tapte svar | 5 % tapte svar |
|---|---:|---:|
| Ranked-boten | 20 324 | 19 652 |
| Med plan | 20 324 (identisk) | **20 080** |

Planen henter inn 64 % av tapet og endrer ingenting når alle svar kommer frem.

## Selvspill, grunnlinje

Ranked-boten mot 4 kopier av seg selv, seed 11, 7 byer: snitt 18 681, snittplassering
3,71, 1 seier av 7. Med like boter avgjøres plasseringen mye av hvor butikken ligger i
byen. Sammenlign derfor alltid en kandidat med grunnlinjen på de samme byene og seedene.
