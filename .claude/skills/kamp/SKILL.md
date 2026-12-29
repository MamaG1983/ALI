---
name: kamp
description: Rapporter en spilt ranked-kamp fra jobbloggen (plass, poeng, rating, hash, sluttstraff, DIAG fleet). Bruk når brukeren skriver /kamp eller ber om resultatet av en ranked-kamp. Bare lesing, starter aldri noe.
argument-hint: "[run-id]"
---

# /kamp

Argument: `$ARGUMENTS` (run-id). Uten argument: nyeste kjøring der «Meld på og spill ranked» er ferdig.

## Hent
```
W=repos/MamaG1983/ALI/actions/workflows/grocerybot-ranked.yml
gh api "$W/runs?per_page=10" --jq '.workflow_runs[]|"\(.id) \(.status) \(.conclusion) \(.created_at) \(.head_sha[0:7])"'
J=$(gh api repos/MamaG1983/ALI/actions/runs/RUN_ID/jobs --jq '.jobs[0].id')
gh api repos/MamaG1983/ALI/actions/jobs/$J/logs > kamp.log   # i scratchpad, ikke i repoet
grep -E "town_ai.py: |toml: |Lost the|^.{29}Match |Game over|DIAG|Rating|[0-9]+\. .*points" kamp.log
python3 grocerybot_v2_lab/ranked_log/ranked_log.py kamp.log --sha COMMIT
```
En jobblogg finnes først når jobben er ferdig. Er den ikke ferdig, si det og stopp.

## Rapporter (kort, på norsk)
- Plass, poeng, avstand til vinneren, rating (står den ikke i loggen, si det), by og antall spillere.
- Hash: begge `OK`-linjene. Mangler de, si fra først av alt.
- Sluttstraff: sluttpoeng minus vår poengsum ved t600 i `DIAG score vs best rival`.
- `DIAG fleet`: vinneren mot oss på ordrer per tur, tid ved kaia og tid ute.
- Brudd i forbindelsen: før eller etter `tick 0`?

## Grenser
- Én kamp er støy. Ikke konkluder om boten fra én kamp.
- Ikke dispatch, kanseller, endre eller push noe.
- Send til andre økter bare når brukeren har avtalt det.
