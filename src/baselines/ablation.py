"""Paired interventions on the incremental benchmark."""
from dataclasses import replace

import numpy as np

from .benchmark import Trial
from .benchmark_config import Method, METHODS
from .benchmark_training import fit
from ..calibration_training import collect, predict
from ..ml.calibration import fit_temperature, temperature_scale
from ..ml.selective_metrics import classification

CASES = ("burst", "restart", "jitter", "asymmetric", "correlated")
FULL = Method("full", "ml", "dual_replay", True, True)
GUARD = Method("guard", "guard")
ARMS = (
    FULL,
    replace(FULL, name="no_fast_adaptation", adapt=False),
    replace(FULL, name="no_sharing", share=False),
    replace(FULL, name="no_drift", drift=False),
    replace(FULL, name="no_witness", witness=False),
    replace(FULL, name="no_calibration"),
    replace(FULL, name="no_personal_heads", personalize=False),
    replace(FULL, name="simple_mean", robust=False),
    replace(FULL, name="no_workload", workload=False),
    replace(FULL, name="no_compression", codec="original"),
    replace(FULL, name="int16", codec="int16"),
    replace(FULL, name="rule_only", detector="guard", learner=""),
    GUARD,
    replace(GUARD, name="guard_no_freshness", freshness=False),
    replace(GUARD, name="guard_no_agreement", agreement=False),
    replace(GUARD, name="guard_no_advice", bounded_advice=False),
    replace(GUARD, name="guard_workload", workload=True),
    replace(GUARD, name="guard_buffer", buffer=True),
    *(m for m in METHODS if m.name in ("standard", "witness", "adaptive_rtt", "lifeguard")),
)


def inputs(size, skew, budget):
    """Each arm receives the same prefix at every peer and exchange."""
    data = []
    for i in range(size):
        blocks = []
        for j in range(5):
            case = CASES[j] if skew == "common" or j in (1, 2) else CASES[(i+j) % len(CASES)]
            rows = collect(12000 + 5*i+j, [case])
            blocks.append(sorted(rows, key=lambda r: r["started_ms"])[:budget])
        data.append(blocks)
    return data


def groups(size, seed):
    return [collect(seed+i, CASES) for i in range(size)]


def classify(models, observations, temperature):
    rows = []
    for model, group in zip(models, observations, strict=True):
        p = temperature_scale(predict(model.engine, group), temperature)
        truth = [r["truth"] for r in group]
        rows.append(dict(probabilities=p.tolist(), truth=truth, metrics=classification(truth, p)))
    return dict(peers=rows, pooled=classification(
        [y for r in rows for y in r["truth"]], np.vstack([r["probabilities"] for r in rows])))


def prepare(method, data, validation):
    if not method.learner:
        return method, (), {}
    models, training = fit(method, data, validation)
    if method.name != "no_calibration":
        scores = np.vstack([predict(m.engine, rows) for m, rows in zip(models, validation, strict=True)])
        truth = [r["truth"] for rows in validation for r in rows]
        seeds = {r["seed"] for rows in validation for r in rows}
        calibration = fit_temperature(scores, truth, split="validation", seeds=seeds,
                                      training_seeds=range(12000, 12035))
        method = replace(method, temperature=calibration.temperature)
    return method, models, training


def trial(seed, case, method, models, peers):
    return Trial(seed, case, method, models, peers=peers).run()
