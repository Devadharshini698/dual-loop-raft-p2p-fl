"""Physical node runtime reusing the tested Raft state machine over UDP."""

from __future__ import annotations

import json
import math
import os
import threading
import time
from pathlib import Path
from typing import Any

from src.core.streams import generator

from src.core.raft_node import RaftNode, Role
from src.core.raft_validation import valid_message
from src.core.types import LogEntry, MessageType

from .clock import MonotonicClock
from .config import LabConfig, node_state_dir, validate_run_id
from .flower_manifest import submit_pending
from .learning import PhysicalLearningLoop
from .store import EvidenceLogger, StableStateStore, replace_file
from .transport import UdpRaftNetwork
from .replication import IncrementalRaftNode
from .secure_datagram import SecureDatagram
from .snapshot_node import SnapshotRaftNode, start_compaction
from .snapshot_log import SnapshotLog


class DurableRaftNode(SnapshotRaftNode):
    """Persist Raft safety state before emitting dependent messages."""

    def __init__(self, *args: Any, state_store: StableStateStore, **kwargs: Any) -> None:
        self.state_store = state_store
        self.peer_boot_ids: dict[str, int] = {}
        self.peer_log_indices: dict[str, int] = {}
        self.learning = None
        self.protocol_observer = None
        super().__init__(*args, **kwargs)
        self._restore()

    def receive(self, message) -> None:
        if not valid_message(message, self.node_id, self.peers):
            return
        known_boot = self.peer_boot_ids.get(message.sender_id, -1)
        if message.boot_id < known_boot:
            return
        if message.msg_type is MessageType.ENCODER_REPORT:
            if self.learning:
                self.learning.run_safe(self.learning.exchange.receive, message)
            return
        if message.msg_type is MessageType.WITNESS_RESP and not self._valid_reply(message):
            return
        self.peer_boot_ids[message.sender_id] = message.boot_id
        self.peer_log_indices[message.sender_id] = message.log_index
        if self.protocol_observer is not None:
            if self.learning:
                self.learning.run_safe(self.protocol_observer, message)
            else:
                self.protocol_observer(message)
        super().receive(message)

    def propose(self, value: Any) -> int:
        if self.role is not Role.LEADER:
            raise RuntimeError("only the leader can propose")
        json.dumps(value, allow_nan=False)
        self.validate_proposal(value)
        self.log.append(LogEntry(self.current_term, value))
        index = len(self.log) - 1
        self._acks[index] = {self.node_id}
        self._persist()
        self._broadcast_log()
        return index

    def _on_election_timeout(self, epoch: int) -> None:
        if epoch != self._election_epoch or self.node_id in self.network.crashed:
            return
        if self.role is Role.LEADER:
            return
        if self.learning:
            self.learning.run_safe(self.learning.election_started)
        self.role, self.leader_id = Role.CANDIDATE, None
        self.current_term += 1
        self.voted_for, self._votes = self.node_id, {self.node_id}
        self._persist()
        self._reset_election_timer()
        for peer in self.peers:
            self.network.send(self._message(peer, MessageType.VOTE_REQ))

    def _send_vote(self, target: str, granted: bool) -> None:
        self._persist()
        super()._send_vote(target, granted)

    def _become_leader(self):
        super()._become_leader()
        if self.learning:
            self.learning.run_safe(self.learning.event, "leader_elected")

    def _become_follower(self, term: int) -> None:
        super()._become_follower(term)
        self._persist()

    def _merge_leader_log(self, message) -> None:
        super()._merge_leader_log(message)
        self._persist()

    def _on_heartbeat_ack(self, message) -> None:
        before = self.commit_index
        super()._on_heartbeat_ack(message)
        if self.commit_index != before:
            self._persist()

    def _on_witness_request(self, message) -> None:
        target = str(message.payload.get("target"))
        if target not in self.peers or target == message.sender_id:
            return
        heard = self.peer_heard_map.get(target, float("-inf"))
        alive = self.clock.now_ms - heard <= 2 * self.heartbeat_interval_ms
        payload = {"target": target, "last_heard": heard if math.isfinite(heard) else None,
                   "probe_id": message.payload.get("probe_id"), "observer_boot": message.boot_id,
                   "age_ms": self.clock.now_ms - heard if math.isfinite(heard) else None,
                   "target_alive": alive,
                   "target_boot_id": self.peer_boot_ids.get(target)}
        self.network.send(self._message(message.sender_id, MessageType.WITNESS_RESP, payload))

    def _valid_reply(self, message):
        body = message.payload
        request = self.probes.requests.get(str(body.get("target")))
        if not request:
            return False
        number, term, boot, sent, expected = request
        age, target_boot = body.get("age_ms"), body.get("target_boot_id")
        if (message.sender_id not in expected or term != self.current_term
                or message.term != term or boot != self.boot_id
                or body.get("observer_boot") != boot or body.get("probe_id") != number
                or self.clock.now_ms - sent > 2 * self.heartbeat_interval_ms
                or type(body.get("target_alive")) is not bool
                or (age is not None and (type(age) not in (int, float) or not 0 <= age < math.inf))
                or (target_boot is not None and (type(target_boot) is not int or target_boot < 0))
                or (body["target_alive"] and (age is None or target_boot is None))):
            return False
        expected.remove(message.sender_id)
        return True

    def _on_witness_response(self, message) -> None:
        # A remote monotonic timestamp has no meaning on the local clock.
        if self.learning:
            self.learning.run_safe(self.learning.witness, message)

    def _restore(self) -> None:
        saved = self.state_store.read()
        self.current_term = int(saved.get("current_term", 0))
        self.voted_for = saved.get("voted_for")
        self.log = SnapshotLog([LogEntry(int(term), value) for term, value in saved.get("log", [])],
                               saved.get('snapshot'))
        self.commit_index = min(int(saved.get("commit_index", -1)), len(self.log) - 1)
        if self.commit_index < self.log.base:
            raise ValueError('durable commit index precedes snapshot')
        self._persist()

    def _persist(self) -> None:
        self.state_store.save_raft(self.current_term, self.voted_for, self.log,
                                   self.commit_index, self.boot_id, self.log.snapshot)
        if self.learning:
            self.learning.run_safe(self.learning.exchange.reconcile)


class PhysicalNodeRuntime:
    """Lifecycle, evidence, and status publication for one physical peer."""

    def __init__(self, config: LabConfig, node_id: str, run_id: str,
                 seed: int = 42) -> None:
        config.validate()
        validate_run_id(run_id)
        spec = config.node(node_id)
        self.config, self.spec, self.run_id = config, spec, run_id
        run_dir = Path(config.evidence_root) / run_id
        self.status_path = run_dir / f"status-{node_id}.json"
        state_path = node_state_dir(config, run_id, node_id) / f"{node_id}.json"
        self.state_store = StableStateStore(state_path)
        boot_id = self.state_store.start_incarnation()
        self.logger = EvidenceLogger(run_dir / f"{node_id}.jsonl", run_id, node_id, boot_id=boot_id)
        self.seed = seed
        addresses = {node.node_id: node.raft_address for node in config.nodes}
        peers = [node.node_id for node in config.nodes if node.node_id != node_id]
        key_file = os.environ.get("DUAL_LOOP_RAFT_KEY_FILE")
        if config.require_encryption and not key_file:
            raise ValueError("encrypted Raft requires DUAL_LOOP_RAFT_KEY_FILE")
        security = (SecureDatagram.from_file(node_id, boot_id, peers, key_file,
                    state_path.with_suffix('.replay.db')) if key_file else None)
        self.clock = MonotonicClock(self._clock_error)
        self.network = UdpRaftNetwork(node_id, addresses, self.clock, boot_id, security=security)
        self.node = DurableRaftNode(
            node_id, peers, self.clock, self.network, generator(seed, "native_election", node_id, boot_id),
            heartbeat_interval_ms=config.heartbeat_interval_ms,
            state_store=self.state_store,
        )
        self.learning = PhysicalLearningLoop(
            self.node, self.clock, self.logger, config.heartbeat_interval_ms, config=config,
            model_seed=int(generator(seed, "native_model", node_id).integers(2**32))
            if config.isolate_run else 42)
        self.node.learning = self.learning
        if config.recovery_policy != "standard":
            self.network.on_send = self.learning.sent
            self.network.on_receive = self.learning.arrived
            self.node.protocol_observer = self.learning.observe_message
        self._closed = False

    def start(self) -> None:
        manifest_dir = os.environ.get("DUAL_LOOP_FLOWER_MANIFEST_DIR")
        if manifest_dir and (self.config.snapshot_threshold or
                             any(node.host != "127.0.0.1" for node in self.config.nodes)):
            raise ValueError("manifest ingress requires a loopback cluster without compaction")
        if self.config.validation_manifest:
            manifest_dir = self.state_store.path.parent / "inbox"
        self.node.start()
        if manifest_dir:
            self.clock.call_later(0, lambda: self._poll_flower_manifests(manifest_dir))
        self.learning.start()
        start_compaction(self, self.config.snapshot_threshold)
        self.logger.write("node_started", self.clock.now_ms, boot_id=self.node.boot_id,
                          raft_address=list(self.spec.raft_address), pid=os.getpid(),
                          seed=self.seed, recovery_policy=self.config.recovery_policy)
        self.publish_status()

    def _poll_flower_manifests(self, directory):
        if not self._closed:
            submit_pending(self.node, directory)
            self.clock.call_later(self.config.heartbeat_interval_ms,
                                  lambda: self._poll_flower_manifests(directory))

    def run(self, stop: threading.Event, duration_s: float = 0.0,
            status_interval_s: float = 0.5) -> None:
        self.start()
        deadline = time.monotonic() + duration_s if duration_s > 0 else None
        while not stop.wait(status_interval_s):
            self.publish_status()
            if deadline is not None and time.monotonic() >= deadline:
                break

    def snapshot(self) -> dict[str, Any]:
        return {
            "schema": 1, "run_id": self.run_id, "node_id": self.node.node_id,
            "boot_id": self.node.boot_id, "term": self.node.current_term,
            "role": self.node.role.name, "leader_id": self.node.leader_id,
            "commit_index": self.node.commit_index, "log_length": len(self.node.log),
            "log_checksum": self.node.log.prefix_checksum(),
            "committed_checksum": self.node.log.prefix_checksum(self.node.commit_index),
            "snapshot_index": self.node.log.base,
            "checksum_algorithm": "sha256-chain-v1",
            "retained_log_entries": len(self.node.log.entries),
            "monotonic_ms": round(self.clock.now_ms, 3),
            "inbound_pending": self.clock.inbound_pending,
            "inbound_rejected": self.clock.inbound_rejected,
            "transport_encrypted": self.network.security is not None,
            "replay_protection_durable": self.network.security is not None,
            "security_rejections": self.network.security_rejections,
            "udp_sent_payload_bytes": dict(self.network.sent_payload_bytes),
            "process_cpu_ms": time.process_time_ns() / 1e6,
            **self.learning.status(),
        }

    def publish_status(self) -> dict[str, Any]:
        status = self.snapshot()
        self.status_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.status_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(status, separators=(",", ":")), encoding="utf-8")
        replace_file(temporary, self.status_path)
        self.logger.write("status", self.clock.now_ms, **{
            key: value for key, value in status.items()
            if key not in {"schema", "run_id", "node_id", "monotonic_ms"}
        })
        return status

    def close(self) -> None:
        if self._closed:
            return
        self.clock.close()
        self.learning.close()
        self.network.close()
        self._closed = True
        self.publish_status()
        self.logger.write("node_stopped", self.clock.now_ms, term=self.node.current_term,
                          role=self.node.role.name)

    def _clock_error(self, error: Exception) -> None:
        self.logger.write("runtime_error", self.clock.now_ms,
                          error_type=type(error).__name__, message=str(error))
