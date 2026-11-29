# Nightmare regression review — 2026-11-11

**Decision: keep the existing PR bot unchanged and do not merge yet.** Two
traffic-policy adjustments improved selected cases but failed broader checks.
Their patches and scores are retained as rejected experiments, not production
changes. The benchmark runner now supports explicit bot files and fresh seeds.

## Reproduced regressions

The original PR bot is commit `44f7724da6b128bcf8dfc2f882b32e66109fbb9d`
(SHA-256 `6bb3db59cdc6466eb866943acf8ec9a5b22fdbc4de0362adeb0383f7b65b901d`).
The comparison below is against the frozen pre-PR `bot_v41.py`.

| Nightmare map/order seeds | v4.1 | Original PR | Last scoring round, original PR |
|---|---:|---:|---:|
| 101 / 1101 | 80 | 68 | 259 |
| 1003 / 2003 | 106 | 46 | 165 |
| 1005 / 2005 | 40 | 39 | 108 |
| 1006 / 2006 | 59 | 50 | 198 |

The trace reports zero-based rounds; this table uses completed-round counts.
The unmodified official engine reproduces all four score drops without caught
bot exceptions. `results/nightmare-review/diagnosis.json` keeps the compact trace.

At round 133 of 1003/2003, bot 3 is fetching goods for a returning truck
(priority 2) and bot 4 is delivering (priority 0). The boxed-opponent exception
forces bot 3 to retreat. Further retreat checks recur in the same corridor.
The public observation is saved in
`fixtures/nightmare-1003-2003-round-133.json`, with round normalized to zero.
Replaying that observation from a reset planner reproduces bot 3 moving north
with the original PR rule and waiting with the restricted rule.

This identifies a mechanism for the 1003 regression, not a universal cause for
every low score. Restricting pickup-task retreat raises the full 1003 game to
107, but changes to traffic also change later pickups and assignments. The
other three reproduced regressions remain with that restriction.

## Rejected adjustments

1. **Wait before reversing right of way.** Require the existing stuck counter
   to reach 2 before the boxed-opponent exception can apply. This improves some
   development cases but reduces Nightmare means from 88.0 to 83.5 on the
   original ten pairs and from 47.6 to 46.8 on pairs 3000–3009. It also hurts
   Expert. Rejected; the stuck counter is not a reliable consecutive-round
   measure because movement retries can update it more than once per round.
2. **Restrict the exception to waiting/parking bots.** Require priority >= 3,
   retaining the existing requirement that the opponent has higher priority.
   This preserves Hard 991/1991 at 189 and fixes the largest known Nightmare
   regression, but reduces held-out scores. Rejected.

Initial probes also tried occupancy-aware escape checks and a parking-only
exception. Neither justified promotion to the final validation stage.

### Official CLI evaluation-v1: restricted exception

All 30 baseline/candidate subprocess games completed without reported failures.
Maximum per-game response p95 was 16.20 ms for the rejected candidate.

| Difficulty | Original PR mean | Rejected candidate mean |
|---|---:|---:|
| Easy | 122.00 | 122.00 |
| Medium | 157.67 | 157.67 |
| Hard | 185.00 | 185.00 |
| Expert | 172.67 | 172.67 |
| Nightmare | 146.33 | 174.67 |

This attractive result did not generalize. The CLI suite was already known;
it was not used as an unseen validation set.

### Separate validation: seeds 4000–4009 / 5000–5009

The restricted-exception candidate was frozen before inspecting these 50 pairs.
All three bots ran the same official `GameSession` in-process, for 150 games.
Each difficulty has ten paired scenarios. These tests do not include CLI
subprocess overhead or prove ranked performance.

| Difficulty | v4.1 mean | Original PR mean | Rejected candidate mean |
|---|---:|---:|---:|
| Easy | 123.8 | 123.8 | 123.8 |
| Medium | 119.2 | 127.2 | 119.2 |
| Hard | 141.2 | 141.2 | 141.2 |
| Expert | 140.8 | 141.2 | 140.8 |
| Nightmare | 42.7 | 59.0 | 50.8 |

On held-out Nightmare there is one win, eight ties and one loss versus the
original PR. The loss outweighs the win. This is insufficient evidence to
replace the current strategy. The original PR itself still has unresolved
regressions and is not recommended for merging yet.

`results/nightmare-review/rejected-comparisons.json` records all five expanded
comparisons, seed pairs, source hashes, individual scores and error/timing
summaries. In that file, `bot` means the experiment candidate named by the run
label, not the retained `bot.py`. Pairs 3000–3009 were inspected during
development; they are not held out for the restricted-exception candidate.
All expanded comparisons recorded zero caught bot exceptions.

## Reproduction

The same official CLI wheel/environment from the earlier report was reused:
CLI 0.1.0a1, ruleset `trucks-5249cb9ed78446a2`, wheel SHA-256
`66051584b7bdc31eebd2a63de4541f022d5c9f85d0d0847b969a0b3133feb1bf`.
No online play, login or ranked attempts were used.

From the repository root, create the frozen comparison bots in a scratch folder:

```sh
mkdir -p work/review-bots
git show 44f7724da6b128bcf8dfc2f882b32e66109fbb9d:grocerybot/bot.py > work/review-bots/bot_queue_v1.py
cp work/review-bots/bot_queue_v1.py work/review-bots/bot_parking.py
patch work/review-bots/bot_parking.py < grocerybot/results/nightmare-review/rejected-parking.patch
/path/to/official-venv/bin/python grocerybot/compare_official.py work/validation.json --bots grocerybot/bot_v41.py work/review-bots/bot_queue_v1.py work/review-bots/bot_parking.py --start-seed 4000 --seeds 10
```

The reproduced candidate is named `bot_parking` in the new output; it corresponds
to `bot` in the committed restricted-exception experiment reports. For the wait
experiment, use `rejected-patient.patch` instead. Fresh checks can use another
uninspected seed range; retain the bot sources unchanged while a run is active.

The CLI reports and rejected patches live in `results/nightmare-review/`.
The retained bot's full 14-test suite and optional setup script pass.

## Next engineering change

Replace one-step yielding with a persistent corridor-escape plan that reaches
a passing point and allows the carrier through before resuming its task.
Track blocked observations once per round, independently of planning retries.
Use the Hard and Nightmare observations as regression fixtures, then validate
on another unseen seed range. Avoid selecting a policy solely because it fixes
1003/2003 or improves evaluation-v1.
