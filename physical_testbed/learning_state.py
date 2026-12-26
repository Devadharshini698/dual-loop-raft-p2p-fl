"""Atomic local checkpoint. Only the Raft prefix authorizes a shared version."""
from pathlib import Path

import numpy as np

from .native_encoder import INITIAL, digest, serialize, weights_of
from .store import StableStateStore


def head(model):
    return {"Wh": model.Wh.tolist(), "bh": model.bh.tolist()}


def save(loop):
    engine = loop.fast_engine
    detector = engine.detector
    model = engine.classifier
    state = dict(schema=1, node=loop.node.node_id, version=loop.version,
                 index=loop.index, prefix=loop.node.log.prefix_checksum(loop.index),
                 local=serialize(model.get_encoder_weights()), head=head(model),
                 counts=engine.class_counts.tolist(), boost=engine._boost_remaining,
                 errors=list(detector._errors), norms=list(detector._norms),
                 drift=detector.drift_score, detected=detector.drift_detected,
                 samples=loop.samples, confidence=loop.confidence,
                 replays=loop.learner.replays,
                 history=[[(x.tolist(), weight) for x, weight in group]
                          for group in loop.learner.history])
    loop.store._write(dict(state=state, checksum=digest(state)))


def restore(loop):
    saved = loop.store.read()
    if not saved:
        return
    state = saved["state"]
    node = loop.node
    if (saved["checksum"] != digest(state) or state["schema"] != 1
            or state["node"] != node.node_id):
        raise ValueError("invalid local learning checkpoint")
    index = state["index"]
    if type(index) is not int or not -1 <= index <= node.commit_index:
        raise ValueError("checkpoint ahead of committed prefix")
    if index >= node.log.base and node.log.prefix_checksum(index) != state["prefix"]:
        raise ValueError("checkpoint prefix mismatch")
    if index == -1 and state["version"] != INITIAL:
        raise ValueError("invalid initial checkpoint")
    if index >= 0 and index >= node.log.base:
        entry = dict(node.committed_values()).get(index)
        if not entry or entry.get("version_id") != state["version"]:
            raise ValueError("checkpoint version mismatch")
    restore_engine(loop, state)
    restore_replay(loop.learner, state)
    loop.index, loop.version = index, state["version"]
    loop.samples, loop.confidence = state["samples"], state["confidence"]


def restore_replay(learner, state):
    history = state.get("history", [[], [], []])
    if len(history) != 3 or type(state.get("replays", 0)) is not int or state.get("replays", 0) < 0:
        raise ValueError("invalid replay checkpoint")
    learner.replays = state.get("replays", 0)
    for group, rows in zip(learner.history, history, strict=True):
        if len(rows) > group.maxlen:
            raise ValueError("replay capacity changed")
        for x, weight in rows:
            vector = np.asarray(x, dtype=float)
            if vector.shape != (10,) or not np.isfinite(vector).all() or not .1 <= weight <= 1.:
                raise ValueError("invalid replay record")
            group.append((vector, weight))


def restore_engine(loop, state):
    engine = loop.fast_engine
    detector, model = engine.detector, engine.classifier
    counts = state["counts"]
    if (len(counts) != 3 or any(type(n) is not int or n < 0 for n in counts)
            or type(state["samples"]) is not int or not 0 <= state["samples"] <= sum(counts)
            or not 0 <= state["confidence"] <= state["samples"]
            or not 0 <= state["drift"] <= 1 or type(state["detected"]) is not bool
            or type(state["boost"]) is not int or not 0 <= state["boost"] <= engine.boost_samples):
        raise ValueError("invalid learning counters")
    errors, norms = state["errors"], state["norms"]
    if (len(errors) != len(norms) or len(errors) > detector.window_size
            or not all(0 <= x <= 1 for x in errors)
            or not all(np.isfinite(x) and x >= 0 for x in norms)):
        raise ValueError("invalid drift window")
    for name in ("Wh", "bh"):
        data = np.asarray(state["head"][name], dtype=float)
        if data.shape != getattr(model, name).shape or not np.isfinite(data).all():
            raise ValueError("invalid personal head")
        getattr(model, name)[:] = data
    model.set_encoder_weights(weights_of(state["local"]))
    detector._errors.extend(errors)
    detector._norms.extend(norms)
    detector.drift_score, detector.drift_detected = state["drift"], state["detected"]
    engine.class_counts[:] = counts
    engine.trained_labels = sum(counts)
    engine._boost_remaining = state["boost"]


def local_store(node):
    path = Path(node.state_store.path)
    return StableStateStore(path.parent / ("learning-" + path.name))
