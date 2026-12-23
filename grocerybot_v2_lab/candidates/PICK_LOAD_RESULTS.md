# Paired pick/load test vs approved ranked bot

**Date:** 2026-12-23 (Europe/Oslo)  
**Baseline:** `grocerybot_v2_town/town_ai.py` @ `5647aa0`, SHA-256
`e499830386cc7247e19290e9d2a268b78e2825b2599fa2e0fbeb87f0d5f43038`  
**Engine:** offline `grocerybot.pyz` (medium, 7 towns)  
**Constraint:** ranked bot and `.github/ranked-bot.sha256` unchanged; no ranked runs.

## What was tested (isolated)

Ideas taken from local `exp-v2` (`uploads/town_ai_3c38.py`), stripped of
routing / multi-seed claims / endgame dispatch / traffic changes.

| Candidate | Change |
|-----------|--------|
| `bay` | Bay-aware `robots()` step 3 only |
| `bayr3` | Same + fully-loaded ready-hold 5→3 ticks |

**Not tested here (and not kept):** exp-v2 endgame, multi-seed batching,
bounded local-search claims, routing/traffic, GA.

## Solo benchmark (no opponents)

Seeds `1–5` × all 7 towns = **35** paired games.

| Bot | score sum | mean | delivered | on_time | docked_empty | docked_loading | docked_ready | out | returning |
|-----|-----------|------|-----------|---------|--------------|----------------|--------------|-----|-----------|
| base | 591445 | 16898.4 | 4235 | 2932 | 6.8% | 24.1% | 3.0% | 48.8% | 17.3% |
| bay | 588855 | 16824.4 | 4232 | 2870 | 6.5% | 23.7% | 3.0% | 49.4% | 17.3% |
| bayr3 | 591931 | 16912.3 | 4251 | 2929 | 6.5% | 23.8% | 2.6% | 49.4% | 17.7% |

Paired score Δ vs base:

| Candidate | mean Δ ± SE | W/T/L | load% Δ | ready% Δ |
|-----------|-------------|-------|---------|----------|
| bay | **−74.0 ± 114.5** | 17/0/18 | −0.40 | +0.02 |
| bayr3 | **+13.9 ± 97.5** | 13/0/22 | −0.27 | −0.34 |

## Mixed league (competitive)

Same setup as prior audit: seat 0 measured; opponents are lam7×2, lam6,
ReferenceBot, lam5.5, aggressive×2 (5 seats on Grimstad/Molde). Seeds
`1–4` × 7 towns = **28** paired games. Opponents always use baseline Policy
variants (`lam` / `min_gain` only).

| Bot | score sum | mean | delivered | on_time | place mean | top3 | docked_empty | docked_loading | docked_ready | out | returning |
|-----|-----------|------|-----------|---------|------------|------|--------------|----------------|--------------|-----|-----------|
| base | 612891 | 21889.0 | 5060 | 4133 | 2.36 | 24/28 | 1.4% | 32.3% | 3.0% | 49.0% | 14.2% |
| bay | 614139 | 21933.5 | 5066 | 4070 | 2.36 | 23/28 | 1.4% | 31.9% | 3.0% | 49.4% | 14.4% |
| bayr3 | 613414 | 21907.6 | 5064 | 4037 | 2.46 | 22/28 | 1.3% | 31.9% | 2.7% | 49.4% | 14.6% |

Paired score Δ vs base:

| Candidate | mean Δ ± SE | W/T/L | load% Δ | ready% Δ | top3 |
|-----------|-------------|-------|---------|----------|------|
| bay | **+44.6 ± 183.3** | 13/0/15 | −0.35 | −0.08 | 23 vs 24 |
| bayr3 | **+18.7 ± 163.1** | 15/0/13 | −0.37 | −0.31 | 22 vs 24 |

Mixed `docked_loading` (~32%) is in the same ballpark as ranked DIAG
(28–40% on 2026-12-22). Solo loading (~24%) understates the competitive
bottleneck.

## Verdict

| Change | Decision | Reason |
|--------|----------|--------|
| Bay-aware picking | **Rejected** | Score Δ within noise (solo −74±115, mixed +45±183). Tiny loading cut (~0.4 pp). On-time and mixed top3 do not improve. |
| Ready-hold 5→3 (with bay) | **Rejected** | Score Δ noise; mixed top3 worse (22/28). Aligns with KONTROLL: departure-rule noise. |
| Ranked bot update | **Not applied** | No measured improvement to ship. |

Loading wait is only weakly reduced. That matches KONTROLL: dock time is
mostly order arrival after the truck returns, not shelf-path inefficiency
in `robots()` step 3.

## Reproduce

```bash
# requires /tmp/gb/pyz engine + candidates under /tmp/gb/pick or lab paths
PROCS=4 python3 grocerybot_v2_lab/measure_pick.py base PATH/base.py solo 1,2,3,4,5 all
PROCS=4 python3 grocerybot_v2_lab/measure_pick.py bay PATH/cand_bay.py mixed 1,2,3,4 all PATH/base.py
```

Raw JSON from this run: `/tmp/gb/pick/{base,bay,bayr3}_{solo,mixed}.json`
(not committed; regenerate with the commands above).
