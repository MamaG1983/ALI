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

## 25.12.2026: «dra med én gang» (forkastet alene: strøk i kontrollen, PR #37)

En bil der alle ordrene er ferdig lastet, drar med én gang. Før ventet den opptil 5 tick på flere ordre.
Ellers er boten lik `00522e0`. Avgangsregler var «støy» 21.12, men det ble målt før trafikkstyringen,
og nå blir bilene ferdig lastet tidligere.

Parret test mot `bbf9e95` (samme strategi som `00522e0`), blandet liga, kravet låst før målingen:

| Måling | Par | Diff | Standardfeil | Bedre i |
|---|---:|---:|---:|---:|
| 9 spillere, seeds 1451–1456 | 30 | +327 | 166 | 18 |
| 5 spillere, seeds 1441–1445 | 35 | +312 | 166 | 24 |
| **Samlet** | **65** | **+319** | **117** | **42** |
| Kopiliga (8 × dagens bot), 9 spillere, seeds 1031–1040 (strategiøkta) | 30 | +208 | 142 | 15 |
| Pilot, 9 spillere, Trondheim og Tromsø, seeds 1401–1406 (ikke med i kravet) | 12 | +818 | 225 | 11 |

Med 9 spillere er Bergen (−129) og Tromsø (−97) negative, med 6 par per by. Med 5 spillere er Grimstad −337, med 5 par.
Bilene kjører flere turer med færre ordre per tur (4,07 → 3,63 med 9 spillere), mens leverte ordre øker litt (184 → 187).
Gevinsten er liten, akkurat over kravet på +300.

Uavhengig kontroll i kontrolløkta, 130 par: **+165 ± 76**. Med 5 spillere +57 ± 88, med 9 spillere +292 ± 128.
Grimstad var −379 ± 99. Kandidaten strøk, fordi kravet er +300.
Svartid OK (maks 0,65 s mot 0,45 s). Den samme avgangsregelen inngår i «mindre kresen» (PR #41), som består den sammen med `min_trip` −80.

## 25.12.2026: «forsvar eget område» (forkastet: strøk i standardtesten, PR #39)

Bakgrunn: Måling i blandet liga med 9 spillere (seeds 1501–1504, én kamp per by) viste at rivalene tok
20–49 % av ordrene der vår butikk er nærmest av alle butikkene, nesten alltid samme tick som ordren
kom (medianalder 0). I 12–31 av tilfellene per kamp hadde vi en ledig bil, men krevde ikke.
Å la en annen av våre biler kreve ville bare vunnet 4–10 av 110–300 tapte kappløp, fordi vi taper
med 100–175 s i snitt. Det sporet er forkastet.

Endringen: Etter den vanlige kravløkka krever boten hver åpen ordre der butikken vår er nærmest
(`drive_seconds ≤ direct_seconds + 1`). Ordren legges på den ledige bilen der den passer best, så sant
planverdien ikke synker med mer enn 40 poeng.

Pilot (ikke del av kravet), 9 spillere, seeds 1511–1512, 8 par: +448 ± 243, bedre i 6/8.
Trondheim, Tromsø og Bodø fikk +350 til +1 016. Bergen var negativ i begge parene (−751, −469).

Standardtest (låst krav: minst +300 totalt, minst 2 SE, ikke negativ i noen lobbystørrelse), blandet liga, mot `00522e0`:

| Lobby | Par | Diff | Bedre i |
|---|---:|---:|---:|
| 9 spillere (seeds 1521–1526, fem byer) | 30 | +335 ± 131 | 21 |
| 5 spillere (seeds 1531–1535, sju byer) | 35 | +26 ± 126 | 20 |
| **Alle** | **65** | **+168 ± 92** | **41** |

Strøk. Totalen er under +300. Gevinsten finnes bare med 9 spillere, der rivalene tar mange av ordrene våre
(147,9 tapte per kamp mot 34,2 med 5 spillere). Med 5 spillere er det lite å forsvare. Med 9 spillere var
Trondheim −99 ± 424 (1 av 6 bedre). Piloten (+448) overvurderte, slik pilotene har gjort før.
Kontrolløkta stoppet sin kontroll etter 76 av 130 par, da standardtesten hadde strøket. Delresultatet er bare beskrivende:
+29 ± 111 totalt. Med 9 spillere +238 ± 191 (34 par), med 5 spillere −140 ± 125 (42 par). Uleverte ordrer på slutten økte fra 3,7 til 4,5 per kamp.
Byene byttet fortegn mellom de to målingene (Trondheim med 9 spillere: −99 hos oss, +695 i kontrollen; Tromsø +355 og −712), så byforskjellene er mest støy.
Mulig oppfølging, ikke målt: slå passet på bare i store lobbyer. Det er en ny versjon og krever egen test.
I kontrolløkta var «mindre kresen» +307 ± 110 over 76 par direkte mot denne.

## 25.12.2026: «mindre kresen» (less-picky): bestått, byttet inn (PR #41, `0824e03`)

Endringen er to tall i `town_ai.py` mot `00522e0`:
- `min_trip` går fra 0 til −80. En tom bil tar da også en svakere første ordre, og flere følger vanligvis etter.
- En ferdig lastet bil kjører straks i stedet for å vente 5 tikk.

Fil-sha256 `3f20980f…`. Kandidaten kommer fra bot-økta og er dokumentert i `grocerybot_v2_lab/next_trip/` (PR #40).

Låst krav: minst +300 totalt, minst 2 SE, ikke negativ i noen lobbystørrelse, deretter uavhengig kontroll.

| Måling (blandet liga, mot `00522e0`) | Par | Totalt | 9 spillere | 5 spillere |
|---|---:|---:|---:|---:|
| Standardtest, bot-økta (seeds 2201–) | 80 | +506 ± 96 | +667 ± 141 | +389 ± 142 (Grimstad, Molde) |
| **Uavhengig kontroll, kontrolløkta** | **130** | **+306 ± 88** | **+507 ± 135** | **+133 ± 111** |
| Ekstra test, prosjektleder-økta (seeds 1541–1546, 1551–1554) | 58 | +502 ± 115 | +567 ± 138 | +432 ± 189 |

- Bot-økta målte også 8 spillere: +424 ± 193 over 30 par.
- Kontrollen målte svartid med ekte budsjett: maks 0,75 s mot 0,60 s. Grensen er 2 s.
- Direkte mot «forsvar eget område» (PR #39) var kandidaten +307 ± 110 over 76 par.

Svakheter:
- **Grimstad er negativ i alle målinger.** Kontrollen ga −429 ± 272 (2 av 10 bedre), den ekstra testen −626 ± 576, og «dra med én gang» alene ga −379 i går.
- **Flere ordrer er uleverte på slutten:** 3,5 → 4,3 per kamp i kontrollen.
- Kontrollen besto så vidt (+306 mot kravet +300). Den sanne gevinsten kan være under +300. Med 9 spillere er den derimot stabil i alle tre målingene (+507 til +667).
- Motstanderne er våre egne varianter og ReferenceBot, ikke de ekte rivalene. Én ranked-kamp er støy.

Tilbakerulling: revert bytte-PR-en. Den setter både boten og hash-låsen tilbake.

## 26.12.2026: fire forkastede spor og et funn om flaks (ingen endring i boten)

Ingen av sporene ble byttet inn. Sortering med 10 par overvurderte gevinsten hver gang.
Under 30 par regnes derfor ikke som et tegn på noe.

| Spor | Måling | Resultat |
|---|---|---|
| `robot_cost` 0,1 / 0,6 / 1,0 (i dag 0,3) | sortering, 10 par per liga | kopiliga −123 ± 319 / +107 ± 214 / −190 ± 221, blandet −76 ± 310 / −319 ± 244 / −26 ± 213 |
| Ledige roboter venter i midtgangen (rad 6), grenen `claude/park-middle` | streng test i bot-økta | kopiliga +34 ± 114 (58 par), 9 spillere −173 ± 166, 5 spillere +255 ± 147, blandet +69 ± 169 (28 par) |
| «Forsvar eget område» bare med 7 eller flere spillere (PR #39-passet, gulv −40) | sortering, kopiliga, 9 spillere, 30 par | −11 ± 160, bedre i 13 av 30 |
| Reservebil for nære ordrer | regnet på DIAG, ikke bygget | taket er ~9 ordrer per kamp, brutto ~1 200 før tapte turer |

- **Midtgangen:** sorteringen med 10 par ga +395 og +627. Den strenge testen ga +34 og +69.
  Oppholdet ved kaia gikk ned fra 19,7 til 18,5 tick, og turene økte fra 58,1 til 60,3.
  Leverte ordrer ble likevel 162,6 mot 162,7, fordi tilbudet av ordrer begrenser.
- **«Forsvar eget område» med 9 spillere** målte +335 ± 131 den 25.12, men −11 nå. Gevinsten var støy.
- **Reservebilen:** de fleste nære ordrene som går til rivalen, går tapt fordi en ledig bil står hjemme
  og boten velger dem bort. Det er det samme «forsvar eget område» prøvde, og det ga ingenting.
- **Velg bilen som vinner kampen om ordren:** motoren gir en omstridt ordre til bilen med kortest kjøretid
  fra der den er nå (ikke fra butikken), så en bil på vei hjem kan vinne ordrer nær seg.
  Målt med `ctdiag.py` (4 kamper, 9 spillere, kopiliga, seed 4301): vi vant 63–163 og tapte 113–385 slike kamper,
  men bare 6–20 per kamp (snitt 11) kunne en annen ledig bil av oss ha vunnet. Taket er ~1 300 brutto,
  og den andre bilen leverer senere. Ikke bygget.
- **Ordrer rivalen vant, men som en ledig bil av oss ville vunnet** (`ctdiag2.py`, samme 4 kamper):
  16–54 per kamp (snitt ~35), hvorav ~25 under 400 s fra butikken vår. Boten valgte dem bort selv.
  «Forsvar eget område» tvang inn slike ordrer og ga ingenting, så taket er ikke en reell gevinst.
- **Tidsbudsjettet binder ikke:** `act` brukte maks 0,023 s per tick i en hel kamp med 9 spillere
  (snitt 0,002 s), og kravløkka brøt aldri på budsjettet. Raskere kode gir ikke bedre valg.
- **Allerede testet tidligere, ikke prøv igjen uten ny grunn:** krav mens bilen er på vei hjem (gjøres allerede),
  forhåndsplukk (−217 ± 115 over 48 par den 25.12) og raskere start (22.12).

### Funn: gapet til vinneren er stort sett flaks

I sorteringen over spilte alle ni setene samme bot (30 kamper, fem byer).

| | Ni kopier av vår bot (lab) | Ranked, 18 kamper (14.–26.12) |
|---|---:|---:|
| Snittplass | 5,33 av 9 | 4,0 (mest 9-spillerlobbyer) |
| Bak beste rival, snitt | −3 599 | −3 235 |
| Spredning (SD) | 2 432 | 2 091 |

- En helt lik bot ligger i snitt ~3 600 bak det heldigste setet. I ranked ligger vi ~3 200 bak vinneren.
  Vinneren er derfor ikke nødvendigvis bedre enn oss, og én kamp sier lite om hvem som har best bot.
- Det er butikkplassen, ikke bare tilfeldigheter i spillet (`seatvar.py`, Bergen, 9 kopier, seeds 4401–4408):
  plassen forklarer ~66 % av variansen. Beste plass ligger i snitt +2 696 over kampsnittet og dårligste −1 508,
  med samme bot. Nettsiden sier at plassene har omtrent lik tilgang til kunder, men det stemmer ikke for vår bot.
- Ordrer per tur avhenger av setet. Samme bot får 2,0–3,7, og korrelasjonen med poeng er 0,73.
  At vinneren 26.12 kl. 19 hadde 4,3 ordrer per tur mot våre 3,6, er ikke bevis på en bedre strategi.
- For å vinne de fleste kampene må boten være flere tusen poeng bedre enn feltet.
  Ingen kandidat har vist mer enn ±150 over 30 par.

### Ingen kampdata fra nettsiden

- `/game/<id>`, `/api/leaderboard` og `/api/me` krever innlogging i nettleseren.
  API-nøkkelen gir 401, så workflowen fra PR #46 kan ikke hente topplisten.
- Rivalenes biler logges i stedet fra de offentlige feltene i spillet: `DIAG fleet` (PR #47).

## 27.12.2026: robotene planlegger gangen sammen (lastekandidaten): bestått, bytte-PR

Robotene blokkerte hverandre på vei til kaien. Nå planlegges gangen for alle robotene samlet, 6 steg fram
(`walks` i `town_ai.py`). Finnes ingen plan, brukes den gamle gangen (`floor_greedy`). Krav, ruter, avganger og DIAG er uendret.

Den testede kandidaten er `585110e8…` (PR #49), målt mot `f1e279ac…`. Den bygger på boten før PR #50 og #53, så endringen er flettet
inn i `74c4fda0…`. Ny fil-sha256 er `ab8a3132…`. Den skiller seg fra den testede filen bare med loggingen fra #50 og #53,
og ga, med loggingen slått på, identiske handlinger i alle tikk i 12 kamper (alle sju byer, 5 og 9 spillere).

| Krav (låst på forhånd) | Bot-økta (PR #49) | Uavhengig kontroll (PR #54) |
|---|---:|---:|
| 1. Kopiliga, samlet (58 par) | +374 ± 124 | **+497 ± 111** |
| – 9 spillere (30 par) | +160 ± 186 | +510 ± 159 |
| – 5 spillere (28 par) | +604 ± 154 | +484 ± 157 |
| 2. Blandet liga (28 par) | +601 ± 192 | +650 ± 181 |
| 3. Omvendt test (28 par) | +74 ± 169 | +259 ± 151 |
| 4. Oskar Strands v6 (28 par) | – | +612 ± 190 |

I kontrollens kopiliga gikk andelen levert i tide fra 91,3 til 93,0 %, uleverte fra 3,0 til 2,6 og tiden ved kaia fra 20,0 til 17,6 tikk.

Svakheter:
- **Omvendt test er ikke påvist over 0** i noen av målingene. Bruker alle kandidaten, kan gevinsten være liten.
- **Den regner mer:** median ca. 29 ms per tikk mot 5 ms, og verste tikk 163 ms mot 114 ms. Målt som eget program på
  fire innspilte kamper med 9 spillere (2 400 tikk), ikke på Actions-maskinen. Svarvinduet er 750–1 000 ms.
  Kontrollens 602 ms kom trolig av opprydding i simulatoren, som kjørte i samme prosess.
  Planleggingen har ingen egen tidsgrense, så følg med på tapte tikk i de første kampene.
- Gevinsten er rundt 500 poeng per kamp. Avstanden til vinneren i ranked er ofte 3 000–4 000, så dette gir neppe topp 3 alene.
- Toppen i ranked er ikke testet.

Tilbakerulling: revert bytte-PR-en. Den setter både boten og hash-låsen tilbake.
