"""Identical instrumentation for both bots in isolated benchmark folders."""
import json
from pathlib import Path
import time
import strategy

class Measured(strategy.Policy):
    def __init__(self, start):
        super().__init__(start)
        self.samples = []
        self.idle = self.count = 0

    def act(self, state):
        start = time.perf_counter_ns()
        reply = super().act(state)
        self.samples.append(time.perf_counter_ns() - start)
        self.count += len(reply["actions"])
        self.idle += sum(t["owner"] == self.me and t["status"] == "docked"
                         and not t["queue"] and not t["cargo"] for t in state["trucks"])
        if state["tick"] == self.ticks - 1:
            Path(__file__).with_name("metrics.json").write_text(json.dumps(
                dict(idle=self.idle, actions=self.count, ns=self.samples)))

        return reply

strategy.Policy = Measured
strategy.main()
