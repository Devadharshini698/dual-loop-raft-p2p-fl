"""Independent client data streams and a disjoint validation set."""
import numpy as np


def make_non_iid_shards(num_peers: int = 5, samples_per_peer: int = 90,
                        feature_count: int = 6, seed: int = 42) -> tuple:
    from .p2p_fl_task import PeerFlowerClient
    if num_peers < 1 or feature_count < 3 or samples_per_peer < 1:
        raise ValueError("invalid workload configuration")
    centers = np.zeros((3, feature_count))
    centers[:, :3] = np.eye(3) * 3.0
    clients = {}
    for peer in range(num_peers):
        probabilities = [0.7 if i == peer % 3 else 0.15 for i in range(3)]
        splits = {}
        for index, split in enumerate(("train", "validation", "test")):
            rng = np.random.default_rng(np.random.SeedSequence(seed, spawn_key=(peer, index)))
            size = samples_per_peer if index == 0 else max(1, samples_per_peer//3)
            labels = rng.choice(3, size, p=probabilities)
            features = centers[labels] + rng.normal(0, 0.55, (size, feature_count))
            splits[split] = (features, labels)
        clients[str(peer)] = PeerFlowerClient(*splits.pop("train"), holdouts=splits)
    validation = tuple(np.concatenate(values) for values in zip(
        *(c.holdouts["validation"] for c in clients.values())))
    return clients, validation
