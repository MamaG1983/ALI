# Grocery Bot v2 AI

`ai.py` plays a whole v2 match: claims batches of orders per truck, runs the 20 shop robots
(pre-picking for trucks that are on their way home) and sends trucks on fast routes.
Standard library only.

    grocerybot practice --difficulty medium --seed 1
    grocerybot benchmark --seeds 1-3 --baseline reference

Offline, 3 seeds on medium, through the CLI: 17 212 points (reference AI: 9 052, starter: 998).

`harness.py` is an in-process runner on the engine from the unpacked grocerybot.pyz
(set PYZ at the top). Use PYTHONHASHSEED=0 so runs are reproducible.
