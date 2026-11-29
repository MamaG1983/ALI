# Queue recovery and setup improvements — 2026-11-08

Follow-up: [Nightmare review, 2026-11-11](NIGHTMARE_REVIEW.md). The original
strategy remains unchanged; proposed refinements failed held-out validation.

## Changes

- Allow a lower-priority bot to retreat when its head-on opponent is boxed in.
  Previously the lower-ID bot waited for the higher-ID bot to yield, even when
  another bot behind that carrier made retreat impossible.
- Ignore non-object JSON input with a stderr diagnostic instead of crashing.
- Add a dependency-free quick start, optional virtual-environment setup script,
  frozen v4.1 comparison bot, and a reproducible official-engine comparison.

The Hard 991/1991 fixture captures the public observation at round 99, with the
round normalized to zero to reset planner history. Bot 2 retreats north and
bots 3 and 4 can follow in ID order. A regression test checks that behavior.

## Verification

All 14 stdlib unit/protocol tests pass. `sh grocerybot/setup.sh` creates the
environment and passes the same tests. Windows instructions are provided but
were not run on Windows.

Official CLI 0.1.0a1, downloaded on 2026-11-08 from grocerybot.no, was checked
against the installer SHA-256:
`66051584b7bdc31eebd2a63de4541f022d5c9f85d0d0847b969a0b3133feb1bf`.
The wheel differs from the one in the earlier report; the ruleset remains
`trucks-5249cb9ed78446a2`. All comparisons below use the same current engine for
both the frozen v4.1 baseline and candidate.

### Official CLI evaluation-v1

Three paired cases per difficulty, each launched as a separate bot process:

| Difficulty | Baseline mean | Candidate mean |
|---|---:|---:|
| Easy | 122.00 | 122.00 |
| Medium | 157.67 | 157.67 |
| Hard | 124.33 | 185.00 |
| Expert | 172.67 | 172.67 |
| Nightmare | 98.67 | 146.33 |

The Hard 991/1991 score rises from 7 to 189. Across evaluation-v1 there are
3 wins, 11 ties and 1 loss. All 30 bot processes complete without a reported
CLI failure. See `results/boxed-queue/evaluation-{baseline,candidate}.json`.

Reproduction, from `grocerybot/` in an environment containing the official CLI:

```sh
grocerybot --json benchmark --suite evaluation-v1 --save queue-baseline -- python3 -u bot_v41.py
grocerybot --json benchmark --suite evaluation-v1 --compare queue-baseline -- python3 -u bot.py
```

Use a fresh baseline name when rerunning. The runs in this report set
`GROCERYBOT_DATA_DIR` and `GROCERYBOT_CONFIG_DIR` to isolated workspace folders.

### Additional official engine seed pairs

`compare_official.py` runs 10 fixed pairs per difficulty through unmodified
`GameSession` in-process, checking for bot exceptions and fingerprinting sources.
These 100 games supplement rather than replace the CLI transport tests.

| Difficulty | Baseline mean | Candidate mean | Wins / ties / losses |
|---|---:|---:|---:|
| Easy | 128.0 | 128.0 | 0 / 10 / 0 |
| Medium | 132.5 | 137.6 | 2 / 6 / 2 |
| Hard | 147.1 | 172.3 | 4 / 4 / 2 |
| Expert | 171.9 | 176.0 | 3 / 5 / 2 |
| Nightmare | 78.5 | 88.0 | 4 / 3 / 3 |

```sh
/path/to/official-venv/bin/python compare_official.py results/local-official.json
```

Raw seed pairs, scores and source hashes are in
`results/boxed-queue/paired-official.json`. These fixed local samples do not
establish ranked performance. Individual regressions remain; keep the change
as a draft for review and further traffic-recovery work.

## Decisions

A general change to weighted movement ranking regressed synthetic Hard and
Expert scores and was discarded. Unrestricted boxed-queue retreat reduced
the additional Nightmare mean from 78.5 to 61.9 and was also discarded. The
retained rule requires the retreating bot to have lower task priority than
the boxed-in opponent. Existing lane costs and pickup assignment are unchanged.
