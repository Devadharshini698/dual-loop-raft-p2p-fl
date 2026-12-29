"""Physical Flower ClientApp with seeded non-IID data and Raft evidence."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from flwr.app import Context
from .receipts import digest_arrays
from flwr.client import Client, ClientApp, NumPyClient


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=1, keepdims=True)
    exp = np.exp(shifted)
    return exp / exp.sum(axis=1, keepdims=True)


def _shard(partition: int, peers: int, samples: int,
           features: int, seed: int, split: str = "train") -> tuple[np.ndarray, np.ndarray]:
    if not 0 <= partition < peers or samples < 1 or features < 3 or seed < 0:
        raise ValueError("invalid shard configuration")
    if split not in ("train", "validation", "test"):
        raise ValueError("unknown shard split")
    # Independent named streams. Changing one split's size leaves the others intact.
    key = ("train", "validation", "test").index(split)
    rng = np.random.default_rng(np.random.SeedSequence(seed, spawn_key=(partition, key)))
    centers = np.zeros((3, features))
    centers[:, :3] = np.eye(3) * 3.0
    dominant = partition % 3
    probabilities = [0.7 if index == dominant else 0.15 for index in range(3)]
    labels = rng.choice(3, samples, p=probabilities)
    return centers[labels] + rng.normal(0, 0.55, (samples, features)), labels


def partitions(partition, peers, samples, features, seed):
    size = max(1, samples // 3)
    return {split: _shard(partition, peers, samples if split == "train" else size,
                          features, seed, split) for split in ("train", "validation", "test")}


class PhysicalFlowerClient(NumPyClient):
    def __init__(self, x_train: np.ndarray, y_train: np.ndarray,
                 node_id: str, status_path: str, *, validation, test) -> None:
        self.x_train, self.y_train = x_train, y_train
        self.holdouts = {"validation": validation, "test": test}
        splits = [(x_train, y_train), validation, test]
        seen = set()
        for x, y in splits:
            if x.shape != (len(y), x_train.shape[1]) or not len(y):
                raise ValueError("invalid client split")
            rows = {tuple(row) for row in x}
            if rows & seen:
                raise ValueError("overlapping client partitions")
            seen.update(rows)
        self.node_id, self.status_path = node_id, Path(status_path)
        self.weights = np.zeros((x_train.shape[1], 3))
        self.bias = np.zeros(3)

    def get_parameters(self, config=None):
        return [self.weights.copy(), self.bias.copy()]

    def fit(self, parameters, config):
        saved = None
        if config.get('study_dir'):
            from .recovery_study import replay
            saved = replay(config,self.node_id,parameters)
        if saved is not None:
            self.weights,self.bias = saved
        else:
            self.weights, self.bias = [np.asarray(item).copy() for item in parameters]
            targets = np.eye(3)[self.y_train]
            rate = float(config.get("learning_rate", 0.2))
            for _ in range(int(config.get("local_epochs", 2))):
                error = (_softmax(self.x_train @ self.weights + self.bias) - targets) / len(targets)
                self.weights -= rate * self.x_train.T @ error
                self.bias -= rate * error.sum(axis=0)
        status = self._status()
        metrics = {"node_id": self.node_id, "raft_term": int(status.get("term", -1)),
                   "raft_voter_id": str(status.get("node_id") or ""),
                   "raft_leader": str(status.get("leader_id") or ""),
                   "raft_boot_id": int(status.get("boot_id", -1))}
        if "receipt_round" in config:
            metrics.update(receipt_round=config["receipt_round"], receipt_session=config["receipt_session"],
                           receipt_base=digest_arrays(parameters), contributor_id=self.node_id)
        if "authority" in config:
            from .native_delivery import deliver
            return deliver(self.get_parameters(), len(self.y_train), metrics, config)
        return self.get_parameters(), len(self.y_train), metrics

    def evaluate(self, parameters, config):
        from . import journal
        journal.LOCAL=config.get("evidence_local")
        if config.get('study_dir'):
            from .recovery_study import reconcile
            reconcile(config,self.node_id)
        elif 'receipts' in config:
            from .contribution_transport import exchange
            identity, digest = json.loads(config['receipts'])[self.node_id]
            reply = exchange(config['authority'], dict(route='receipt', client=self.node_id,
                             session=config['session'], round=config['receipt_round'], id=identity, digest=digest))
            if reply != dict(state='committed', id=identity, digest=digest):
                raise ValueError('unconfirmed receipt')
            print('CLIENT_COMMITTED', self.node_id, identity, digest, flush=True)
        split = config.get("split", "validation")
        if split not in self.holdouts:
            raise ValueError("evaluation requires a holdout")
        x, y = self.holdouts[split]
        probabilities = _softmax(x @ parameters[0] + parameters[1])
        selected = np.clip(probabilities[np.arange(len(y)), y], 1e-12, 1)
        accuracy = float(np.mean(probabilities.argmax(axis=1) == y))
        return float(-np.log(selected).mean()), len(y), {"accuracy": accuracy, "split": split}

    def _status(self):
        try:
            return json.loads(self.status_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}


def client_fn(context: Context) -> Client:
    partition = int(context.node_config.get("partition-id", 0))
    node_id = str(context.node_config.get("node-id", f"node{partition + 1}"))
    status_path = str(context.node_config.get("raft-status-path", "missing-status.json"))
    run = context.run_config
    if not 0 <= partition < int(run['num-partitions']):
        raise ValueError('partition-id must be within num-partitions')
    data = partitions(partition, int(run["num-partitions"]), int(run["samples-per-peer"]),
                      int(run["feature-count"]), int(run["seed"]))
    return PhysicalFlowerClient(*data["train"], node_id, status_path,
                                validation=data["validation"], test=data["test"]).to_client()


app = ClientApp(client_fn=client_fn)
