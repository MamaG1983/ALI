# Kan boten lære sine egne tider?

Forslag 26.12: la boten lære av egen leveringstid og forutse når hver bil blir ledig. **Ranked-boten er uendret.**

## Hvor mye bommer tidene i dag?

`time_error.py`, ranked-boten i alle seter, seed 3401, 55 butikker i alle sju byene. Snitt av bommen i tikk, uten fortegn:

| Tid | Antall | I dag | Fast korreksjon | Lært i kampen (beste av fire læringstakter) |
|---|---:|---:|---:|---:|
| Siste kunde → kaia | 3 162 | 0,57 | 0,57 | 0,57 |
| Hele turen | 3 169 | 1,99 | 1,43 | 1,54 |
| Siste krav → avgang | 3 282 | 5,20 | 4,81 | 4,88 |

Boten vet allerede når en bil er hjemme. Læring er ikke bedre enn et fast tall. Det usikre er lastingen, og den bommen er nesten bare støy.

## Test i spill: krav låst før kjøring

To kandidater, én om gangen mot ranked-boten (`base`), samme seeds:

- `P+learn1`: retter laste- og turtid etter egne turer, fra start på snittene fra de første 46 butikkene (−3,0 og +1,8 tikk).
- `P+eta1`: regner lastetiden fra hvor robotene står. Ga +350 ± 265 (10 par) mot den forrige ranked-boten, aldri fulgt opp.

1. **Sortering**, seeds 3411–3412: blandet liga i sju byer (14 par) og åtte kopier av ranked-boten i fem byer (10 par).
   Går videre bare med minst +150 i snitt over de 24 parene.
2. **Bekreftelse** på nye seeds (3421 og oppover): minst +300, minst 2 standardfeil, ikke negativ i noen lobby.
   Ingen par mer enn 30 % under ranked-boten uten at kampen er undersøkt.
