# Grocery Bot v4.1 – offline review, 05.11.2026

**Update:** official CLI suites have now been run. See [OFFICIAL_RESULTS_V41.md](OFFICIAL_RESULTS_V41.md). The results below remain historical synthetic-simulator measurements.

Base: `959f0942423ff401b8114799772ee9b94f9c88dc` (v4.0). Candidate is isolated on `improve/v4-1-offline-20261105`. No merge or online game was performed.

## Changes

- Endgame: reject pickup chains whose optimistic travel, pickup, truck return and load time exceed the remaining rounds. Carried goods can then be delivered instead. Path tolls are not treated as elapsed time.
- Weighted pickup estimates: follow reverse distance maps using the entry toll plus remaining distance when selecting a shelf access cell.
- Honor the collision-exempt bottom-right spawn, including stacked bots.
- Cache keys include actual walls, item ids/types/positions and truck load cells, rather than only dimensions and counts.
- Clear movement history at round zero; ignore orders marked complete. Keep null countdown/order handling and infinite shelf reuse.

## Validation

Python 3.12.14, stdlib only. Twelve deterministic regression tests pass, including a stdin/stdout subprocess test. Eight of those tests fail against the frozen v4.0 baseline, as expected. Baseline source matches GitHub blob `7fd8cde21b1734e4d5d7ffb1abf28b11d6290a40` byte for byte.

Final candidate: ten untouched seeds 1000–1009 × five stores × two simulators × two bots = 200 completed simulated games (100 paired comparisons). Null docked-truck countdowns were enabled. Zero caught bot exceptions for either version.

| Simulator | Store | v4.0 mean | Candidate mean | Delta | W / T / L |
|---|---|---:|---:|---:|---|
| minisim | easy | 106.6 | 106.6 | +0.0 | 0 / 10 / 0 |
| minisim | medium | 187.4 | 187.4 | +0.0 | 0 / 10 / 0 |
| minisim | hard | 215.1 | 215.1 | +0.0 | 0 / 10 / 0 |
| minisim | expert | 258.5 | 258.5 | +0.0 | 0 / 10 / 0 |
| minisim | nightmare | 599.9 | 599.9 | +0.0 | 0 / 10 / 0 |
| minisim_protocol | easy | 107.4 | 107.2 | -0.2 | 6 / 2 / 2 |
| minisim_protocol | medium | 184.5 | 184.9 | +0.4 | 3 / 7 / 0 |
| minisim_protocol | hard | 206.7 | 209.2 | +2.5 | 8 / 2 / 0 |
| minisim_protocol | expert | 237.3 | 238.1 | +0.8 | 5 / 3 / 2 |
| minisim_protocol | nightmare | 561.9 | 559.6 | -2.3 | 1 / 4 / 5 |

**Interpretation:** robustness and targeted behavior are improved. Score changes are small and mixed; these data do not establish a general score improvement. In particular Easy and Nightmare regress slightly in the corrected simulator. Keep this as a candidate for official-engine validation, rather than promoting it on score grounds.

## Timing

Decision timings exclude the simulator’s deepcopy and step logic. The following are worst individual-game p95 and worst observed decision time across the final validation suite. They are measurements on this host, not a live service latency guarantee.

| Version | Worst game p95 (ms) | Slowest decision (ms) |
|---|---:|---:|
| v4.0 | 14.41 | 499.32 |
| v4.1 candidate | 26.12 | 453.23 |

## Rejected changes and development measurements

A stricter movement ranking that includes the next-cell toll was tested and rejected. It concentrated traffic and reduced scores, even though its static path costs were correct. The final bot fixes weighted shelf-goal estimation while retaining v4.0’s local traffic heuristic; it does not promise toll-optimal executed routes.

- `results/development.json`: 20 seeds 0–19, both simulators, routing prototype without the endgame filter. Its `new: bot` refers to `routing-rejected.patch` applied to the baseline.
- `results/endgame-development.json`: 10 seeds 0–9, corrected simulator, same strict routing plus endgame. Its `new: bot` refers to `routing-endgame-rejected.patch` applied to the baseline.
- `results/flexible-development.json`: 10 seeds 0–9, corrected simulator, final candidate. The historical module alias `bot_v41_flexible` is byte-identical to the published `bot.py`.
- `results/validation.json`: final candidate and frozen v4.0 on untouched seeds; includes SHA-256 source fingerprints.

## Limits of the simulators

Neither simulator is the official game engine. Maps, orders and trip generation are synthetic. The original `minisim.py` is preserved unchanged; it exposes the next order during departure, uses a different spawn, and omits `max_rounds`, so the final bot’s endgame filter is inactive there. The corrected `minisim_protocol.py` comes from the earlier candidate branch `02e72c629e9a0d84cb36194ae5ccc966258f9156`; it preserves the completed leaving order, moves spawn to bottom-right, adds `max_rounds` and resets v4 state consistently. Its timing and maps are still synthetic.

The complete-order flag test is defensive (it deliberately supplies an inconsistent unfinished-but-complete order), and same-count cache changes concern process reuse or changed layouts; they are not claims that these malformed/changing states occur normally in the official game.

Protocol reference: https://github.com/aleamu27/grocerybot/blob/e98f197e4145a2a910c453b52bf0b3a768ca1eb5/PROTOCOL.md

## Reproduce

From the repository root:

```sh
python3 -m unittest discover -s grocerybot -v
cd grocerybot
python3 benchmark.py --start 1000 --seeds 10 --null-countdown --output results/validation-rerun.json
```

Use `--engines minisim_protocol` for the corrected suite only. The paired benchmark gives both versions the same seed; their differing completed orders can still consume the synthetic RNG differently. No statistical significance or official/ranked performance claim is made.
