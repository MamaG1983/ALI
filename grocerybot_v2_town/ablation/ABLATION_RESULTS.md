# Claim ablation — 19.12.2026 (do not merge)

Compared the three ideas in PR #21 independently. The ranked/default branch remains unchanged.

## Method

- Base commit `712aac734224def8ccbdbe7653e1917a042270aa`, `lam=7.0`.
- Combined experiment commit `e13d423a1d23baa1b7abe9c00aa3718c6bfb74d6`.
- Official pinned `grocerybot.pyz`: v2.11 engine, SHA-256
  `974111109173084a99ad628aba794b55d9f0e6967f1af8d8ec11817010da719d`.
- Molde, medium, 600 ticks, four built-in reference opponents, seeds 41 and 42.
- Six new complete offline games. Baseline scores are the exact matched seeds from the preceding 18.12 experiment, not newly rerun.
- All three generated variants passed Python compilation.
- The engine consumes public observations in-process; it does not enforce live reply deadlines. Six candidate games were run concurrently. Timing measurements and the base policy's wall-clock budget are machine/load dependent.

## Results

| Variant | Seed 41 | Seed 42 | Mean | Change vs base | Wins |
|---|---:|---:|---:|---:|---:|
| Base | 22 841 | 24 577 | 23 709 | — | — |
| Backlog only | 22 293 | 24 185 | 23 239 | −1.98% | 0/2 |
| Joint truck selection only | 21 612 | 24 150 | 22 881 | −3.49% | 0/2 |
| Rival risk only | 22 588 | 23 093 | 22 840.5 | −3.66% | 0/2 |
| Combined (previous experiment) | 20 963 | 24 119 | 22 541 | −4.93% | 0/2 |

| Variant | Delivered (total) | On time (total) | Contested losses | Max policy wall time |
|---|---:|---:|---:|---:|
| Base | 394 | 280 | 29 | 553.6 ms |
| Backlog only | 385 | 257 | 40 | 276.5 ms |
| Joint only | 383 | 248 | 33 | 361.6 ms |
| Risk only | 378 | 278 | 43 | 365.0 ms |

No candidate policy tick exceeded 750 ms in the six new in-process games; this is not a live-network guarantee.

### Interpretations and limitations

- Updating provisional backlog was the least negative, but lowered deliveries and on-time arrivals. Its pessimistic estimate may delay useful claims; this is a hypothesis, not proven causation.
- Joint selection changed the truck/batch ordering without fixing the estimated delivery time or knowing rival queue capacity. It lowered on-time arrivals.
- Rival risk alone preserved nearly all on-time deliveries despite fewer delivered, but contested losses increased. Rival positions alone are not a reliable proxy for rival intent/capacity.
- No variant passed the first score gate. Do not deploy any change. Six additional ranked town maps were fetched successfully via official one-tick practice; full seven-town validation was deliberately not started because no variant qualified.
- Two fixed seeds and reference opponents cannot establish a universal ranking. Results are screening evidence, not statistical proof. CPU contention can vary the time-budget decisions.

## Reproduce

From the repository root (on PR #21 branch):
```sh
mkdir -p /tmp/mamag-ablation
git show 712aac734224def8ccbdbe7653e1917a042270aa:grocerybot_v2_town/town_ai.py > /tmp/mamag-ablation/town_ai_base.py
git show e13d423a1d23baa1b7abe9c00aa3718c6bfb74d6:grocerybot_v2_town/town_ai.py > /tmp/mamag-ablation/town_ai_combined.py
cp grocerybot_v2_town/ablation/{build_variants.py,competitive_bench.py,summarize_ablation.py} /tmp/mamag-ablation/
cd /tmp/mamag-ablation
python3 build_variants.py
python3 -m py_compile town_ai*.py
# Set CLIENT to the absolute path of the pinned, verified grocerybot.pyz.
python3 "$CLIENT" practice --town molde --ticks 1 --opponent none -- python3 -u town_ai_base.py
mkdir -p results
for seed in 41 42; do
  for module in town_ai_base town_ai_backlog town_ai_joint town_ai_risk; do
    python3 competitive_bench.py --client "$CLIENT" --town molde --seed "$seed" --module "$module" > "results/${seed}_${module}.json"
  done
done
python3 summarize_ablation.py results
```

Raw measured base and single-change rows are in `ablation_results.json`.
For next development, measure actual on-time reward loss stage by stage and improve dispatch timing or delivery ETA independently, before rerunning stronger and multi-town holdouts.
