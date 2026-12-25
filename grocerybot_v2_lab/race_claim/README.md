# Kappløp-bevisst valg av bil ved claim

Lab-kandidat. Ranked-boten i `grocerybot_v2_town/` er uendret.

## Hva som er galt med «nærmeste bil»

Samme-tikk-kappløp avgjøres av bilens nåværende trafikkbevisste kjøretid til kunden.
Alle dokkede biler hos samme spiller står i samme butikk og har derfor samme kjøretid.
Bare en bil på vei hjem kan vinne et kappløp en dokket bil taper.

Den naive regelen «gi claimet til bilen nærmest kunden» så positiv ut på seeds 501–502
(+177 ± 396), men falt sammen på holdout 601–602 (−624 ± 157). Den nærmeste bilen var
ofte på vei hjem, og batchkvaliteten ble dårligere.

KONTROLL har allerede forkastet:
- hoppe over omstridte ordrer (tapte kappløp koster nesten ingenting)
- aggressiv kapring
- «forsvar eget område» (PR 39): en annen av våre biler ville bare vunnet 4–10 av 110–300 tapte kappløp
- global fordeling av ordrer på alle biler (`glob1`, −143 ± 212)

## Probe på dagens ranked-bot (seeds 3101, blandet liga)

Oslo, 8 spillere: 87 tapte kappløp. I 8 av dem fantes en annen av våre biler som ville
slått den faktiske vinneren. I 0 av dem ville den slått den nærmeste rivalbilen som
*kunne* claime. 34 av 87 tap hadde en nærmere rivalbil som ikke claimet ordren
(i snitt 118 s nærmere enn vinneren). Grimstad, 5 spillere: 42 tap, 0 der en annen
av våre biler ville vunnet.

Derfor krever ikke kandidaten at vi slår den nærmeste rivalbilen i byen. Den flytter
et ferskt claim (alder ≤ 2) bare når en annen av våre biler er minst 25 s nærmere
kunden, mottakerlasset fortsatt passer, og en bil på vei hjem ikke får en fjern kunde
inn i en eksisterende kø. Er mottakerbilen full, byttes det med et claim fra samme tikk.

`lam` er 7,0. Avgangsregelen og maks 5 ordrer per bil er uendret.

## Måling

Blandet liga, samme seeds og sete som ranked-boten. 8 seter, 5 i Grimstad og Molde.
Seeds 2401–2701 og 2801–2803 er ikke brukt.

```
ENGINE=/tmp/gbengine PYTHONHASHSEED=0 PROCS=4 python3 measure.py pilot_3101.jsonl 3101,3102 all base,race
ENGINE=/tmp/gbengine PYTHONHASHSEED=0 PROCS=4 python3 measure.py holdout_3201.jsonl 3201,3202 all base,race
python3 summary.py pilot_3101.jsonl
```

| Sett | Par | Poeng mot base | Bedre i | Plass base → kand | Topp 3 | Levert | Tapte kappløp |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pilot 3101–3102 | 14 | +8 ± 138 | 10/14 | 2,57 → 2,79 | 11 → 10 | 184,6 → 184,4 | 101,0 → 100,2 |
| Holdout 3201–3202 | 14 | −17 ± 256 | 7/14 | 2,43 → 2,14 | 11 → 12 | 189,0 → 188,4 | 110,7 → 107,0 |
| Samlet | 28 | −4 ± 143 | 17/28 | 2,50 → 2,46 | 22 → 22 | 186,8 → 186,4 | 105,9 → 103,6 |

Ingen påvist forbedring. Holdout snudde fortegn, og enkeltkamper svinger med mer enn 1 000 poeng
(Oslo 3201 −1 499, Bergen 3202 +1 580). Kappløpstallene endret seg lite. Kandidaten skal ikke inn i ranked-boten.
