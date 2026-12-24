# Offline diagnostics (no effect on the ranked bot)

Tools used for the 23.12 dock-time study. They never import into or change `town_ai.py`.

Setup: extract the official client (`grocerybot.pyz` is a zip) and point `GB_ENGINE` at that folder.
Town maps go in `$GB_ENGINE/public/data/towns/<town>/map.json`; the client caches them in
`~/.cache/grocerybot/towns/` after `grocerybot practice --town <town>`.

```
export GB_ENGINE=/path/to/extracted-pyz
python3 league.py CAND.py [BASE.py] seeds=31,32 [n=8] [towns=all]   # paired test in the mixed league
python3 dock_phases.py CAND.py oslo 31 9                             # where a dock stay's ticks go
python3 bottleneck.py CAND.py grimstad 31                            # robot and truck time per activity
```

Mixed league (`_common.LEAGUE`, seats 2 to 9): lam 7, ReferenceBot, aggressive (lam 3,
min_gain −40), lam 6, aggressive, lam 8,5, lam 7, lam 6. The variants are patched copies of
the ranked bot. Grimstad and Molde seat at most 5 players. The ranked bot always plays
the same as in a match (same score on fixed seeds), because the tools only observe.

Note: the 23.12 results in KONTROLL.md came from an earlier copy of this setup, where seat 7
was the old ai13 bot and not lam 8,5. Grimstad and Molde (5 seats) are identical.

Note (24.12): the league variants are patched from the current `town_ai.py`. Since #33 that is the
robot-traffic bot, so the league is stronger than the one the 23.12 numbers were measured in.
To reproduce those numbers, point `_common.RANKED` at the 4c61071 version of `town_ai.py`.
