"""One FedAvg round with retained client updates and leader-local checkpoint work."""
from ..core.types import MessageType, Role
from ..core.streams import stream_seed
from ..fl.p2p_fl_task import P2PFLTask, make_non_iid_shards
from ..fl.update_receipts import ReplicatedUpdates
from ..fl.planner_gate import ProvisionalAggregatorState
from .benchmark_config import workload
from .benchmark_relay import ContributionRelay


def task(seed, size=5):
    return P2PFLTask(*make_non_iid_shards(num_peers=size, samples_per_peer=90,
                                          seed=stream_seed(seed, "benchmark_workload")))


class Work:
    def __init__(self, seed, case, nodes, method):
        self.nodes, self.method = nodes, method
        self.clock = nodes["0"].clock
        self.client = task(seed, len(nodes))
        self.sessions = {i: ReplicatedUpdates(node, task(seed, len(nodes))) for i, node in nodes.items()}
        self.releases = dict(zip(nodes, workload(seed, case, nodes), strict=True))
        self.queues = {i: ProvisionalAggregatorState() for i in nodes}
        self.updates, self.sent, self.buffers = {}, {}, []
        self.checkpoints, self.written = {}, []
        self.finished = None
        self.completion = None
        self.retried = self.rejected = 0
        self.client_fits = 0
        self.events = []
        self.cancelled = 0
        self.stage = None
        self.applied = set()
        self.duplicates = 0
        self.relay = ContributionRelay(self)

    def prepare(self, peer):
        self.updates[peer] = self.client.receipts.prepare(peer)
        self.client_fits += 1
        self.events.append(dict(kind="fit", peer=peer, at=self.clock.now_ms))

    def remaining(self, peer):
        return max(0., self.releases[peer] - self.clock.now_ms)

    def dispatch(self, peer, monitor):
        node = self.nodes[peer]
        if peer not in self.updates or self.finished is not None:
            return
        if self.method.delivery_ack and self.relay.confirmed_key(peer):
            return
        leader = node.leader_id
        pending = self.queues[peer]
        if self.method.buffer and (not leader or (monitor.gap and leader == monitor.target)):
            if not pending.active:
                pending.activate(node.current_term)
                pending.buffer_update(peer, self.updates[peer])
                self.buffers.append((peer, node.current_term, self.clock.now_ms))
            return
        if not leader:
            return
        if pending.active:
            pending.handover(node.current_term)
        if peer in self.sent:
            self.retried += 1
        self.sent[peer] = self.clock.now_ms
        self.events.append(dict(kind="submit_attempt", at=self.clock.now_ms,
                                peer=peer, leader=leader))
        command = self.updates[peer]
        if leader == peer:
            self.receive(node, command, node.current_term)
        else:
            message = node._message(leader, MessageType.MODEL_SYNC, dict(study_kind="client", command=command))
            node.network.send(message)
            self.relay.direct(peer, leader, command)

    def receive(self, node, command, term, via=None):
        if node.role != Role.LEADER or term != node.current_term:
            return
        session = self.sessions[node.node_id]
        status = session.submit(command)
        self.events.append(dict(kind="receipt", at=self.clock.now_ms, peer=node.node_id,
                                client=command["client"], status=status))
        self.rejected += int(status in ("closed", "duplicate"))
        if self.method.delivery_ack:
            self.relay.record_route(node, command, via)
            if status in ("closed", "duplicate"):
                self.relay.ack_committed(node, command, via)
        self.observe(node)
        return status

    def observe(self, node):
        session = self.sessions[node.node_id]
        before = session.book.round_id
        accepted = session.book.applied_count
        cursor = session.cursor
        session.sync()
        if self.method.delivery_ack and node.role is Role.LEADER:
            for index in range(cursor, session.cursor):
                command = node.log[index].value
                if isinstance(command, dict) and command.get("type") == "fl_update":
                    self.relay.committed(node, command, index)
        if session.book.applied_count > accepted:
            self.events.append(dict(kind="contribution_commit", at=self.clock.now_ms,
                                    peer=node.node_id, count=session.book.applied_count-accepted))
        if before < session.book.round_id:
            self.events.append(dict(kind="aggregation_start", at=self.clock.now_ms, peer=node.node_id))
            key = node.node_id, session.book.round_id
            self.duplicates += int(key in self.applied)
            self.applied.add(key)
            self.events.append(dict(kind="fedavg", at=self.clock.now_ms, peer=node.node_id,
                                    round=session.book.round_id-1, digest=session.book.version))
            self.events.append(dict(kind="aggregation_complete", at=self.clock.now_ms,
                                    peer=node.node_id, digest=session.book.version))
        if (node.role != Role.LEADER or session.book.round_id != getattr(self, "checkpoint_round", 2)
                or self.finished is not None
                or node.node_id in self.checkpoints):
            return
        token = (node.current_term, node.boot_id, self.clock.now_ms, session.book.round_id)
        self.checkpoints[node.node_id] = token
        self.events.append(dict(kind="checkpoint_begin", at=self.clock.now_ms, peer=node.node_id))
        self.clock.call_later(80, lambda: self.persist(node, token))

    def persist(self, node, token):
        if self.checkpoints.pop(node.node_id, None) != token:
            return
        if (node.role != Role.LEADER or node.current_term != token[0]
                or node.boot_id != token[1] or node.node_id in node.network.crashed):
            self.cancelled += 1
            self.events.append(dict(kind="checkpoint_cancelled", at=self.clock.now_ms, peer=node.node_id))
            return
        self.written.append((node.node_id, self.clock.now_ms))
        if self.finished is None:
            self.completion = self.clock.now_ms
            self.finished = self.sessions[node.node_id].book
            self.events.append(dict(kind="checkpoint_complete", at=self.completion, peer=node.node_id))

    def snapshot(self, leader):
        book = self.sessions[leader].book
        self.stage = dict(committed_contributions=book.applied_count, round=book.round_id,
                          pending_checkpoint=leader in self.checkpoints,
                          outstanding_prepared=max(0, len(self.updates)-book.applied_count),
                          received_updates=len({e.value["client"] for e in self.nodes[leader].log
                                if isinstance(e.value, dict) and e.value.get("type") == "fl_update"}))

    def result(self):
        reference = task(self.nodes["0"].network.seed, len(self.nodes))
        reference.run_round()
        book = self.finished
        committed = max(s.book.applied_count for s in self.sessions.values())
        result = dict(stage_at_fault=self.stage, completion_at_ms=self.completion,
                    first_fit_ms=min((e["at"] for e in self.events if e["kind"] == "fit"), default=None),
                    first_submit_ms=min((e["at"] for e in self.events if e["kind"] == "submit_attempt"), default=None),
                    first_receipt_ms=min((e["at"] for e in self.events if e["kind"] == "receipt"), default=None),
                    first_commit_ms=min((e["at"] for e in self.events if e["kind"] == "contribution_commit"), default=None),
                    round_ms=self.completion-min(self.releases.values()) if book else None,
                    digest=book.version if book else None, reference_digest=reference.receipts.version,
                    exact_model=book.version == reference.receipts.version if book else None,
                    accuracy=book.task.test_accuracy() if book else None,
                    fits=self.client_fits, repeated_fits=self.client_fits-len(self.updates),
                    uncommitted_updates=len(self.updates)-committed,
                    duplicate_applications=self.duplicates, retries=self.retried,
                    rejected_retries=self.rejected, cancelled_checkpoints=self.cancelled,
                    held_updates=len(self.buffers), events=self.events, releases=self.releases)
        if self.method.delivery_ack:
            report = self.relay.report()
            fits = {e["peer"]: e["at"] for e in self.events if e["kind"] == "fit"}
            report["readiness_to_commit_ms"] = [e["at"]-fits[e["peer"]]
                for e in report["events"] if e["kind"] == "committed_update" and e["peer"] in fits]
            result["relay"] = report
        return result
