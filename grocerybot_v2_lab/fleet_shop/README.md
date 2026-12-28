# fleet_shop: egen bot bygget fra startboten (forkastet som ranked-bot)

En selvstendig bot, skrevet uten kjennskap til `town_ai.py`. Ingenting her brukes i ranked.
Den ligger her som referanse og som en ekstra motstander med en annen spillestil.

**Den er svakere enn ranked-boten før byttet 28.12: −673 ± 278 poeng (28 par). Ikke bytt den inn.**
Den er ikke målt mot dagens ranked-bot (PR #55, sha256 `ab8a3132…`), som slo den forrige i bekreftelsen.

## Slik virker den

- `Roads`: raskeste rute etter tid, med trafikk, lyskryss og stengte veier.
- `Shop`: faste plukkjobber til robotene, og en flytteregel (PIBT) som hindrer at de låser hverandre.
- `Bot`: velger ordrer etter poeng minus pris på biltid, og planlegger avgang og stopprekkefølge.
- `PARAMS` øverst i `ai.py` inneholder alle innstillingene.

## Måling mot den forrige ranked-boten (27.12.2026)

Alle rivalene var kopier av ranked-boten før PR #55 (`town_ai.py`, sha256 `74c4fda0…`). I hvert par spilte
kandidaten og ranked-boten hver sin kamp på samme seed og plass. Seeds 9001–9028, fire byer, 5 og 9 spillere.

| | Forrige ranked-bot | fleet_shop |
|---|---:|---:|
| Snittpoeng | 20 918 | 20 245 |
| Snittplass | 3,6 | 4,4 |
| Levert per kamp | 163,8 | 152,8 |
| I tide per kamp | 144,7 | 129,4 |
| Ikke levert ved slutt | 3,9 | 2,0 |

- Best i 8 av 28 par. Snitt −201 med 5 spillere (12 par) og −1 028 med 9 spillere (16 par).
- Kampene er i `pairs.csv`.

Forbehold:
- Dette er bare kopiligaen. Blandet liga, omvendt test og Oskar Strands v6 er ikke kjørt.
- Boten stopper planleggingen etter en tidsgrense, så poengene varierer litt med maskinens fart.
- Offisiell `benchmark` mot `reference` (seeds 1–5) ga 20 941 i Kongsberg og 19 829 i Oslo.
  Det sier lite om styrken mot ekte motstandere.

## Kjøring

```
cd grocerybot_v2_lab/fleet_shop
grocerybot practice --town oslo --seed 1 --opponent reference
```
