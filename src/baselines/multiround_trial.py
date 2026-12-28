"""Run several logical Flower rounds on one continuously advancing Raft cluster."""
from hashlib import sha256

from .benchmark import Trial
from .benchmark_config import PEERS, START
from .benchmark_wire import encode
from .multiround_scenarios import CASES
from .multiround_workload import MultiRoundWork


class MultiRoundTrial(Trial):
    def __init__(self, seed, case, method, rounds=5, *, peers=PEERS):
        if case not in CASES:
            raise ValueError("unknown multi-round scenario")
        def factory(s, c, nodes, arm):
            return MultiRoundWork(s, c, nodes, arm, rounds)
        def empty_plan(seed, case, leader, observer, peers, work):
            return work.faults, []
        super().__init__(seed, case, method, peers=peers,
                         scenario_plan=empty_plan, work_factory=factory)
        self.rounds = rounds
        self.clock.call_at(START, lambda: self.work.start_round(1, START, self.leader))

    def run(self):
        limit = START + self.rounds * 1800 + 1000
        for tick in range(660, limit + 1, 10):
            self.clock.advance_to(tick)
            for peer, monitor in self.monitors.items():
                if peer in self.network.crashed:
                    continue
                self.work.observe(self.nodes[peer])
                monitor.tick()
                if tick % 40 == 0:
                    self.work.dispatch(peer, monitor)
            if self.work.finished is not None:
                break
        return self.result()

    def result(self):
        row = super().result()
        work = row["workload"]
        row["logical_schedule_id"] = sha256(encode([self.seed, self.case,
                                                      self.rounds, tuple(self.nodes)])).hexdigest()
        row["rounds_intended"] = self.rounds
        row["rounds_completed"] = work["rounds_completed"]
        row["session_ms"] = work["session_ms"]
        row["direct_retry_bytes"] = self.network.direct_retry_bytes
        if (not work["trajectory_exact"] or work["duplicate_applications"]
                or any(r.get("conflicting_log_entries", 0) for r in work["round_records"])
                or not row["prefix_consistent"]):
            row["status"] = "safety_error"
        return row
