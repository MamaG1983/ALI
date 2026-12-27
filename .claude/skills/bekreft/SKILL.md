---
name: bekreft
description: Kjør bekreftelsestesten (krav 1–3 i CLAUDE.md) for en kandidat til ranked-boten. Låser kandidat, krav og nye seeds, spiller kampene lokalt og skriver resultattabellen. Bruk når brukeren skriver /bekreft eller ber om å bekrefte en kandidat, ikke til sortering eller tuning.
argument-hint: <kandidat.py> [navn] [--kontroll]
---

# /bekreft

Argumenter: `$ARGUMENTS` (kandidatfil i repoet, eventuelt et kort navn, eventuelt `--kontroll`).
Mangler kandidatfilen og det ikke er klart hvilken som menes, spør brukeren.

Kjør alt fra roten av repoet med `B=grocerybot_v2_lab/bekreft/bekreft.py`.

## 1. Før låsing
- Les `grocerybot_v2_town/KONTROLL.md` og se etter tidligere forsøk på det samme, også i åpne PR-er. Er ideen forkastet før, si det først.
- Si i én setning hva kandidaten endrer (`diff` mot `grocerybot_v2_town/town_ai.py`).
- Kandidaten skal være ferdig sortert og committet på arbeidsgrenen. Stå aldri på ranked-grenen.

## 2. Lås planen
```
python3 $B plan NAVN KANDIDAT.py
```
- Standard er at den omvendte testen er med. `--uten-omvendt "grunn"` brukes bare når endringen ikke kan påvirke hvilke eller hvor mange ordrer boten tar.
- `--kontroll` er bare for kontrolløkta, som bekrefter samme kandidat på egne seeds.
- Commit `planer/NAVN/plan.json` og push arbeidsgrenen. Skriptet nekter å spille før det er gjort.

## 3. Spill
```
python3 $B kjor NAVN
```
- Kjør i bakgrunnen med lang tidsgrense (2 timer). Det tar rundt en time på 4 kjerner.
- Blir den avbrutt, kjør samme kommando igjen. Den fortsetter der den slapp.
- Spør brukeren om status, bruk `python3 $B status NAVN`. Ikke se på poeng i `kamper.jsonl` før alt er spilt.
- Krav 3 spilles automatisk bare når krav 1 og 2 er bestått.

## 4. Rapporter
- Vis tabellen fra `planer/NAVN/RESULTAT.md` på norsk. Si rett ut om kandidaten strøk.
- Si også fra om svake bevis: en differanse under 2 standardfeil er ikke påvist, og 9 spillere vurderes for seg.
- Commit og push `kamper.jsonl` og `RESULTAT.md`, også når kandidaten strøk.

## Aldri
- Aldri nye seeds, flere par eller en ny plan for samme kandidat fordi resultatet var dårlig.
- Aldri endre krav, seeds eller `bekreft.py` etter at planen er låst.
- Aldri kall det «godkjent». Krav 4 (v6) og den uavhengige kontrollen gjøres av kontrolløkta, og bare brukeren godkjenner bytte, merge og nettkamper.
