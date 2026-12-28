# grocerybot_v2_lab: lokale forsøk (ikke ranked)

GitHub Actions spiller `grocerybot_v2_town/town_ai.py`. Ingenting i denne mappa brukes i ranked.

## fleet_shop/: egen bot bygget fra startboten

Svakere enn ranked-boten før byttet 28.12 (−673 ± 278, 28 par i kopiligaen). Se `fleet_shop/README.md`.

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

Bygget på ranked-boten slik den er nå (`lam` 5,5). 7 rangerte byer mot reference, 5 % tapte svar:

| Seeds | Uten plan | Med plan | Forskjell |
|---|---:|---:|---:|
| 11, 12 (14 kamper) | 20 055 | 20 007 | −48 |
| 13, 14 (14 kamper) | 19 061 | 19 423 | +362 |
| 11, 12 på `lam` 7-versjonen | 19 652 | 20 080 | +428 |

Uten tapte svar er boten identisk (11, 12: 20 268 begge). Tapte svar koster 200–1 200
poeng ved 5 %, og planen henter i snitt inn rundt 250 av dem, men med stor spredning.
Gevinsten finnes bare hvis svar faktisk går tapt i ranked, og det vet vi ikke ennå.

## Selvspill, grunnlinje

Ranked-boten mot 4 kopier av seg selv, seed 11, 7 byer: snitt 18 681, snittplassering
3,71, 1 seier av 7. Med like boter avgjøres plasseringen mye av hvor butikken ligger i
byen. Sammenlign derfor alltid en kandidat med grunnlinjen på de samme byene og seedene.
