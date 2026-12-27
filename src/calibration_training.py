"""Matched chronological training on five independent protocol histories."""
from dataclasses import dataclass
from hashlib import sha256

import numpy as np

from .fault_stream import SCENARIOS
from .gap_diagnostics import gap_records
from .ml.fast_loop import FastLoopNodeEngine
from .ml.online import OnlineLearner, LearningOptions
from .ml.slow_loop import EncoderReport, SlowFederatedAggregator


@dataclass(frozen=True, slots=True)
class Arm:
    name: str
    learning: LearningOptions = LearningOptions()
    aggregation: str = "local"
    oracle: bool = False


ARMS = (
    Arm("local"),
    Arm("weighted", LearningOptions(class_weighting=True)),
    Arm("replay", LearningOptions(replay_per_class=8)),
    Arm("weighted_replay", LearningOptions(True, 8)),
    Arm("shared_fixed_rate", LearningOptions(adapt=False), "robust"),
    Arm("dual_mean", aggregation="mean"),
    Arm("dual_robust", aggregation="robust"),
    Arm("dual_weighted", LearningOptions(class_weighting=True), "robust"),
    Arm("dual_replay", LearningOptions(replay_per_class=8), "robust"),
    Arm("dual_combined", LearningOptions(True, 8), "robust"),
    Arm("oracle_training_reference", oracle=True),
    Arm("oracle_dual_reference", aggregation="robust", oracle=True),
)
TRAIN = range(5000, 5025)
VALIDATION = range(6000, 6005)
TEST = range(7000, 7005)
TRAIN_CASES = (
    ("burst", "jitter", "asymmetric", "restart", "topology"),
    ("jitter", "asymmetric", "burst", "topology", "restart"),
    ("asymmetric", "jitter", "burst", "latency", "restart"),
    ("topology", "jitter", "burst", "asymmetric", "restart"),
    ("burst", "jitter", "topology", "asymmetric", "correlated"),
)


def collect(seed, cases, *, confirmation=True, coverage=True, minimum=1,
            label_policy="legacy"):
    return [r for case in cases for r in gap_records(
        seed, case, guarded=confirmation,
        label_options=dict(coverage_weighting=coverage, min_witnesses=minimum),
        label_policy=label_policy)]


def training_data():
    return [[collect(TRAIN[5*i+step], [case]) for step, case in enumerate(cases)]
            for i, cases in enumerate(TRAIN_CASES)]


def evaluation_data(seeds):
    return [collect(seed, SCENARIOS) for seed in seeds]


def features(rows):
    return np.asarray([row["features"] for row in rows], dtype=float)


def predict(engine, rows):
    return np.asarray([engine.classifier.predict_proba(x) for x in features(rows)])


def online(learner, records, oracle=False):
    """Release only after the prediction at the same or an earlier timestamp."""
    engine = learner.engine
    pending, log = [], []
    for row in sorted(records, key=lambda item: item["started_ms"]):
        start = row["started_ms"]
        release(learner, pending, start, inclusive=False)
        vector = np.asarray(row["features"])
        before = engine.classifier.predict_proba(vector).tolist()
        log.append(dict(start_ms=start, prediction=before, updates=engine.trained_labels,
                        ready=engine.is_ready, resolution_ms=row["resolved_ms"]))
        if row["label"] >= 0:
            target = row["truth"] if oracle else row["label"]
            weight = 1. if oracle else row["weight"]
            pending.append((row["resolved_ms"], vector, target, weight))
        release(learner, pending, start, inclusive=True)
    release(learner, pending, float("inf"), inclusive=True)
    return log


def release(learner, pending, now, *, inclusive):
    pending.sort(key=lambda item: item[0])
    while pending and (pending[0][0] < now or (inclusive and pending[0][0] == now)):
        _, vector, target, weight = pending.pop(0)
        learner.train(vector, target, weight)


def head_hash(model):
    return sha256(model.Wh.tobytes() + model.bh.tobytes()).hexdigest()


def share(learners, method, blocks, version):
    aggregator = SlowFederatedAggregator()
    reports = []
    for i, (learner, rows) in enumerate(zip(learners, blocks, strict=True)):
        engine = learner.engine
        weights = [row["weight"] for row in rows if row["label"] >= 0]
        if weights:
            reports.append(EncoderReport(str(i), engine.classifier.get_encoder_weights(),
                                         float(np.mean(weights)), engine.drift_score,
                                         len(weights), engine.class_counts.copy()))
    if len(reports) < 3:
        return None
    if method == "mean":
        aggregate = {name: np.mean([r.encoder_weights[name] for r in reports], axis=0)
                     for name in reports[0].encoder_weights}
    else:
        aggregate = aggregator.aggregate(reports)
    checksum = aggregator.checksum(aggregate)
    for learner in learners:
        model = learner.engine.classifier
        before = head_hash(model)
        model.set_encoder_weights(aggregate)
        if head_hash(model) != before or aggregator.checksum(model.get_encoder_weights()) != checksum:
            raise ValueError("encoder installation changed personal state")
    return dict(version=version, checksum=checksum, contributors=[r.node_id for r in reports],
                input_checksums=[aggregator.checksum(r.encoder_weights) for r in reports])


def fit(arm, train, validation):
    learners = [OnlineLearner(FastLoopNodeEngine(), arm.learning) for _ in train]
    history, installs = [], []
    for step, blocks in enumerate(zip(*train, strict=True), 1):
        for i, (learner, rows) in enumerate(zip(learners, blocks, strict=True)):
            keys = ("started_ms", "features", "resolved_ms", "label", "weight")
            visible = [{k: r[k] for k in keys} for r in rows]
            events = online(learner, rows if arm.oracle else visible, arm.oracle)
            history.append(dict(peer=i, step=step, events=events,
                                counts=learner.engine.class_counts.tolist(), replay=learner.replays))
        if arm.aggregation == "local":
            continue
        before = [predict(learner.engine, rows) for learner, rows in zip(learners, validation, strict=True)]
        installed = share(learners, arm.aggregation, blocks, step)
        if installed:
            installed.update(before=[p.tolist() for p in before],
                             after=[predict(l.engine, r).tolist() for l, r in zip(learners, validation, strict=True)])
            installs.append(installed)
    return [learner.engine for learner in learners], dict(history=history, installs=installs)
