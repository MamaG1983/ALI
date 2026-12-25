# Lastetid ved kaia (de første 300 tikkene)

Basis er ranked-boten `0824e03`. Alt her er lab. Ranked-boten er ikke endret.

## Hva er hver flaskehals verdt?

`oracle.py` gir vårt sete én kunstig fordel om gangen. Tallene er tak, ikke oppnådde forbedringer.
9 seter, seed 2301, 4 byer (Trondheim, Oslo, Tromsø, Bergen), 4 par per rad:

| Kunstig fordel | Differanse ± SE |
|---|---|
| Ordre ferdig lastet senest 10 tikk etter claim (`load10`) | +2 489 ± 591 |
| Senest 6 tikk (`load6`) | +2 256 ± 595 |
| 20 % kortere reisetid i kappløp om ordre (`win20`) | +955 ± 412 |

I tre byer (én kamp hver, seed 2001, bare 3 spillere: vi mot to kopier av basis) tok det 14,3–17,8 tikk i snitt fra claim ved kaia til ordren var klar.
Planleggeren regner med 7 tikk + varer / 3, altså rundt 9.
I 9-seters kampene over gikk det 11–15 tikk fra siste claim til avgang.

## Forkastet i første form: roboter med varer på lager

`town_ai.py` er ranked-boten med valg som er av som standard (`P` = basis i Trondheim 2001, 20 878).
`stockK` lar ledige roboter holde varer ingen har bestilt, og `follow1` lar dem vente ved neste bil.

Trondheim, seed 2001, én kamp per variant, bare 3 spillere (vi mot to kopier av basis). Det ligner ikke en ranked-lobby:

| Variant | Poeng | Claim til klar (snitt) |
|---|---|---|
| Basis | 21 880 | 14,3 |
| `stock1` | 21 359 | 14,9 |
| `stock2` | 20 790 | 14,4 |
| `stock2+free1` | 20 959 | 13,3 |
| `stock1+follow1` | 20 168 | 14,8 |
| `stock2+follow1+free6` | 20 709 | 15,6 |

I 9-seters lobby: `stock1` −217 og `stock2` −995 (én kamp hver).

Poengene er støy hver for seg. Ideen er stoppet fordi mekanismen ikke virket: ordrene ble ikke klare tydelig raskere,
selv når alle varene alt var i hendene på en robot. Den er bare målt i én by, og claim til klar er bare målt med 3 spillere.

## Hvor kaitiden går

`why.py`: én merkelapp per bil og tikk ved kaia. Ranked-boten, 8 kamper med full lobby (4 med 9 seter, 4 med `mixed`), t0–300:

| Bilen venter på | Andel |
|---|---|
| Siste varer er på vei til kaia | 40 % |
| Roboter går til hylla eller plukker | 39 % |
| Mangler varer, men ingen robot har begynt | 7 % |
| Pakking (fast tid) | 5 % |
| Ingen ordre | 4 % |
| Alt lastet, venter | 4 % |
| Siste varer står stille i kø | 1 % |

I snitt er 8–10 roboter ledige mens en bil mangler varer. Det er altså avstand, ikke kø eller ordremangel.

## Forkastet: hold raden langs kaia fri

`lane1` og `lane2` styrer roboter til andre biler utenom raden foran kaia. Tapt tid per tur: 1,0 → 0,9 tikk
(én kamp, 3 spillere). Køen er for liten til at dette kan gi noe.

## Forkastet: mer realistisk lastetid i planleggeren

`loadK`: planleggeren regner med K tikk i stedet for 7. Rotasjon, 9 seter, seed 2303–2305, 5 byer (15 oppsett):
`load10` +51 ± 76, `load13` −51 ± 86, `load16` −4 ± 130.

## Forkastet: robotene starter i samme tikk som claimet

`early1`: motoren avgjør claims før robotene beveger seg, så robotene kan starte ett tikk tidligere enn i dag.
Claim til klar gikk fra 14,3 til 13,5 tikk (én kamp, 3 spillere), men poengene ble ikke bedre:
−13 ± 44 (seed 2306–2309, 20 oppsett). Oppholdet ved kaia ble ikke kortere (20,4 → 20,8).

## Forkastet i standardtest: varer på lager, brukt bare når det er raskest

`stock1+smart1+lane1`: ledige roboter holder én av hver vare. Varen brukes bare når roboten når kaia raskere enn
en robot som går til hylla. I første form gikk roboter med lagervarer uansett hvor langt unna de sto.
Rotasjon, 9 seter, seed 2310–2311, 5 byer (10 oppsett):

| Variant | Differanse ± SE | Bedre i | Kaiopphold | Turer | Uleverte |
|---|---|---|---|---|---|
| Basis | | | 20,9 | 60,5 | 2,6 |
| `stock1+smart1+lane1` | +242 ± 82 | 8/10 | 19,0 | 63,4 | 3,3 |
| `stock2+smart1+free6+lane1` | +124 ± 70 | 7/10 | 19,3 | 63,1 | 2,9 |

Claim til klar: 14,3 → 12,5 tikk med `stock1` (én kamp, 3 spillere).

Ny rotasjon på nye seeds (2312–2313, 5 byer, 10 oppsett) ga mindre:

| Variant | Differanse ± SE | Bedre i | Kaiopphold |
|---|---|---|---|
| Basis | | | 20,2 |
| `stock1+smart1+lane1` | +79 ± 93 | 6/10 | 18,8 |
| `stock1+smart1` | −41 ± 104 | 4/10 | 19,2 |
| `stock1+smart1+lane1+free8` | +121 ± 133 | 6/10 | 19,3 |
| `stock1+smart1+lane1+early1` | +245 ± 137 | 7/10 | 18,6 |

Forskjellene mellom variantene er støy. Begge rotasjonene samlet gir `stock1+smart1+lane1` rundt +160 ± 60 (20 oppsett).
Oppholdet ved kaia blir kortere begge ganger, men bare med 1,5–2 tikk.

### Standardtest, låst før kjøring

- Kandidat: `P+stock1+smart1+lane1`, valgt fordi den har flest kamper bak seg.
- Seeds 2401–2404, 7 byer, lobbyene `m9` og `mixed`: 48 par. Seedene er ikke brukt før.
- Krav: minst +300, minst 2 SE, ikke negativ i noen lobbystørrelse. Ellers forkastes den. Ingen nye varianter på de samme seedene.

### Resultat: ikke bestått, forkastet

| Lobby | Par | Differanse ± SE | Bedre i |
|---|---|---|---|
| 9 spillere | 20 | −435 ± 143 | 4/20 |
| 8 spillere | 20 | +31 ± 195 | 10/20 |
| 5 spillere | 8 | −294 ± 312 | 4/8 |
| **Alle** | **48** | **−217 ± 115** | **18/48** |

Kaioppholdet gikk bare fra 19,3 til 18,9 tikk, og leverte ordrer fra 184,6 til 182,4. Alle par: `standard_pairs.csv`.

Rotasjonen pekte feil vei: +160 ± 60 der, −217 ± 115 her. Bruk den bare til å velge kandidater, aldri som bevis.

Konklusjon for de første 300 tikkene: ingen forbedring funnet. Taket i `oracle.py` er høyt, men gåavstanden i butikken
lot seg ikke korte ned med tidligere start, kjørerader, lager eller planleggerens tidsanslag.

Rotasjon måler styrke mot hverandre, ikke poeng i en ranked-lobby. Alle rotasjonskamper: `rotation.csv`.
