# Bekreftelsestesten

Skriv `/bekreft <kandidat.py>` i Claude Code, eller bruk `bekreft.py` direkte. Den måler krav 1–3 i `CLAUDE.md`.

| Test | Byer | Seeds | Par |
|---|---:|---:|---:|
| Kopier, 9 spillere | 5 | 6 | 30 |
| Kopier, 5 spillere | 7 | 4 | 28 |
| Blandet liga | 7 | 4 | 28 |
| Omvendt test (bare når de andre er bestått) | 7 | 4 | 28 |

**Låsen:** seedene trekkes tilfeldig, og planen lagrer sha256 av kandidaten, ranked-boten, klienten, kartene og testkoden.
Ingen kamp spilles før planen er pushet, og heller ikke hvis noe er endret etterpå. Samme kandidat får bare én plan,
pluss én med `--kontroll` for kontrolløkta. Låsen hindrer feil, ikke en som omgår den med vilje.

**Klienten** hentes fra grocerybot.no med sha256 fra ranked-workflowen, og legges i `~/.cache/grocerybot-bekreft`.
Kampene er lokale og uten tidsgrense for boten, så svartid må sjekkes for seg med `grocerybot benchmark`.

Tester: `python3 -m unittest discover grocerybot_v2_lab/bekreft`
