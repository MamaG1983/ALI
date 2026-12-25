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

## Forkastet: roboter med varer på lager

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

## Under test

- `loadK`: planleggeren regner med K tikk i stedet for 7. Første rotasjon (seed 2302, 5 byer): `load10` +177 ± 100,
  `load13` +220 ± 221. Ikke nok til å si noe. Nye seeds kjører.
- `early1`: robotene starter i samme tikk som ordren claimes. I dag starter de ett tikk senere, selv om motoren avgjør
  claims før robotene beveger seg. Claim til klar: 14,3 → 13,5 tikk (én kamp, 3 spillere). Poeng er ikke målt ennå.
