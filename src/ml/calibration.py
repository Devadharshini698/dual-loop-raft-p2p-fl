"""Multiclass temperature scaling and selective prediction on frozen scores."""
from dataclasses import dataclass

import numpy as np


def probabilities(values):
    p = np.asarray(values, dtype=float)
    if (p.ndim != 2 or p.shape[1] != 3 or not len(p) or not np.isfinite(p).all()
            or (p < 0).any() or not np.allclose(p.sum(axis=1), 1.)):
        raise ValueError("expected nonempty normalized three-class probabilities")
    return p


def temperature_scale(values, temperature):
    p = probabilities(values)
    if not np.isfinite(temperature) or temperature <= 0:
        raise ValueError("temperature must be positive and finite")
    if temperature == 1.:
        return p.copy()
    logits = np.log(np.clip(p, 1e-15, 1.)) / temperature
    scaled = np.exp(logits - logits.max(axis=1, keepdims=True))
    return scaled / scaled.sum(axis=1, keepdims=True)


@dataclass(frozen=True, slots=True)
class Calibration:
    temperature: float
    validation_seeds: frozenset

    def transform(self, values, seeds):
        if self.validation_seeds.intersection(seeds):
            raise ValueError("calibration seeds cannot be reused for held-out evaluation")
        return temperature_scale(values, self.temperature)


def fit_temperature(values, truth, *, split, seeds, training_seeds=()):
    validation = frozenset(seeds)
    if split != "validation" or not validation or validation.intersection(training_seeds):
        raise ValueError("calibration requires disjoint validation data")
    p = probabilities(values)
    y = np.asarray(truth)
    if y.shape != (len(p),) or y.dtype.kind not in "iu" or not np.isin(y, [0, 1, 2]).all():
        raise ValueError("invalid validation labels")
    def loss(t):
        q = temperature_scale(p, t)
        return -np.log(np.clip(q[np.arange(len(y)), y], 1e-15, 1.)).mean()
    grid = np.exp(np.linspace(-np.log(4.), np.log(4.), 41))
    return Calibration(float(min(grid, key=loss)), validation)


def reliability(confidence, hits):
    confidence, hits = np.asarray(confidence), np.asarray(hits)
    if (confidence.ndim != 1 or not len(confidence) or hits.shape != confidence.shape
            or not np.isfinite(confidence).all() or not np.isin(hits, [0, 1]).all()
            or not ((confidence >= 0) & (confidence <= 1)).all()):
        raise ValueError("invalid calibration observations")
    bins = np.minimum(9, (confidence * 10).astype(int))
    rows, ece = [], 0.
    for i in range(10):
        mask = bins == i
        n = int(mask.sum())
        average = float(confidence[mask].mean()) if n else None
        rate = float(hits[mask].mean()) if n else None
        if n:
            ece += n * abs(average - rate) / len(confidence)
        rows.append(dict(lower=i/10, upper=(i+1)/10, count=n, confidence=average, rate=rate))
    return dict(ece=ece, bins=rows)
