# robot_traffic: trafikkstyring for robotene i butikken (kandidat, ikke ranked)

Ranked-boten og `.github/ranked-bot.sha256` er ikke endret. Kandidaten er `town_ai.py` i denne mappa,
bygget på ranked-boten fra `4c61071`. Hele forskjellen står i `changes.diff`.

**Status: holdout-testen pågår. Resultatene legges inn når den er ferdig.**

## Kjøring
`ENGINE` må peke på `grocerybot.pyz` 0.1.0 pakket ut, med bykartene i `public/data/towns`.

    ENGINE=... PYTHONHASHSEED=0 python3 floor.py base,cand 3
    ENGINE=... PYTHONHASHSEED=0 python3 measure.py ut.jsonl 961,962 all base,cand 5
    python3 summary.py ut.jsonl
