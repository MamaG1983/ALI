# Grocery Bot v2 – MamaG

Boten heter `town_ai.py`. `grocerybot.toml` peker allerede på den.

## Kom i gang

1. Installer CLI-en (én gang):

   ```sh
   curl -fsSL https://grocerybot.no/install.sh | sh
   ```

2. Pakk ut denne mappen og gå inn i den.

3. Test lokalt (ingen innlogging trengs):

   ```sh
   grocerybot practice --town oslo --opponent reference
   ```

## Rangert kamp

- Rangerte kamper starter **kl. 15:00 og 19:00**.
- Innsjekking åpner **15 minutter før** start.
- Lag en API-nøkkel på https://grocerybot.no/account. Del den aldri.

Kjør dette i mappen i innsjekkingsvinduet, og la terminalen stå åpen til kampen er ferdig:

```sh
GROCERYBOT_API_KEY=gb2_... grocerybot ranked
```

## Hva boten gjør

- Tar ordrer i grupper per lastebil (opptil 5), etter verdi, frist og hvor nær kundene ligger hverandre.
- Sender lastebilen når gruppen er full eller fristen nærmer seg.
- Velger raskeste rute etter trafikken i hvert tick.
- Bruker alle 20 robotene, fullfører én ordre om gangen og parkerer ledige roboter unna gangveiene.

## Lokale testresultater (medium, samme trafikk som rangert)

| Test | Denne boten | Referanseboten |
|---|---:|---:|
| Alene, Kongsberg, 6 seeds | 18 900 | ca. 9 500 |
| Alene, Oslo, 4 seeds | 17 300 | ca. 9 300 |
| 10 spillere (3 kopier mot 7 referanser) | 20 000–26 000 | ca. 10 000 |
| Offisiell benchmark, 3 seeds | 15 875 | 9 052 |

Dette er lokale resultater. De garanterer ingen plassering mot andre spillere.

## Krav

- Python 3.11 eller nyere. Bare standardbiblioteket.
- Ingen nettverk, nøkler eller motorfiler brukes av boten.
