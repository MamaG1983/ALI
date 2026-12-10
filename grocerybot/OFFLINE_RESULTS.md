# Grocery Bot v3.2: offline kandidat

Dato: 04.11.2026

**Status:** Eksperimentell kandidat. Ingen rangerte nettspill er startet. Den opprinnelige `grocerybot/bot.py` og `grocerybot/minisim.py` er ikke endret. Kandidaten ligger separat i `bot_candidate.py`.

## Endringer

- Fjernet begrensningen som hindret to roboter i å velge samme hylle i én runde. Varer fra en hylle er ubegrensede etter protokollen, mens botene fortsatt er underlagt bevegelses- og kollisjonsregler.
- Reserverer kun neste planlagte rute-celle, ikke de tre neste, fordi utdatert framtidsreservasjon kunne blokkere andre roboter.
- Bygger opp statisk kart-cache på nytt hvis faktisk geometri endres, også når antallet hyller og biler er uendret.
- Oppdager vedvarende pendling mellom to celler for en robot med last og prioriterer levering til en relevant lastebil.
- Beholder defensiv håndtering av `rounds_until_back=None`, selv om den publiserte protokollen definerer feltet som `int`.

## Regresjonstester

`python3 -m unittest -v test_candidate`: **7 av 7 bestått**.

Testene dekker: flere plukk fra samme hylle, cache-invalidering, ugyldig/null nedtelling, manglende ordre, to-celle-pendling, nullpoeng-tilfellet på Easy seed 11 og stdin/stdout-JSON-protokollen.

## Parede offline-resultater

Begge versjoner er kjørt på nøyaktig samme frøverdier i `minisim_protocol.py`, med 300 runder per spill. Tallene er **ikke** resultater fra den offisielle simulatoren.

| Nivå | Frøverdier | Originalt snitt | Kandidatsnitt | Endring | Seire / uavgjort / tap |
|---|---:|---:|---:|---:|---:|
| Easy | 0–11 | 103,58 | 112,33 | +8,75 | 1 / 11 / 0 |
| Medium | 0–11 | 173,17 | 183,42 | +10,25 | 10 / 0 / 2 |
| Hard | 0–11 | 160,25 | 166,92 | +6,67 | 9 / 1 / 2 |
| Expert | 0–3 | 152,50 | 164,75 | +12,25 | 3 / 0 / 1 |

På Easy med frøverdi 11 gikk originalen i en varig to-celle-løkke og endte på 0 poeng; kandidaten fikk 105. Enkelte andre frøverdier ga svakere resultater med kandidaten, for eksempel Hard seed 0 (165 → 144).

**Nightmare:** Kun røyktest med 35 simulerte runder på frøverdi 0; 0 botfeil, 6 poeng. Ikke en full benchmark.

## Slik gjentas testene offline

Kjør fra `grocerybot/`:

```bash
python3 -m unittest -v test_candidate
python3 minisim_protocol.py bot easy 12
python3 minisim_protocol.py bot_candidate easy 12
python3 minisim_protocol.py bot medium 12
python3 minisim_protocol.py bot_candidate medium 12
python3 minisim_protocol.py bot hard 12
python3 minisim_protocol.py bot_candidate hard 12
python3 minisim_protocol.py bot expert 4
python3 minisim_protocol.py bot_candidate expert 4
```

## Begrensninger og neste beslutning

`minisim_protocol.py` er en **uoffisiell, syntetisk simulator**. Den modellerer avgangsstatus og tilgjengelighet av neste ordre mer trofast enn `minisim.py`, men butikk-kart, tidsforløp og andre detaljer er fortsatt forenklet. Målt forbedring er ikke verifisert på den offisielle spillmotoren eller på live-serveren.

To eksperimenter er **ikke** inkludert: en avansert venteplassløsning ga store beregningstopper på Expert; sterk låsing til tidligere plukkemål ga dårligere Hard-resultater. Originalen skal beholdes som referanse til en senere sammenligning med offisiell simulator.

For å spille med kandidaten må den velges eksplisitt via CLI-konfigurasjon eller egen botkommando. Denne grenen har **ikke** byttet standardboten.
