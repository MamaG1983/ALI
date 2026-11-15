# v4.2 candidate: cooperative path planning (2026-11-11)

Builds on the boxed-queue fix (PR #2). The yield/sidestep heuristics are replaced
by windowed cooperative planning in (cell, time); see the commit message and the
`plan_path` docstring in `bot.py`.

Engine: official CLI 0.1.0a1, wheel SHA-256
`66051584b7bdc31eebd2a63de4541f022d5c9f85d0d0847b969a0b3133feb1bf`, ruleset
`trucks-5249cb9ed78446a2`. Local play only; no online or ranked games.

## Official CLI, evaluation-v1 (subprocess transport, 3 cases per store)

| Store | v4.1 | v4.2 candidate |
|---|---:|---:|
| Easy | 122.0 | 128.7 |
| Medium | 157.7 | 173.3 |
| Hard | 124.3 | 187.3 |
| Expert | 172.7 | 200.3 |
| Nightmare | 98.7 | 499.7 |

All 15 cases completed with no reported failure; worst per-game p95 response
13.8 ms. Raw report: `results/planner/evaluation-v1-v42.json`. v4.1 numbers are
from `results/official/evaluation-v1-v41.json` (earlier wheel, same ruleset).

## Held-out seed pairs (in-process GameSession, 20 pairs per store)

Seed pairs (1010..1029, 2010..2029) were not used while developing. "Stalls" =
games with no score in the last 60+ rounds.

| Store | v4.1 mean / min / stalls | PR #2 mean / min / stalls | v4.2 mean / min / stalls |
|---|---|---|---|
| Easy | 124.8 / 111 / 0 | 124.8 / 111 / 0 | 127.8 / 113 / 0 |
| Medium | 142.8 / 18 / 2 | 135.3 / 24 / 3 | 180.8 / 163 / 0 |
| Hard | 167.5 / 40 / 1 | 158.9 / 39 / 2 | 202.7 / 181 / 0 |
| Expert | 150.2 / 19 / 2 | 144.2 / 16 / 3 | 198.9 / 174 / 0 |
| Nightmare | 72.3 / 7 / 18 | 62.5 / 7 / 20 | 483.6 / 432 / 0 |

## Limits

- Stores are fixed per difficulty; ONEWAY_MIN_BOTS and ONEWAY_COST were chosen on
  10 development seed pairs of these stores and may not suit other layouts.
- The synthetic simulators (`minisim*.py`) have two-cell aisles and bays at the
  bottom; their scores did not predict official results and were not used here.
- Not run online. Ranked scenarios are private.
