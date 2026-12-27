"""Exchange only trained shared layers and install only from the local committed prefix."""
import numpy as np

from src.core.types import MessageType, Role
from src.ml.slow_loop import SlowFederatedAggregator
from .learning_state import head, save
from .native_encoder import digest, make_report, parse_report, validate_version, version


class EncoderExchange:
    def __init__(self, loop):
        self.loop, self.node = loop, loop.node
        self.aggregator = SlowFederatedAggregator()
        self.reports = {}
        self.term = None
        self.last_sent = None
        self.retry_at = 0
        self.checked_commit = -1
        self.aggregation_attempts = 0
        self.committed_versions = 0
        self.installed_versions = 0
        self.shared_checksum = self.aggregator.checksum(loop.fast_engine.classifier.get_encoder_weights())

    def reconcile(self):
        node, loop = self.node, self.loop
        if self.checked_commit == node.commit_index:
            return
        for index, value in node.committed_values():
            if index <= loop.index or not isinstance(value, dict):
                continue
            if value.get("type") != "encoder_version" or "schema" not in value:
                continue
            weights = validate_version(value, node)
            if value["version_id"] == loop.version:
                continue
            if value["base"] != loop.version and index > node.log.base:
                raise ValueError("encoder version chain mismatch")
            self.committed_versions += 1
            self.install(index, value, weights)
        self.checked_commit = node.commit_index

    def install(self, index, value, weights):
        loop, node = self.loop, self.node
        model = loop.fast_engine.classifier
        before = digest(head(model))
        loop.event("encoder_committed", index=index, committed=node.commit_index,
                   committed_version=value["version_id"], sources=value["sources"],
                   checksum=value["checksum"])
        loop.invalidate_advice()
        model.set_encoder_weights(weights)
        loop.version, loop.index = value["version_id"], index
        loop.samples, loop.confidence = 0, 0.
        self.reports.clear()
        self.shared_checksum = self.aggregator.checksum(model.get_encoder_weights())
        loop.last_update = loop.clock.now_ms
        save(loop)
        self.installed_versions += 1
        loop.event("encoder_installed", index=index, committed=node.commit_index,
                   checksum=self.shared_checksum, head_before=before,
                   head_after=digest(head(model)))

    def tick(self):
        node, loop = self.node, self.loop
        self.reconcile()
        if self.term != node.current_term:
            self.reports.clear()
            self.term = node.current_term
        if node.role is Role.LEADER:
            self.propose()
        if not loop.samples or not node.leader_id or node.role is Role.CANDIDATE:
            return
        key = (node.current_term, node.leader_id, loop.version, loop.samples)
        if key == self.last_sent and loop.clock.now_ms < self.retry_at:
            return
        payload = make_report(loop.fast_engine, node, loop.version, loop.samples, loop.confidence)
        if payload["checksum"] == self.shared_checksum:
            return
        if node.role is Role.LEADER:
            self.accept(payload, node.node_id, node.boot_id)
        else:
            message = node._message(node.leader_id, MessageType.ENCODER_REPORT, payload)
            sent = node.network.send(message)
            loop.event("encoder_sent", leader=node.leader_id, sent=sent,
                       checksum=payload["checksum"], samples=loop.samples)
        self.last_sent = key
        self.retry_at = loop.clock.now_ms + 10 * loop.heartbeat_ms

    def receive(self, message):
        node = self.node
        if (not self.loop.share or node.role is not Role.LEADER or message.term != node.current_term
                or node.peer_boot_ids.get(message.sender_id) != message.boot_id):
            return
        self.reconcile()
        self.accept(message.payload, message.sender_id, message.boot_id)

    def accept(self, payload, sender, boot):
        node, loop = self.node, self.loop
        if self.term != node.current_term:
            self.reports.clear()
            self.term = node.current_term
        try:
            report = parse_report(payload, sender, boot, node.current_term, loop.version)
            if payload["checksum"] == self.shared_checksum:
                raise ValueError("unchanged shared encoder")
            previous = self.reports.get(sender)
            if previous and payload["total"] <= previous[0]["total"]:
                if previous[0] != payload:
                    raise ValueError("stale or conflicting encoder report")
                return
        except (ValueError, TypeError, KeyError, OverflowError) as error:
            loop.event("encoder_rejected", peer_id=sender, reason=str(error))
            return
        self.reports[sender] = (payload, report)
        loop.event("encoder_received", peer_id=sender, samples=report.sample_count,
                   checksum=payload["checksum"], source_boot=boot)

    def propose(self):
        node, loop = self.node, self.loop
        pending = node.log[node.commit_index + 1:]
        for entry in pending:
            value = entry.value
            if isinstance(value, dict) and value.get("type") == "encoder_version" and "schema" in value:
                if not any(item.term == node.current_term for item in pending):
                    validate_version(value, node)
                    node.propose(value)
                return
        eligible = [self.reports[k] for k in sorted(self.reports)
                    if k == node.node_id or self.reports[k][0]["boot"] == node.peer_boot_ids.get(k)]
        if len(eligible) < node.majority:
            return
        self.aggregation_attempts += 1
        weights = self.aggregator.aggregate([item[1] for item in eligible])
        if not all(np.isfinite(a).all() for a in weights.values()):
            raise ValueError("nonfinite aggregate")
        value = version(weights, loop.version, [item[0] for item in eligible])
        validate_version(value, node)
        loop.event("encoder_aggregated", sources=value["sources"], checksum=value["checksum"],
                   trim_per_tail=int(len(eligible) * self.aggregator.trim_ratio))
        index = node.propose(value)
        loop.event("encoder_proposed", index=index, proposed_version=value["version_id"])
