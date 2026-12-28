"""Run a paired simulated Raft and FedAvg experiment. Faults belong to the controller."""
from dataclasses import asdict
from hashlib import sha256

from ..core.types import Role, FaultType
from .benchmark_config import START, HORIZON, PEERS, schedule
from .benchmark_detector import Monitor
from .benchmark_report import leader_quorum_available, timeline, training_accounting
from .benchmark_training import copies
from .benchmark_wire import cluster, encode
from .benchmark_workload import Work


class Trial:
    def __init__(self, seed, case, method, learners=(), *, peers=PEERS, scenario_plan=None,
                 work_factory=Work):
        self.seed, self.case, self.method = seed, case, method
        self.network, self.nodes = cluster(seed, peers=peers)
        self.clock = self.network.clock
        self.slow = []
        self.work = work_factory(seed, case, self.nodes, method)
        local = copies(learners) if learners else [None]*len(peers)
        self.inherited = [learner.engine.trained_labels for learner in local if learner is not None]
        self.inherited_replay = [learner.replays for learner in local if learner is not None]
        if method.detector == "ml" and not learners:
            raise ValueError("missing trained models")
        self.monitors = {}
        for peer, learner in zip(peers, local, strict=True):
            node = self.nodes[peer]
            self.monitors[peer] = Monitor(node, method, learner, lambda p=peer: self.work.remaining(p))
            self.network.receivers[peer] = self.receiver(node)
        self.clock.advance_to(650)
        leaders = [n for n in self.nodes.values() if n.role == Role.LEADER]
        if len(leaders) != 1:
            raise RuntimeError("no unique leader before experiment")
        for node in self.nodes.values():
            node.pre_vote, node.check_quorum = method.pre_vote, method.check_quorum
            node._leader_since_ms = self.clock.now_ms
            node._quorum_acks.clear()
        self.leader = leaders[0].node_id
        self.observer = next(p for p in peers if p != self.leader)
        self.events, self.slow = (schedule(seed, case, self.leader, self.observer, peers)
                                  if scenario_plan is None else scenario_plan(
                                      seed, case, self.leader, self.observer, peers, self.work))
        for event in self.events:
            self.network.add_fault(event)
        self.clock.call_at(START, lambda: self.work.snapshot(self.leader))

    def lag(self, peer):
        return sum(delay for p, start, end, delay in self.slow
                   if peer == p and start <= self.clock.now_ms < end)

    def receiver(self, node):
        def receive(msg):
            lag = self.lag(node.node_id)
            if lag:
                self.clock.call_later(lag, lambda: self.deliver(node, msg, lag))
            else:
                self.deliver(node, msg, lag)
        return receive

    def deliver(self, node, msg, lag):
        if node.node_id in self.network.crashed:
            return
        kind = msg.payload.get("study_kind")
        monitor = self.monitors[node.node_id]
        monitor.observe_dispatch(lag)
        if kind == "client":
            self.work.receive(node, msg.payload["command"], msg.term)
        elif kind in ("relay_first", "relay_second", "receipt_ack",
                      "relay_ack_second", "relay_ack_first"):
            self.work.relay.handle(node, msg)
        elif kind in ("ping", "pong"):
            monitor.echo(msg)
        else:
            node.receive(msg)
            monitor.contact(msg, lag)
        self.network.verify(node)
        self.work.observe(node)

    def run(self):
        for peer, when in self.work.releases.items():
            self.clock.call_at(when, lambda p=peer: self.work.prepare(p))
        for tick in range(660, START+HORIZON+1, 10):
            self.clock.advance_to(tick)
            for peer, monitor in self.monitors.items():
                node = self.nodes[peer]
                if peer in self.network.crashed:
                    continue
                self.work.observe(node)
                monitor.tick()
                if tick % 40 == 0:
                    self.work.dispatch(peer, monitor)
        return self.result()

    def truth(self, row):
        # Scoring alone consults the fault ledger, after decisions have executed.
        target, observer, at = row["target"], row["peer"], row["at"]
        active = [f for f in self.events if f.start_time <= at < f.end_time]
        if any(f.fault_type == FaultType.NODE_CRASH and target in f.target_nodes for f in active):
            return 1
        for f in active:
            if (f.fault_type in (FaultType.LINK_DROP, FaultType.ASYMMETRIC_LOSS)
                    and set(f.target_nodes) == {target, observer}):
                return 0
        return 2

    def result(self):
        net = self.network
        work = self.work.result()
        events = [dict(asdict(f), fault_type=f.fault_type.name) for f in self.events]
        votes = [dict(candidate=peer, term=term, at=at)
                 for (peer, term), at in net.election_times.items() if at >= START]
        leaders = [dict(term=t, peer=p, at=at) for t,(p,at) in net.leaders.items() if at >= START]
        end = max([f.end_time for f in self.events]+[s[2] for s in self.slow],
                  default=START+HORIZON)
        unnecessary = sum(item["peer"] != self.leader and item["at"] < end
                          and leader_quorum_available(self, item["at"]) for item in leaders)
        decisions = [dict(row, truth=self.truth(row)) for m in self.monitors.values()
                     for row in m.events if row["at"] >= START]
        funnel = [dict(row) for m in self.monitors.values() for row in m.funnel]
        latency = None if self.work.completion is None else max(0., self.work.completion-START)
        status = "complete" if work["exact_model"] else "incomplete" if self.work.finished is None else "mismatch"
        prefixes = [n.log[:n.commit_index+1] for n in self.nodes.values()]
        consistent = all(a[:min(len(a),len(b))] == b[:min(len(a),len(b))] for a in prefixes for b in prefixes)
        if not consistent or work["duplicate_applications"]:
            status = "safety_error"
        for entry in funnel:
            entry["final_recovery_status"] = status
            entry["workload_completed_at"] = self.work.completion
        return dict(seed=self.seed, case=self.case, method=self.method.name, status=status,
                    target=self.leader, observer=self.observer, faults=events, slowdown=self.slow,
                    schedule_id=sha256(encode([events, self.slow, work["releases"]])).hexdigest(),
                    recovery_ms=latency, handovers=unnecessary, elections=len(votes),
                    pre_vote_attempts=sum(n.pre_vote_attempts for n in self.nodes.values()),
                    failed_pre_vote_attempts=sum(n.pre_vote_attempts-n.pre_vote_successes
                                                 for n in self.nodes.values()),
                    check_quorum_stepdowns=sum(n.quorum_stepdowns for n in self.nodes.values()),
                    protocol_events={p: n.protocol_events for p, n in self.nodes.items()},
                    quorum_observations={p: n.quorum_observations for p, n in self.nodes.items()},
                    votes=votes, leaders=leaders, decisions=decisions, prefix_consistent=consistent,
                    funnel=funnel, training_accounting=training_accounting(self),
                    **timeline(self, funnel, votes),
                    commit_indices=[n.commit_index for n in self.nodes.values()],
                    messages=dict(net.messages), bytes_by_kind=dict(net.category_bytes),
                    accounting=net.accounting(),
                    traffic=net.traffic(), interruption_traffic=net.traffic(START),
                    traffic_detail=net.traffic_detail(),
                    online_updates=[m.learner.engine.trained_labels for m in self.monitors.values()
                                    if m.learner is not None],
                    workload=work)
