# Grocerybot

A Python bot for the Grocery Bot truck-loading game. It coordinates pickups,
deliveries and traffic using only public game observations.

## Quick start

Install Python 3.9 or newer. The bot has no third-party dependencies. From the
repository root, run the offline tests:

```sh
python3 -m unittest discover -s grocerybot -v
```

On Linux/macOS, optionally create a virtual environment and run the checks:

```sh
sh grocerybot/setup.sh
```

Windows users can use `py -3 -m venv grocerybot/.venv` and
`grocerybot\.venv\Scripts\python -m unittest discover -s grocerybot -v`.

Configure the official CLI to launch `python3 -u /absolute/path/to/grocerybot/bot.py`.
The bot waits for newline-delimited JSON on stdin, so running it directly in a
terminal waits for input. See [the protocol](grocerybot/PROTOCOL.md) for examples.
Install the optional official CLI separately using the instructions at
https://grocerybot.no. No account is needed for its local offline benchmarks.

## Compare strategies offline

The frozen `bot_v41.py` is the baseline before the boxed-queue fix:

```sh
cd grocerybot
python3 benchmark.py --old bot_v41 --new bot --engines minisim_protocol --seeds 20 --output results/local-comparison.json
```

These simulators are synthetic; their scores are not official or ranked results.
Official engine test evidence is documented in `grocerybot/IMPROVEMENTS.md`.
The [Nightmare review](grocerybot/NIGHTMARE_REVIEW.md) documents remaining
regressions and rejected refinements. The PR is not ready for merging.

The optional official-engine runner also accepts fresh seeds and explicit bot
files, for example:

```sh
/path/to/official-venv/bin/python grocerybot/compare_official.py work/fresh.json --start-seed 6000 --seeds 10
```

## Traffic recovery

When two bots meet head-on, the higher-ID bot normally yields. If that bot is
boxed in by a queue, the opposing bot can now retreat to make space. This fixes
the reproduced Hard 991/1991 stall. Existing route weights and pickup strategy
are retained.
