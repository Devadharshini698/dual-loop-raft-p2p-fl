"""Round-scoped client contributions and a committed-log adapter for simulation."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
from typing import TYPE_CHECKING

import numpy as np

from src.core.raft_node import RaftNode, Role

if TYPE_CHECKING:
    from .p2p_fl_task import P2PFLTask


def model_version(parameters) -> str:
    digest = sha256()
    for value in parameters:
        array = np.ascontiguousarray(value, dtype="<f8")
        digest.update(str(array.shape).encode("ascii"))
        digest.update(array.tobytes())
    return digest.hexdigest()


class RoundReceipts:
    """One contribution per (job, round, base model, client), across all terms."""

    def __init__(self, task: P2PFLTask, job: str):
        if not isinstance(job, str) or not job:
            raise ValueError("expected a non-empty training job ID")
        self.task = task
        self.job = job
        self.round_id = 1
        self.version = model_version(task.parameters)
        self.accepted = {}
        self.applied_count = 0

    def encode(self, client_id, parameters, count):
        return {"type": "fl_update", "job": self.job, "round": self.round_id,
                "base": self.version, "client": client_id, "count": count,
                "parameters": [value.tolist() for value in parameters]}

    def prepare(self, client_id):
        parameters, count, _ = self.task.clients[client_id].fit(
            self.task.parameters, {"learning_rate": 0.2, "local_epochs": 2})
        self.task.metrics.message_bytes += sum(value.nbytes for value in parameters)
        return self.encode(client_id, parameters, count)

    def status(self, command):
        if (command.get("type") != "fl_update" or type(command.get("round")) is not int
                or command["round"] < 1):
            raise ValueError("invalid FL update envelope")
        if command["job"] != self.job or command["client"] not in self.task.clients:
            raise ValueError("unexpected job or client")
        if command["round"] < self.round_id:
            return "closed"
        if command["round"] != self.round_id or command["base"] != self.version:
            raise ValueError("unexpected round or base model version")
        prior = self.accepted.get(command["client"])
        if prior is not None:
            if prior != command:
                raise ValueError("conflicting contribution for the same update ID")
            return "duplicate"
        arrays = [np.asarray(value, dtype=float) for value in command["parameters"]]
        if (type(command["count"]) is not int or command["count"] <= 0
                or len(arrays) != len(self.task.parameters)
                or any(a.shape != ref.shape or not np.isfinite(a).all()
                       for a, ref in zip(arrays, self.task.parameters))):
            raise ValueError("invalid FL update")
        return "new"

    def apply(self, command):
        if self.status(command) != "new":
            return False
        self.accepted[command["client"]] = deepcopy(command)
        self.applied_count += 1
        if len(self.accepted) == len(self.task.clients):
            self.finish_round()
        return True

    def finish_round(self):
        updates = [([np.asarray(a) for a in item["parameters"]], item["count"])
                   for _, item in sorted(self.accepted.items())]
        self.task._apply_updates(updates)
        self.version = model_version(self.task.parameters)
        self.round_id += 1
        self.accepted.clear()


class ReplicatedUpdates:
    """Rebuild from the simulator's committed prefix using a fresh identical task."""

    def __init__(self, node: RaftNode, task: P2PFLTask):
        if task.receipts.round_id != 1 or task.receipts.accepted:
            raise ValueError("attach a fresh workload before replaying the log")
        self.node = node
        self.book = task.receipts
        self.cursor = 0
        self.sync()

    def sync(self):
        while self.cursor <= self.node.commit_index:
            command = self.node.log[self.cursor].value
            if (isinstance(command, dict) and command.get("type") == "fl_update"
                    and command.get("job") == self.book.job):
                # Concurrent submissions for one key: first committed payload wins.
                already_applied = (command["round"] == self.book.round_id
                                   and command["client"] in self.book.accepted)
                if not already_applied:
                    self.book.apply(command)
            self.cursor += 1

    def submit(self, command):
        """Return pending until a majority commits; a proposal is never an ACK."""
        if self.node.role is not Role.LEADER:
            raise RuntimeError("only the elected leader can receive updates")
        self.sync()
        status = self.book.status(command)
        if status != "new":
            return status
        for entry in self.node.log[self.cursor:]:
            other = entry.value
            if not isinstance(other, dict) or other.get("type") != "fl_update":
                continue
            if all(other[k] == command[k] for k in ("job", "round", "base", "client")):
                if other != command:
                    raise ValueError("conflicting pending contribution")
                if entry.term == self.node.current_term:
                    return "pending"
        self.node.propose(deepcopy(command))
        return "pending"
