"""Training and scoring partitions drawn from delivered protocol messages."""
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from src.fault_stream import schedule, stream
from src.core.types import FaultEvent, FaultType
from src.core.streams import generator, stream_seed
from src.ml.self_labeler import FailureLabel


@dataclass(frozen=True, slots=True)
class ProtocolDataset:
    features: np.ndarray
    labels: np.ndarray
    confidence: np.ndarray
    truth: np.ndarray
    episodes: int
    sample_ids: tuple

    def training(self):
        """Only observations and resolved protocol labels cross the fitting boundary."""
        return self.features, self.labels


def _schedule(seed, regime, rare):
    rng = generator(seed, "fault_schedule")
    cases = ("burst", "restart", "slow", "asymmetric")
    probabilities = (.50, .05, .25, .20) if rare else (.30, .30, .20, .20)
    def apply(net):
        if regime == "B":
            net.set_link("leader", "observer", 25, 12, .04)
        for start in range(600, 12600, 1200):
            case = rng.choice(cases, p=probabilities)
            duration = int(rng.integers(200, 600))
            if case == "slow":
                net.add_fault(FaultEvent(start, start+duration, FaultType.LINK_DELAY,
                                         ("leader", "observer"), {"delay_ms": 35}))
            else:
                schedule(net, case, start, start + duration)
    return apply


@lru_cache(maxsize=64)
def derive_protocol_dataset(count, regime, seed, *, split="train", rare=False):
    """No caller-supplied class labels. Select resolved gaps in chronological order."""
    if count <= 0 or seed < 0 or regime not in ("A", "B"):
        raise ValueError("invalid dataset configuration")
    if split not in ("train", "validation", "test", "adapt"):
        raise ValueError("invalid dataset split")
    key = ("train", "validation", "test", "adapt").index(split)
    rng = np.random.default_rng(np.random.SeedSequence(seed, spawn_key=(key, int(regime == "B"), int(rare))))
    records, total, ids = [], 0, []
    while len(records) < count:
        trace_seed = int(rng.integers(2**63))
        _, labels, pending, truth = stream(stream_seed(trace_seed, "transport"), "custom", end_ms=12600,
                                           plan=_schedule(trace_seed, regime, rare))
        for item in labels:
            total += 1
            if item.label != FailureLabel.UNRESOLVED:
                records.append((item.features, int(item.label), item.confidence_weight,
                                int(truth[int(item.started_ms//100)])))
                ids.append((trace_seed, item.started_ms))
            if len(records) == count:
                break
        if len(records) < count:
            total += pending
    arrays = [np.asarray(values) for values in zip(*records)]
    for array in arrays:
        array.setflags(write=False)
    return ProtocolDataset(*arrays, total, tuple(ids))


@lru_cache(maxsize=4)
def protocol_training(regime="A"):
    """Shared training corpus, independent of evaluation seeds and outcomes."""
    data = derive_protocol_dataset(180, regime, 39021)
    return data.features, data.labels, data.confidence


def prequential(engine, samples, labels):
    """Predict and save first. Release only observed evidence at or before this tick."""
    # The evaluator keeps the future evidence outside the engine.
    releases = iter(labels)
    item = next(releases, None)
    previous = -1
    for sample in samples:
        now = sample["time"]
        if now <= previous:
            raise ValueError("observations must be strictly chronological")
        previous = now
        probs = engine.classifier.predict_proba(sample["vector"]).copy()
        probs.setflags(write=False)
        yield probs
        while item is not None and item.resolved_ms <= now:
            if item.resolved_ms < item.started_ms:
                raise ValueError("invalid resolution time")
            if item.label != FailureLabel.UNRESOLVED:
                engine.train(item.features, int(item.label), item.confidence_weight)
            item = next(releases, None)
