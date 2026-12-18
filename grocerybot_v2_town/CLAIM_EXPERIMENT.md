# Claim experiment — 18.12.2026 (not approved for ranked)

## Candidate
- Current traffic and remaining truck-edge travel time feed a multi-source shortest-time estimate.
- Compare eligible own trucks on the same candidate pool before building the next batch.
- Soft penalty for likely contested claims (18 points maximum); rival queue capacity and future actions are private.
- Account for provisional work assigned earlier in the same tick; recalculate from confirmed state next tick.
- Refresh the traffic cache on traffic-bucket changes.

Base: `712aac734224def8ccbdbe7653e1917a042270aa` (`lam=7.0`).
Official client: `grocerybot 0.1.0+58ced8f65bec`, SHA-256
`974111109173084a99ad628aba794b55d9f0e6967f1af8d8ec11817010da719d`.
Engine: `grocerybot-v2.11`, medium, Molde. Four built-in reference opponents, same
seed, player IDs, map and 600 ticks in each pair. Tests were run offline.

## Results — no merge

| Seed | Base score | Candidate score | Delta | Base contested losses | Candidate contested losses | Base in time | Candidate in time |
|---|---:|---:|---:|---:|---:|---:|---:|
| 41 | 22841 | 20963 | -1878 | 14 | 19 | 132 | 125 |
| 42 | 24577 | 24119 | -458 | 15 | 7 | 148 | 123 |
| Mean / total | 23709 | 22541 | -1168 (-4.93%) | 29 | 26 | 280 | 248 |

Base: 394 deliveries, 431 claims attempted. Candidate: 375 deliveries, 422 claims attempted.
Three candidate ticks exceeded 750 ms of policy wall time in concurrent in-process tests
(max 848.5 ms). Base: 0 (max 553.6 ms).
These wall times were measured with multiple simultaneous processes, not live server deadlines;
the in-process simulator does not discard slow replies.
The candidate passed six deterministic unit tests, and the official 120-tick Molde
practice smoke test (seed 43, one reference opponent) scored 2689, delivered 21,
and reported 0 missed ticks.

**Conclusion:** fewer total contested claims do not compensate for loss of deliveries,
on-time orders and score. The new algorithm is not a ranked-ready improvement.
Do not merge this experiment. Keep the existing ranked bot.

Next work: isolate competition penalty from global batch ordering and same-tick backlog,
reduce path computation cost (cache stationary-source trees), and benchmark each
change separately on multiple independent seeds and all seven ranked towns.
Rival blocked trucks are excluded because their returning flag is private; estimated
junction waits are an approximation, not exact server claim resolution.

## Reproduction

From repository root, copy the pinned original into a temporary module:
```sh
mkdir -p /tmp/mamag-claim-base
git show 712aac734224def8ccbdbe7653e1917a042270aa:grocerybot_v2_town/town_ai.py > /tmp/mamag-claim-base/town_ai_base.py
cd grocerybot_v2_town
python3 -m unittest -v test_claims.py
# Replace CLIENT with the path to the verified, pinned grocerybot.pyz file.
# The official CLI caches each town map after a practice run.
python3 CLIENT practice --town molde --ticks 1 --opponent none
for seed in 41 42; do
  for mod in town_ai_base town_ai; do
    PYTHONPATH=/tmp/mamag-claim-base python3 competitive_bench.py --client CLIENT --town molde --seed "$seed" --module "$mod"
  done
done
```

`competitive_bench.py` uses the bundled official engine's public observations rather
than live/hidden game data. It is an in-process benchmark; a real ranked network
deadline is not enforced. The candidate still has a wall-clock-based decision budget;
results may change under CPU contention. Repeat sequentially before drawing conclusions
about maximum latency or deterministic score. No API token is needed.
