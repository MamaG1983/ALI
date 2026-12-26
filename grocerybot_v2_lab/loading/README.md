# Lastetid: måling og én gangavstandskandidat

Dette er en **laboratoriekandidat**, ikke boten som spilles i ranked.
Grunnlinje: `4c61071` (PR #28). `town_ai.py`, `grocerybot.toml`, hash-lås og workflow
på ranked-stien er uendret. Kandidatfilen er et selvstendig snapshot med DIAG beholdt.

## Steg 1: før valg av kandidat

To komplette baseline-kamper, medium, blandet liga, samme Policy som ranked:

| Måling | Trondheim / 611 / 5 seter | Oslo / 612 / 9 seter |
|---|---:|---:|
| Krav → første vare, ticks | 13,08 | 11,64 |
| Første vare → ready_at_tick | 11,47 | 11,17 |
| Krav → ready_at_tick | 24,55 | 22,85 |
| Ready → avgang | 3,88 | 7,74 |
| Avgang → levert | 25,32 | 21,26 |
| Krav → ready, ordre krevd før tick 60 | 30,61 | 26,45 |
| Første avgang, tick | 32 | 34 |
| Ordre per tur | 4,11 | 4,05 |
| Robotplasser: gang til hylle / til kai | 4 068 / 5 759 | 4 016 / 5 368 |
| Robotplasser: stoppet på vei til hylle / kai | 183 / 310 | 121 / 202 |
| Robotplasser: ledig mens noe mangler | 9 841 | 12 171 |
| Robotplasser: last klar hos robot, venter på bilretur ved kai | 451 | 543 |
| Docked-loading truck-ticks | 896 | 1 171 |
| Av disse: alle manglende produkter finnes i robotinventar | 434 | 519 |
| Av disse: nøyaktig én vare mangler | 9 | 3 |
| Av disse: ingen robotoppgave til bilen før ny tildeling | 29 | 31 |
| Gjennomsnittlig faktisk hylleavstand minus Manhattan | 0,114 | 0,154 |
| Først observerte klarestimat: faktisk ready minus estimert ready | +5,18 | +5,74 |

### Første 60 ticks som eget vindu

| Robotplasser (av 2 400 per kamp) | Trondheim / 611 | Oslo / 612 |
|---|---:|---:|
| Gang til hylle | 839 | 738 |
| Stoppet mot hylle | 113 | 71 |
| Plukk | 129 | 116 |
| Gang til kai | 654 | 570 |
| Stoppet mot kai | 28 | 16 |
| Last | 47 | 39 |
| Ledig mens etterspørsel finnes | 470 | 810 |
| Ingen etterspørsel | 120 | 40 |
| Docked-loading truck-ticks | 223 | 206 |
| Alle manglende varer i robotinventar (delmengde) | 59 | 69 |

For ordre krevd før tick 60 undervurderer klarestimatet faktisk ready med 8,19 og
7,29 ticks i snitt. Dette er gjennomsnitt for denne ordrekohorten, **ikke** en sum
av latens som nødvendigvis ble brukt i selve tick-vinduet 0–59.

### Tolkning og målegrenser

Transport til kai er større enn gange til varer i disse kampene. 44–48 % av
truck-ticks med manglende varer har alle nødvendige produkttyper i robotenes
inventar, uten at det nødvendigvis er riktig robot eller riktig biloppgave.
Venting på bare én vare er liten her. Dette støtter ikke at siste-vare-venting
eller grov robotblokkering alene forklarer poenggapet i ranked.

Ledige roboter mens varer mangler er **ikke** det samme som ubrukt tilgjengelig
plukkekapasitet: varene kan allerede være reservert i andre roboters oppgaver,
eller bilen kan være på vei hjem. «Ingen robotoppgave» måles før tickens tildeling;
ye krav får normalt oppgave neste tick. Ingen av disse delmengdene skal summeres
som en additiv oppdeling av lastetiden.

«Stoppet» er en robot som forsøker å nå hylle/kai, men ikke sender en bevegelse,
plukk eller last i den handlingsplassen. Dette omfatter navigasjonskø, crowd-felt
og vernet mot å gå rett tilbake; det er ikke en eksakt kausal telling av kollisjoner.
Detourer mens roboten faktisk går inngår i gangtallene. Motoren avviste ingen
robotbevegelser i de to baseline-kampene (bare omstridte ordrekrav).

Hver robot kan bruke to handlingsplasser per tick: 20 × 2 × 600 = 24 000.
Dette er **robotarbeid**, ikke ordrelatens. Ordrelatensene er beregnet separat
fra motorens timestamps, med antall observasjoner i rå JSON. `ready_at_tick`
inkluderer motorens to ticks lasting/service etter siste vare. Krav kan gjøres
mens en bil returnerer, så krav → ready inkluderer også mulig venting på retur.
Ikke-ferdige ordre er sensurert i ready-gjennomsnittet; uleverte ordre inngår fortsatt
i sluttpoengene med motorens straff. Estimatfeilen er målt ved første observerte
claim, normalt tick etter aksept, og er ikke et estimat av en isolert fysisk plukkerate.

## Steg 2: kandidaten

**Én endring:** bruk `Shop.dist_from` i robot-/hyllevalg og valg av plukkecelle i
`robots()` steg 3, i stedet for Manhattan-avstand. `changes.diff` er hele forskjellen.
Ingen vekting mot kai, ingen ny prioriteringsregel, ingen endring i lam, turstørrelse,
pick_rate, staging, spekulativt lager, avgangsregler, tidsbudsjett eller DIAG.

Dette er en avgrenset korrekthetsforbedring av gangkostnaden, **ikke en dokumentert
løsning på hovedflaskehalsen**. Gjennomsnittsfeilen i grunnlinjen er liten, men en
regresjonstest viser et konkret tilfelle der Manhattan velger en 7-stegs omvei før
en 4-stegs tur. Kandidaten velger den kortere gåturen. Testen ble kjørt rød mot
ranked-koden før kandidaten ble laget og deretter grønn mot kandidaten.

## Egne resultater: ingen påvist gevinst

**Kandidaten anbefales forkastet som ranked-bytte.** Fire par i blandet liga ga
**-704 ± 343 poeng** (én standardfeil), bedre i 1/4 par og
**5 færre leveranser per kamp** i snitt. Begge lobbystørrelser har negativt snitt.

| By / seed / spillere | Poengdiff | Levert, base → kandidat | Krav → ready, ticks | Ordre/tur |
|---|---:|---:|---:|---:|
| oslo / 612 / 9 | -1523 | 175 → 161 | 22.85 → 22.10 | 4.05 → 3.50 |
| oslo / 614 / 9 | +146 | 189 → 192 | 22.16 → 22.17 | 4.52 → 4.47 |
| trondheim / 611 / 5 | -825 | 186 → 181 | 24.55 → 24.21 | 4.11 → 4.26 |
| trondheim / 613 / 5 | -615 | 173 → 169 | 24.37 → 22.37 | 4.24 → 4.24 |

| Lobbystørrelse | Antall par | Snittdiff ± SE | Bedre enn base |
|---|---:|---:|---:|
| 5 | 2 | -720 ± 105 | 0/2 |
| 9 | 2 | -688 ± 834 | 1/2 |

Base: snitt av kampenes krav → ready = 23.48 ticks; ordre/tur = 4.23; lobbyseire = 0/4.

Kandidat: snitt av kampenes krav → ready = 22.71 ticks; ordre/tur = 4.12; lobbyseire = 0/4.

Høyeste målte act-tid blant alle åtte kjøringer: 0.557 s; 0 kall over 0,75 s.
Ingen strategier ble justert mellom parene. SE = standardavvik av parede
poengforskjeller / √antall par; kampparet er observasjonsenheten, ikke ordre
eller roboter. Med bare fire par og to byer er usikkerheten betydelig.

Lavere gjennomsnittlig krav → ready er ikke en isolert måling på identiske
ordre: strategien kan endre senere ordrevalg og turer. Færre leveranser og
lavere poeng viser at den observerte lastetidsreduksjonen ikke oppfyller målet.
Dette er ikke en bestått godkjenningstest. Det er verken kjørt 30+30 par på
nye seeds eller foretatt bytte i ranked.

## Reproduser lokalt

Installer den offisielle CLI-en, og pakk ut samme `grocerybot.pyz` som workflowen
bruker. Sett `GROCERYBOT_ENGINE` til den utpakkede mappen (standard i denne økten:
`/workspace/client`). Engine/hash/kartfiler står i `manifest.json`.
Ikke-Kongsberg-kart må ligge i `public/data/towns/<by>/map.json` i den utpakkede
mappen, sammen med de medfølgende town.json/spawns.json. CLI-en kan laste dem ned
med en lokal `practice --town <by>`; alternativt kommer kartet fra den offisielle
`https://grocerybot.no/data/towns/<by>/map.json`.

Fra repo-roten:

```sh
python3 -m unittest discover -s grocerybot -v
python3 -m unittest discover -s grocerybot_v2_lab/loading -v
python3 grocerybot_v2_lab/loading/measure.py \
  --bot grocerybot_v2_lab/loading/town_ai_walk_distance.py \
  --base grocerybot_v2_town/town_ai.py --town trondheim --seed 611 \
  --players 5 --league mixed --seat 0 \
  --output grocerybot_v2_lab/loading/results/candidate-trondheim-611-5.json
python3 grocerybot_v2_lab/loading/summarize.py grocerybot_v2_lab/loading/results
```

For baseline, sett `--bot` lik `--base`. For selvspillkontroll, sett `--league copies`.
Kandidaten kan også kjøres direkte via CLI med `-- python3 -u PATH/TO/CANDIDATE.py`.
Ingen av disse kommandoene starter ranked. Ingen test sender nettverksmeldinger.

Måleskriptet lager en lab-underklasse av `Policy` og injiserer én probe før hver
robotplass i `robots`, uten å skrive i botfilen. Instrumenteringens handlings- og
oppgavemutasjonslikhet testes separat. Proben bruker statisk BFS for avstandsmåling;
den fyller dermed avstandscachen også for baseline. Dette påvirker cachevarme og
målt kjøretid, men ikke de statiske avstandene. PYTHONHASHSEED var ikke eksplisitt satt i disse kjøringene; kontrollen bør sette det
fast og fortsatt bruke nye seeds. Søkets eksisterende veggklokkebudsjett
på 0,35 s er ikke deaktivert; testene er derfor ikke et bevis på determinisme.
`max_act_seconds` og `act_over_750ms` gjelder in-process-beslutninger med probe, ikke
socket, oppstart, sluttrapportering eller nettverksmargin. DIAG er beholdt i
kandidatfilen; in-process-harnesset kjører Policy og egen probe, ikke CLI-main/DIAG.

Den blandede ligaen gjentar opponentene lam 7, lam 6, ReferenceBot og aggressiv
(lam 3, min_gain −40); fire motstandere i femsetersliga og åtte i nisetersliga.
Kandidaten er i p0, samme sete og butikk i hvert par. Dette varierer ikke setet;
resultatet kan derfor ikke generaliseres til alle startposisjoner.
Det kjøres maksimalt to kamper samtidig på en maskin med CPU-kvote 2 kjerner.

## Kontrolløkta

Kjør kandidaten fra laboratoriestien mot nyeste grunnlinje med **nye seeds**.
Bruk ikke 611, 612, 613 eller 614. 611/612 ble brukt til flaskehalsmålingen;
613/614 er egen etterfølgende validering uten flere strategiendringer.
Bruk både brukerens 30 par med 5 spillere og 30 par med 9 spillere (øvrige seter
med dagens bot), og separat blandet liga slik CLAUDE.md krever.

Godkjenning er fortsatt separat: samlet minst +300 og minst to standardfeil over
null, og ikke negativt snitt i noen av størrelsene. Egne få laboratoriepar kan
ikke erstatte denne kontrollen. Ranked-bot og hash-lås skal ikke byttes som del
av dette PR-et.
