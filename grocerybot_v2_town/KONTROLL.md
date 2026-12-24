# town_ai.py – kontroll og forbedring

## Versjon 13.12.2026 kveld (forbedret)

Endringer:
- **Deterministisk:** ruteberegningen gikk i en bakgrunnstråd, så hver kamp ble
  avhengig av maskinens hastighet. Samme seed ga 7 969–18 299 poeng. Nå beregnes en fast
  mengde per tick, og samme seed gir alltid samme resultat.
- **Livelock-fiks:** roboter kunne gå opp og ned foran lastebilene i hundrevis av ticks,
  mens to lastebiler sto med fulle køer. Det var årsaken til kollapsene. En robot
  går nå aldri rett tilbake til ruta den startet på i samme tick.

Holdout (nye skjulte seeds, 7 rangerte byer, 21 kamper, medium):

| | Original | Forbedret |
|---|---:|---:|
| Snitt | 17 469 | **18 035** |
| Dårligste | 15 773 | 16 203 |
| Parvis | | +565 (standardfeil 186), bedre i 17 av 21 |
| Bommede ticks | 0 | 0 |

Tregeste tick under 5 samtidige kamper: 0,19 s (grense 0,75 s).
Forkastet etter måling: parameterjustering (støy), tvungen avgang for fastlåste
lastebiler (kostet poeng i vanlige kamper).

---

# Første kontroll – original town_ai.py

Målt 13.12.2026 med den offisielle v2-motoren (`grocerybot.pyz` 0.1.0+58ced8f65bec,
SHA-256 974111109173…) via `grocerybot benchmark`, medium, mot innebygd `reference`.
Kontrollseedene er holdt utenfor repoet og er ikke brukt i utviklingen.

## Kongsberg, 10 seeds

| | town_ai.py | ai.py (grocerybot_v2/) | reference |
|---|---:|---:|---:|
| Snitt | 18 311 | 17 490 | 8 719 |
| Dårligste | 12 496 | 15 332 | 7 804 |
| Levert / i tide | 138 / 77 | 135 / 40 | 71 / 31 |
| Bommede ticks, krasj | 0, 0 | 0, 0 | – |

## Andre byer (ranked spilles i tilfeldig by), 3 seeds hver

| By | town_ai.py | ai.py |
|---|---|---|
| Bergen | 16 930 / 15 560 / 16 100 | 13 150 / 9 150 / 13 180 |
| Trondheim | 7 970 / 17 670 / 17 530 | 12 040 / 14 880 / 13 900 |
| Tromsø | 17 690 / 17 700 / 8 350 | 13 980 / 15 080 / 14 010 |
| Snitt | 15 060 | 13 260 |

## Kjent svakhet (originalen; rettet over)

I omtrent 1 av 6 kamper kollapser poengsummen til rundt reference-nivå. Matchrapporten
viser da at tiden går til plukking/lasting og lastede lastebiler som venter ved butikken
(2 400–3 800 ticks), ikke til kjøring. Sannsynlig årsak: robotene låser hverandre på
butikkgulvet. Dette er neste forbedring; nye versjoner måles på nye skjulte seeds.

Ikke testet: kamper mot flere ekte motstandere.

---

## Versjon 14.12.2026 (lam 5,5 → 7,0)

`self.lam` (verdien av en lastebil-tick) er hevet fra 5,5 til 7,0, så boten velger
kortere og raskere turer. Målt i prosess med motoren fra CLI 0.1.0, medium, mot innebygd
`reference`, alle 7 rangerte byer:

| Oppsett | Seeds | lam 5,5 | lam 7,0 |
|---|---|---:|---:|
| 5 spillere (4 × reference) | 11 | 22 946 | 23 699 |
| 5 spillere, nye seeds | 21, 22 | 23 954 | **24 347** (dårligste 21 733 → 22 640) |
| 2 spillere | 11, 12 | 20 290 | 20 346 |
| 2 spillere, nye seeds | 21, 22 | 19 842 | 19 734 |

Ranked spilles i lobbyer med flere spillere, der gevinsten er størst. I 2-spillerkamper
er endringen nøytral. Forkastet: lam 4, 8 og 11, pick_rate, margin, flere kandidater og
et reservelager av varer hos ledige roboter (−900 til −1 350).

---

## Versjon 18.12.2026 (lam 7,0 tatt inn i ranked-boten)

Ranked-jobben bruker denne mappen, men lam 7,0 fra 14.12 lå bare i `grocerybot_v2/`.
Ranked 18.12 (lam 5,5): 4. av 5, 18 769 poeng, 42 tapte kappløp om ordrer, rating −38.

Målt med motoren fra CLI 0.1.0 (SHA-256 974111109173…), medium, 5 spillere
(boten + 4 × reference), alle 7 rangerte byer, nye seeds 201–202 (14 kamper, parvis):

| Variant | Snitt | Mot lam 5,5 | Bedre i | Tapte kappløp |
|---|---:|---:|---:|---:|
| lam 5,5 (forrige) | 23 204 | – | – | 18,1 |
| **lam 7,0** | **23 638** | +434 (standardfeil 164) | 10 av 14 | 15,4 |
| lam 7,0 + hopp over ferske ordrer en annen butikk når 25 % raskere | 23 813 | +610 (175) | 11 av 14 | 2,5 |

Kappløpsfilteret kutter tapte kappløp kraftig, men gevinsten utover lam 7,0 er
+176 (standardfeil 224, bedre i 7 av 14), altså ikke påvist. Det er ikke tatt inn.
Reference-motstandere er mye svakere enn ekte ranked-boter, så tallene er relative.

---

## Versjon 20.12.2026 (lam 7,0 → 6,0)

Målt i lobbyer med 5 kopier av ranked-boten (kandidaten i ett sete, dagens bot i de fire
andre), alle 7 rangerte byer, medium, motoren fra CLI 0.1.0. Plass 1 er best.

| Lam | Seeds 31–32 (14 lobbyer): plass / poeng | Seeds 41–43 (21 nye lobbyer): plass / poeng |
|---|---|---|
| 5,0 | 2,93 / 19 714 | |
| 5,5 | 2,79 / 19 902 | |
| **6,0** | **2,29 / 20 381** | **3,19 / 19 666** |
| 6,5 | 2,43 / 20 105 | |
| 7,0 (før) | 2,93 / 20 019 | 3,62 / 19 404 |
| 8,5 | 3,57 / 18 900 | |

På de nye seedene var lam 6 bedre plassert i 8 lobbyer, dårligere i 2 og lik i 11.
Ekte ranked (16.–19.12, lam 7): plass 4/9, 2/8, 4/5, 1/8, 9/9, 5/9.

---

## 21.12.2026: forsøk på ny grunnstrategi (ingen endring i boten)

Ny testarena: kandidaten mot en blandet liga på 8 seter (5 i Grimstad og Molde):
lam 7 ×2, lam 6, Reference ×1, ai13 og to aggressive kopier (lam 3, min_gain −40).
Alle 7 byer, seeds 31–32, 14 lobbyer per kandidat. Plass 1 er best.

| Kandidat | Plass | Poeng | Tapte kappløp |
|---|---|---|---|
| **lam 7 (ranked-boten)** | **2,29** | **22 015** | 55 |
| Hopp over ordrer der en rival med ledig bil er ≥ 10 % nærmere | 2,71 | 21 643 | 10 |
| Samme, 25 % nærmere, ordre yngre enn 3 tick | 2,64 | 21 511 | 16 |

Uten de aggressive motstanderne (første liga) var lam 7 og lam 6 like
(2,57 / 22 807 mot 2,50 / 22 772).

Funn:
- Forsinkelse koster under 2 % av poengene. Poengsummen er i praksis antall leverte ordre × ~128.
- Systemet er begrenset av ordretilgangen. Bilene står ~20 tick ved butikken fordi bestillingene
  kommer etter at bilen har kommet inn, ikke fordi robotene er trege
  (de har allerede plukket ~3 roboter × 3 varer når bilen kommer).
- Tapte kappløp koster nesten ingenting. Å unngå dem mister ordre man ellers ville vunnet.
- Forkastet: å fylle bilen med svakere ordre (min_gain −30: plass 3,71; −70: 4,07),
  fordeling av plukk (4,57 / 3,57), ledige roboter som forhåndsplukker populære varer
  (oppholdet ved butikken økte fra 22 til 27 tick) og avgangsregler (støy).
- De aggressive kopiene taper klart mot lam 7 (~19 000 mot ~22 500), så aggressiv kapring er ikke svaret.

---

## 22.12.2026: «raskere start» (forkastet, ingen endring i boten)

Bakgrunn: DIAG fra ranked 22.12 viste at vi lå langt bak ved tick 60 i begge kampene
(15:00: 842 mot 2 259; 19:00: 413 mot 2 182), men hadde tatt det igjen ved tick 150.

Test: parret test i blandet liga (8 seter: lam 7 ×2, lam 6, lam 8,5, Reference, aggressiv ×2),
5 byer × seeds 1–2 = 10 kamppar. Kandidaten begrenser ordrer per tur før tick 50.

| Kandidat | Poeng mot lam 7 | Bedre i | Plass (base → kandidat) |
|---|---|---|---|
| Maks 2 ordrer per tur før tick 50 | −1 129 ± 251 | 1/10 | 2,5 → 3,7 |
| Maks 1 ordre per tur før tick 50 | −1 781 ± 374 | 1/10 | 2,3 → 4,4 |

Funn:
- Den trege starten er ikke et problem. Små tidlige turer koster mer enn de gir; tapet henger igjen
  lenge etter tick 50. Å samle store lass før første avreise er riktig.
- I ranked tapte vi poengene senere: 15:00 i midten av kampen (avstanden økte fra 661 ved tick 150
  til 4 449 ved slutt), 19:00 på slutten (270 bak ved tick 450, 1 616 bak ved slutt).
- DIAG utvidet (samme dag) med poengkurven mot den endelige beste rivalen hvert 30. tick,
  vår plass underveis og poeng vunnet per 150 tick. Ren logging: samme poeng på oslo/5 og
  bergen/7 med og uten, og de gamle DIAG-linjene er uendret.
  Merk: t600 i kurven er før straffen for ikke-leverte ordrer, så den kan avvike litt fra sluttpoengene.

---

## 23.12.2026: tid ved kai og plukkdeling (forkastet, ingen endring i boten)

Verktøy: `grocerybot_v2_town/diag/` (blandet liga, `dock_phases.py`, `bottleneck.py`).

### Steg 1: hvor går tiden? (dagens bot, lam 7)

Opphold ved kai, snitt i tick (9 spillere, seed 31):

| | Grimstad (5 seter) | Oslo |
|---|---|---|
| Opphold | 18,3 | 20,4 |
| Ordre i kø ved ankomst / ved avgang | 3,7 / 4,6 | 3,2 / 4,4 |
| Ankomst → siste ordre kapret | 3,0 | 3,0 |
| **Siste ordre kapret → alt plukket** | **13,5** | **15,1** |
| Alt plukket → avgang | 1,8 | 2,3 |

Andel av tiden (Grimstad 31, 5 seter; hele kampen / tick 0–59):

| Robot | Hele | t0–59 | Bil | Hele | t0–59 |
|---|---|---|---|---|---|
| går til vare | 16 % | 35 % | på veien | 67 % | 20 % |
| plukker | 8 % | 10 % | ved kai, plukkes | 28 % | 70 % |
| går til kai | 22 % | 28 % | ved kai, tom | 1 % | 9 % |
| ved kai uten å laste | 6 % | 3 % | ved kai, lastetid/klar | 3 % | 1 % |
| blokkert | 0,5 % | 3,5 % | | | |
| ledig mens varer mangler | 0,6 % | 0 % | | | |
| ledig, ingenting å gjøre | 43 % | 15 % | | | |

Oslo 31 med 9 spillere: bilene sto ved kai og plukket 78 % av tick 0–59, og robotene var ledige 51 % av kampen.

Tolkning: oppholdet domineres av plukking av den sist kaprede ordren (~5,5 varer), mens
halvparten av robotene står ledige. Det er ikke mangel på tildeling (0,6 %), men ventetid på robotturer.
Rettelse: en første versjon av målingen viste ~10 % «ledig mens varer mangler». Den talte varer som
ble plukket i samme tick som mangler. Feilen er rettet over.

### Steg 2: plukkdeling (forkastet)

Kandidat: når minst K roboter er ledige, går hver vare til roboten som kan levere den raskest
til bilens kai (en ledig robot, eller en som allerede plukker til samme bil hvis omveien er kort).
Ellers brukes dagens grådige plukk (nærmeste robot tar opptil 3 varer).

Parret test i blandet liga (lam 7 ×2, lam 6, Reference, ai13, aggressiv ×2), 7 byer × seeds 31–32
= 14 par, kandidaten i sete 1, base = dagens bot på samme seeds:

| Kandidat | Poeng mot lam 7 | Bedre i | Plass (base 2,29) |
|---|---|---|---|
| K = 8 | −1 206 ± 282 | 2/14 | 3,00 |
| K = 12 | −1 159 ± 323 | 3/14 | 3,29 |
| Alltid spre (1 lobby, Grimstad 31) | −1 165 | | |

Kai-tiden gikk opp, ikke ned (Grimstad 31: andel ved kai og plukker 28 % → 32 %). Flere turer med
én eller to varer gir mer gåing totalt og trengsel ved de tre lastecellene. Tre ulike varianter av
spredning (20.12 i selvspill, 23.12 to i liga) har alle tapt. Å la hver robot hente opptil 3 varer
per tur ser ut til å være riktig.

Også prøvd uten effekt: å gi en robot ny oppgave i samme tick som den laster (ingen målbar endring;
utgangspunktet var målefeilen over). En «raskere start» med færre ordre per tidlig tur ble stoppet
fordi den var testet og forkastet 22.12.

Seeds brukt: 31 og 32 (alle 7 byer). Kontrollen bør bruke andre seeds.

## 24.12.2026: trafikkstyring for robotene (byttet inn)

Robotene viker for hverandre etter prioritet, og varer som ikke er plukket, fordeles på nytt hver tick
etter faktisk gangtid til kaien. Krav, lam, avganger, ruter og DIAG er uendret. Utviklet og målt i PR 30.

Parret test mot forrige ranked-bot, blandet liga, seeds som ikke ble brukt i utviklingen:

| Kontroll | Par | Diff | Standardfeil | Bedre i |
|---|---:|---:|---:|---:|
| Kontrolløkta (seeds 401–406) | 65 | +1 295 | 114 | 62 |
| Uavhengig økt (seeds 1101–1105, 1201–1206) | 65 | +1 506 | 113 | 59 |

Dette retter funnet fra 21.12 om at bilene ikke venter på robotene: plukkingen er det meste av tiden ved kai.
Ikke målt mot ekte ranked-motstandere. Én ranked-kamp er støy, så vurder boten over flere kamper.
Tilbakerulling: revert denne PR-en, som setter både boten og hash-låsen tilbake.
