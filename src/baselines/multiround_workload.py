"""Consecutive FedAvg rounds over one retained simulated Raft cluster."""
from copy import deepcopy

from ..core.types import Role
from ..fl.planner_gate import ProvisionalAggregatorState
from .benchmark_relay import digest, identity
from .benchmark_workload import Work, task
from .multiround_scenarios import fault_plan, releases


class MultiRoundWork(Work):
    def __init__(self, seed, case, nodes, method, rounds):
        super().__init__(seed, case, nodes, method)
        if rounds < 2:
            raise ValueError("multi-round workload needs at least two rounds")
        self.seed, self.case, self.rounds = seed, case, rounds
        self.checkpoint_round = 2
        self.faults, self.round_records, self.commits = [], [], []
        self.round_start_ms = None
        self.round_base = None
        self.round_traffic_start = None
        self.round_retry_start = 0

    def start_round(self, round_id, start, leader):
        if self.client.receipts.round_id != round_id:
            raise AssertionError("prepared model and logical round diverged")
        peers = tuple(self.nodes)
        self.round_start_ms = start
        self.round_base = self.client.receipts.version
        self.round_traffic_start = dict(self.nodes["0"].network.category_bytes)
        self.round_retry_start = self.nodes["0"].network.direct_retry_bytes
        self.releases = releases(self.seed, self.case, round_id, start, peers)
        for event in fault_plan(self.case, round_id, start, leader, peers):
            self.faults.append(event)
            self.nodes["0"].network.add_fault(event)
        for peer, when in self.releases.items():
            self.clock.call_at(when, lambda p=peer: self.prepare(p))
        self.events.append(dict(kind="round_start", round=round_id, at=start,
                                leader=leader, base=self.round_base))

    def observe(self, node):
        session = self.sessions[node.node_id]
        cursor = session.cursor
        super().observe(node)
        if node.role is not Role.LEADER:
            return
        for index in range(cursor, session.cursor):
            command = node.log[index].value
            if isinstance(command, dict) and command.get("type") == "fl_update":
                self.commits.append(dict(at=self.clock.now_ms, round=command["round"],
                                         client=command["client"], key=identity(command),
                                         digest=digest(command), index=index))

    def _round_record(self, node):
        round_id = self.checkpoint_round - 1
        entries = [e.value for e in node.log[:node.commit_index + 1]
                   if isinstance(e.value, dict) and e.value.get("type") == "fl_update"
                   and e.value["round"] == round_id]
        chosen, conflicts = {}, 0
        for command in entries:
            key = identity(command)
            if key in chosen and chosen[key] != command:
                conflicts += 1
            chosen.setdefault(key, command)
        categories = self.nodes["0"].network.category_bytes
        categories = {key: categories.get(key, 0)-self.round_traffic_start.get(key, 0)
                      for key in categories}
        record = dict(round=round_id, start_ms=self.round_start_ms,
                      ready_ms=dict(self.releases), base_digest=self.round_base,
                      accepted=[dict(key=key, payload_digest=digest(command))
                                for key, command in chosen.items()],
                      committed_log_entries=len(entries),
                      repeated_log_entries=len(entries)-len(chosen),
                      conflicting_log_entries=conflicts,
                      unique_contributors=len({key[3] for key in chosen}),
                      checkpoint_ms=self.clock.now_ms, model_digest=self.sessions[node.node_id].book.version,
                      accuracy=self.sessions[node.node_id].book.task.test_accuracy(),
                      leader=node.node_id, term=node.current_term, bytes_by_kind=categories,
                      direct_retry_bytes=self.nodes["0"].network.direct_retry_bytes-self.round_retry_start)
        self.round_records.append(record)
        self.events.append(dict(kind="round_checkpoint", round=round_id,
                                at=self.clock.now_ms, digest=record["model_digest"]))

    def persist(self, node, token):
        if token[3] != self.checkpoint_round:
            self.checkpoints.pop(node.node_id, None)
            return
        if self.checkpoint_round == self.rounds + 1:
            super().persist(node, token)
            if self.finished is not None and len(self.round_records) < self.rounds:
                self._round_record(node)
            return
        if self.checkpoints.pop(node.node_id, None) != token:
            return
        if (node.role is not Role.LEADER or node.current_term != token[0]
                or node.boot_id != token[1] or node.node_id in node.network.crashed):
            self.cancelled += 1
            self.events.append(dict(kind="checkpoint_cancelled", at=self.clock.now_ms,
                                    peer=node.node_id))
            return
        self.written.append((node.node_id, self.clock.now_ms))
        self._round_record(node)
        book = self.sessions[node.node_id].book
        self.client.parameters = [value.copy() for value in book.task.parameters]
        self.client.receipts.round_id, self.client.receipts.version = book.round_id, book.version
        self.updates, self.sent, self.buffers = {}, {}, []
        self.queues = {peer: ProvisionalAggregatorState() for peer in self.nodes}
        self.checkpoint_round += 1
        self.start_round(book.round_id, self.clock.now_ms + 100, node.node_id)

    def result(self):
        result = super().result()
        reference = task(self.seed, len(self.nodes))
        expected = []
        for _ in range(self.rounds):
            reference.run_round()
            expected.append(reference.receipts.version)
        observed = [row["model_digest"] for row in self.round_records]
        result.update(rounds_intended=self.rounds, rounds_completed=len(observed),
                      round_records=deepcopy(self.round_records), commits=self.commits,
                      expected_digests=expected, trajectory_exact=observed == expected[:len(observed)],
                      reference_digest=expected[-1],
                      exact_model=bool(self.finished and observed == expected),
                      session_ms=self.completion-900 if self.completion is not None else None,
                      fits=self.client_fits, repeated_fits=self.client_fits-len(self.nodes)*len(observed),
                      uncommitted_updates=max(0, self.client_fits-
                          max(s.book.applied_count for s in self.sessions.values())))
        return result
