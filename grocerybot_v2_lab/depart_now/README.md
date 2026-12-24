# Kandidat: dra med én gang bilen er ferdig lastet

Bygget på `bbf9e95` (ranked-boten etter #35). Én endring i `dispatch`: en bil der alle ordrene er
ferdig lastet, drar med én gang. Dagens bot venter opptil 5 tick på flere ordre.

Pilot, blandet liga (`grocerybot_v2_town/diag/_common.py`), 9 spillere, seeds 1401–1406:

| By | Par | Diff | Bedre i | Ordre per tur | Levert |
|---|---|---|---|---|---|
| Trondheim | 6 | +550 ± 315 | 5/6 | 4,13 → 3,94 | 183 → 186 |
| Tromsø | 6 | +1 087 ± 307 | 6/6 | 3,70 → 3,44 | 173 → 180 |
| Samlet | 12 | +818 ± 225 | 11/12 | | |

Ikke bestått ennå. Standardkravet (30 + 30 par, ingen negativ lobbystørrelse) gjenstår.
KONTROLL.md sier at «5-tick departure» var nøytral. Det ble målt på den gamle boten, før trafikkstyringen.
Ranked-boten er ikke endret.
