# Grocery Bot: isolerte prioriteringseksperimenter – 05.11.2026

**Status:** GitHub Actions run [41976874509](https://github.com/MamaG1983/ALI/actions/runs/41976874509), konklusjon `success`. Eksisterende `bot.py` er uendret.

## Oppsett

- Testgren: `experiment/assignment-prefetch-20261105`, utledet fra `claude/grocerybot-install-script-sz1wnv`.
- Grunnlag: `grocerybot/bot.py` (v4.1).
- Varianter:
  - `bot_dynamic.py`: erstatter statisk `left_total[tid]` med løpende sum av udekkede varer i den grådige oppgaveprioriteringen.
  - `bot_prefetch.py`: senker `COMING_PENALTY` fra 12 til 4.
  - `bot_combo.py`: begge endringer.
- `python3 -m unittest discover -s grocerybot -v`: 12/12 bestått.
- Parvis benchmark med `benchmark.py`: frø 1200–1203, fem butikker, både `minisim` og `minisim_protocol`, `--null-countdown`. Hver baseline/kandidat-paring har identisk startfrø.
- Disse er **syntetiske offline-simulatorer**, ikke offisielle konkurransescenarioer eller ekte leaderboard-spill.

## Poengendringer mot v4.1

Tallene er avrundede gjennomsnittsdifferanser over fire frø per butikk.

| Simulator | Butikk | Dynamic | Prefetch | Combo |
|---|---|---:|---:|---:|
| minisim | Easy | +0,0 | −5,8 | −4,0 |
| minisim | Medium | −8,5 | −6,5 | −12,5 |
| minisim | Hard | −5,8 | −8,5 | −4,0 |
| minisim | Expert | +11,5 | +8,2 | +10,5 |
| minisim | Nightmare | −6,8 | +0,0 | −9,2 |
| minisim_protocol | Easy | +0,0 | −0,8 | −1,8 |
| minisim_protocol | Medium | −1,8 | +2,7 | −1,8 |
| minisim_protocol | Hard | +0,3 | −5,0 | −1,3 |
| minisim_protocol | Expert | +7,8 | +2,5 | +7,0 |
| minisim_protocol | Nightmare | −6,8 | −1,2 | +11,3 |

*Merk: Differanser i tabellen er basert på GitHub-jobbens rapporterte avrundede gjennomsnitt, så små avrundingsavvik kan forekomme.*

## Konklusjon

Combo gir +11,3 i gjennomsnitt på syntetisk Nightmare i `minisim_protocol`, men −9,2 i `minisim`. På Easy/Medium/Hard taper den marginalt i den korrigerte simulatoren. Ingen variant forbedrer alle nivåene stabilt. Kandidatene beholdes som isolerte eksperimenter, **ikke promotert til `bot.py`**.

Den offisielle Hard-regresjonen med kartfrø 991 / ordrefrø 1991 er **ikke** kjørt igjen her, fordi denne arbeidsflyten kun bruker de to syntetiske motorene. Det tidligere dokumenterte problemet med 7 poeng og stagnasjon består derfor som åpent diagnostisk arbeid. Ingen nettkonto, spillquota eller innlogging er brukt.

## Reproduksjon

GitHub Actions: `.github/workflows/grocerybot-offline-experiments.yml`. Maskinlesbare resultatfiler finnes som artifact på arbeidsflytkjøringen. Reproduser lokalt fra `grocerybot/`:

```sh
python3 -m unittest discover -s . -v
for variant in dynamic prefetch combo; do
  python3 benchmark.py --old bot --new "bot_${variant}" --engines minisim minisim_protocol --start 1200 --seeds 4 --null-countdown --output "results/experiment-${variant}.json"
done
```
