# robot_traffic: trafikkstyring for robotene i butikken (kandidat, ikke ranked)

Ranked-boten og `.github/ranked-bot.sha256` er ikke endret. Kandidaten er `town_ai.py` i denne mappa,
bygget på ranked-boten fra `4c61071`. Hele forskjellen står i `changes.diff`.

## Resultat mot dagens bot (parret, seeds brukt bare til denne testen)

| Lobby | Par | Dagens bot | Kandidat | Diff | Standardfeil | Bedre i | Plass |
|---|---:|---:|---:|---:|---:|---:|---|
| 5 spillere, resten dagens bot | 14 | 19 833 | 20 792 | **+959** | 282 | 11 | 2,86 → 2,21 |
| 9 spillere, resten dagens bot | 15 | 19 478 | 20 887 | **+1 409** | 220 | 14 | 5,27 → 3,20 |
| Samlet 5 og 9 | 29 | | | **+1 192** | 179 | 25 | |
| Blandet liga | 14 | 22 253 | 23 969 | **+1 716** | 222 | 14 | 2,57 → 1,36 |

Dårligste enkeltpar er −301. Blandet liga har 8 seter: dagens bot ×2, lam 6, ReferenceBot, en eldre bot
og to aggressive (lam 3, min_gain −40). Grimstad og Molde har 5 seter: dagens bot, lam 6, Reference, aggressiv.
Den eldre boten ligger ikke her, så `measure.py` bruker lam 6 i det setet.

| Snitt | 5 spillere | 9 spillere | Blandet |
|---|---|---|---|
| Krav → første vare lastet, tick | 12,1 → 10,1 | 11,2 → 9,4 | 12,8 → 11,6 |
| Første vare → ferdig lastet | 10,6 → 8,5 | 9,9 → 8,6 | 11,2 → 8,9 |
| Ferdig lastet → avgang | 6,7 → 5,2 | 8,4 → 7,2 | 5,5 → 3,3 |
| Avgang → levert | 24,2 → 24,5 | 18,5 → 18,4 | 23,2 → 24,1 |
| Ordre per tur | 3,97 → 3,94 | 3,75 → 3,73 | 4,38 → 4,50 |
| Turer | 39,7 → 41,9 | 43,7 → 46,7 | 42,1 → 43,8 |
| Leverte ordre | 158 → 165 | 164 → 174 | 184 → 197 |
| For sent levert | 19 % → 13 % | 13 % → 7 % | 20 % → 12 % |

## Steg 1: hvor tiden går (dagens bot)

Andel av all biltid. Står flere ting på samtidig, telles det tidligste leddet som gjenstår.

| | Første 60 tick, 5 / 9 spillere | Resten, 5 / 9 spillere |
|---|---|---|
| Robot går til vare | 37,5 % / 37,6 % | 15,3 % / 21,3 % |
| Robot går til kai | 12,8 % / 14,5 % | 11,7 % / 13,4 % |
| Vare uten robot, alle opptatt | 7,8 % / 7,6 % | 0,1 % / 0,1 % |
| Vare uten robot, ledig robot finnes | 9,0 % / 9,0 % | 1,8 % / 2,9 % |
| Alle robotene til bilen står helt stille | 0,9 % / 1,3 % | 0,0 % / 0,0 % |
| Selve lastingen (30 s per ordre) | 1,3 % / 1,5 % | 1,3 % / 1,6 % |
| Ferdig, venter på avgang | 2,2 % / 2,0 % | 2,2 % / 3,4 % |
| Ingen ordre på bilen | 5,3 % / 7,2 % | 2,2 % / 3,5 % |
| Ute av butikken | 23,0 % / 19,3 % | 65,4 % / 53,8 % |

- Siste robot alene gjenstår i ca. 20 % av ventetiden der alle varer har en robot.
- Etter åpningen er rundt 40 % av robotene ledige. Problemet er gangtid og omveier, ikke antall roboter.
- «Står stille» undervurderer kø, fordi roboter som blir dyttet rundt teller som at de går. Derfor to
  kontrafaktiske kjøringer (dette er tak, ikke noe boten kan gjøre):

| Forsøk | Par | Diff | Merk |
|---|---:|---:|---|
| Dobbelt så raske roboter, blandet liga (seeds 921–922) | 14 | +2 973 (se 323) | bedre i 14 av 14 |
| Roboter som ikke kan blokkere hverandre, 5 spillere (941) | 7 | +692 (se 474) | første avgang tick 32,7 → 19,6 |

Dette motsier funnet fra 21.12 i `KONTROLL.md` om at bilene ikke venter på robotene. I blandet liga
gikk 15,0 av 20,4 tick per butikkbesøk til plukking, og halvparten av tiden gjaldt ordre som var tatt
før bilen kom inn.

## Endringen

1. **Trafikk (`floor`, `to_go`):** prioritetsarv (PIBT). En robot som står i veien for en som haster mer,
   dyttes videre, og et trekk tas bare når hele kjeden går opp. Motoren flytter roboter i id-rekkefølge,
   og det er tatt hensyn til. Erstatter den gamle navigeringen.
2. **Varefordeling (`assign`):** varene fordeles etter anslått ferdigtid med faktisk gangavstand, inkludert
   veien til kaien. En robot på vei til en bil kan ta flere varer til samme bil.
3. **Ny fordeling hver tick** av varer ingen har plukket ennå.

Krav, lam, avganger, ruter og DIAG er uendret.

Hvorfor de henger sammen, målt under utviklingen mot dagens bot med 5 spillere:

| Variant | Par | Diff |
|---|---:|---:|
| Bare ny varefordeling | 7 | −101 (se 788) |
| Bare parkering nærmere hyllene | 7 | −729 (se 381) |
| Tid-rom-planlegging uten prioritetsarv | 14 | −3 422 (se 1 607), robotene låste hverandre |
| Alle tre delene over (denne kandidaten) | 14 | +1 398 (se 255), 14 av 14 |

I `floor.py` (bare butikkgulvet, 7 byer × 3 seeds) ga trafikkdelen alene +0,95 turer (se 0,58), trafikk og
varefordeling +4,6 (0,44). Trafikkdelen alene er ikke målt i fulle kamper.

## Sikkerhet
- **Låsninger:** 175 butikkøkter à 600 tick: 54,3 turer mot 47,6 (+6,68, se 0,14), dårligste 50 mot 44.
  Lengste stopp for en robot med vare til en bil ved kai: 12 tick (dagens bot: 5).
- **Svartid, hele ticken, vanlig tidsbudsjett, fire prosesser på fire kjerner:** maks 0,59 / 0,40 / 0,37 s i
  Oslo / Bergen / Molde, mot 0,63 / 0,55 / 0,53 s for dagens bot. Grensen er 1 s. Tromsø ble ikke ferdig.
- **Offisiell klient** (`benchmark`, seed 971, Trondheim, Oslo, Tromsø): 0 tapte tick, ingen feil, DIAG skrives.

## Seeds som er brukt (bruk andre i kontrollen)
901, 921, 922, 931, 941, 942, 951, 961, 962, 963, 971. `floor.py`: 0–24.

Grimstad og Molde har bare fem butikkplasser. Ni-spillertesten må derfor kjøres i de fem andre byene.

## Begrensninger
- Motstanderne er kopier og varianter av våre egne boter, ikke ekte ranked-motstandere.
- Fulle kamper er kjørt uten tidsavbrudd, så resultatene kan gjentas.
- Kandidaten er ikke spilt i ranked.

## Kjøring
`ENGINE` må peke på `grocerybot.pyz` 0.1.0 pakket ut, med bykartene i `public/data/towns`.

    ENGINE=... PYTHONHASHSEED=0 python3 floor.py base,cand 3
    ENGINE=... PYTHONHASHSEED=0 python3 measure.py ut.jsonl 961,962 all base,cand 5
    python3 summary.py ut.jsonl      # rådata fra tabellene: results/holdout_961-963.jsonl
