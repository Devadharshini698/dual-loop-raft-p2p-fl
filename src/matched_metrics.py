"""Shared observation times, binary crash decisions, and censored episodes."""
import numpy as np

from .baselines.detectors import (BanditTimeoutTuner, FixedTimeoutDetector,
                                  PhiAccrualDetector, SWIMLifeguardDetector)
from .ml.fast_loop import FastLoopNodeEngine, SplitFailureClassifier
from .ml.slow_loop import EncoderReport, SlowFederatedAggregator
from .rare_guard import RareGuard
from .evaluation import failure_data, fit_model, predict


def scores(actual, predicted, classes=2):
    matrix = np.zeros((classes, classes+1), dtype=int)
    for truth, guess in zip(actual, predicted, strict=True):
        matrix[truth, min(guess, classes)] += 1
    metrics = []
    for i in range(classes):
        hit = int(matrix[i, i])
        support, guesses = int(matrix[i].sum()), int(matrix[:, i].sum())
        metrics.append(dict(precision=hit/max(1, guesses), recall=hit/max(1, support),
                            f1=2*hit/max(1, guesses+support), support=support))
    return dict(matrix=matrix.tolist(), classes=metrics,
                macro_f1=float(np.mean([row["f1"] for row in metrics])))


def detector_series(samples, labels, seed):
    fixed, phi = FixedTimeoutDetector(seed), PhiAccrualDetector()
    swim, bandit = SWIMLifeguardDetector(), BanditTimeoutTuner(seed)
    train = failure_data(180, "A", seed+50000)
    frozen = fit_model(*train, seed, 2)
    fast = FastLoopNodeEngine(fit_model(*train, seed, 2))
    outcomes = {name: [] for name in ("Fixed", "Phi", "SWIM", "Bandit", "Frozen", "Online")}
    pending = iter(label for label in labels if label.label >= 0)
    next_label = next(pending, None)
    for item in samples:
        now, vector = item["time"], item["vector"]
        if item["received"]:
            for detector in (fixed, phi, swim, bandit):
                detector.observe_heartbeat(now)
        bandit.select_timeout(np.array([1., vector[0], vector[4]]), 140.)
        guesses = (fixed.should_suspect(now), phi.should_suspect(now),
                   swim.should_suspect(now, item["alive"], 3), bandit.should_suspect(now),
                   frozen.predict_proba(vector)[1] >= .60,
                   fast.classifier.predict_proba(vector)[1] >= .60)
        for values, guess in zip(outcomes.values(), guesses):
            values.append(bool(guess))
        while next_label and next_label.resolved_ms <= now:
            fast.train(next_label.features, int(next_label.label), next_label.confidence_weight)
            next_label = next(pending, None)
        if item["received"] or item["alive"]:
            bandit.update(-1. if guesses[3] else 1.)
    return outcomes


def intervals(flags):
    bounds = np.flatnonzero(np.diff(np.r_[False, flags, False]))
    return list(zip(bounds[::2].tolist(), bounds[1::2].tolist()))


def detector_metrics(truth, guessed):
    down, alarms = np.asarray(truth, bool), np.asarray(guessed, bool)
    errors = intervals(alarms & ~down)
    durations = [(b-a)*100 for a,b in errors if b < len(down) and not down[b]]
    delays = []
    for a,b in intervals(down):
        correct = np.flatnonzero(~alarms[a:b])
        index = int(correct[-1])+1 if len(correct) else 0
        if index < b-a:
            delays.append(index*100+90)
    valid = (~(down ^ alarms)).astype(float)
    windows = [valid[end-20:end].mean() >= .85 for end in range(20, len(valid)+1)]
    recovered = next((i+20 for i in range(len(windows)) if all(windows[i:])), None)
    return dict(recovery_samples=recovered, recovery_ms=recovered*100 if recovered else None,
                mistakes=len(errors), mistake_duration_ms=durations,
                censored_mistakes=len(errors)-len(durations),
                recurrence_ms=np.diff([a*100 for a,b in errors]).tolist(),
                healthy_ms=int((~down).sum())*100, detection_ms=delays,
                missed_crashes=len(intervals(down))-len(delays))


def fault_metrics(seed, scenario, samples, labels, pending):
    truth = [s["down"] for s in samples]
    results = detector_series(samples, labels, seed)
    resolved = [label for label in labels if label.label >= 0]
    errors = sum(int(label.label) != int(truth[int(label.started_ms//100)]) for label in resolved)
    return dict(seed=seed, scenario=scenario, episodes=len(labels)+pending, resolved=len(resolved),
                errors=errors, pending=pending,
                resolution_ms=[x.resolved_ms-x.started_ms for x in resolved],
                detectors={name: detector_metrics(truth[40:], flags[40:])
                           for name, flags in results.items()})


def share(engines):
    reports = [EncoderReport(str(i), e.classifier.get_encoder_weights(), 1., e.drift_score,
                             e.trained_labels, np.zeros(2)) for i,e in enumerate(engines)]
    weights = SlowFederatedAggregator().aggregate(reports)
    for engine in engines:
        engine.classifier.set_encoder_weights(weights)
    return weights


def transfer(seed, mode):
    # Same five clients, 100 examples each. Slow-only exchanges at the end of each batch
    # without the fast loop's drift adaptation.
    peers = [FastLoopNodeEngine(SplitFailureClassifier(seed)) for _ in range(5)]
    guard = RareGuard(peers[0].classifier)
    data = [failure_data(100, "B", 10*seed+i, (.45,.05,.50)) for i in range(5)]
    for step in range(100):
        for peer, (features, labels) in zip(peers, data):
            if mode == "Slow only":
                peer.classifier.partial_fit(features[step], int(labels[step]), 1.)
                peer.trained_labels += 1
            else:
                peer.train(features[step], int(labels[step]))
        guard.observe(data[0][0][step], int(data[0][1][step]))
        if mode != "Fast only" and (step+1)%20 == 0:
            share(peers)
    model = peers[0].classifier
    test, truth = failure_data(500, "B", 10*seed+6, (.45,.05,.50))
    if mode == "Prototype":
        model = guard
    local = scores(truth, predict(model, test), 3)
    row = dict(seed=seed, mode=mode, recall=local["classes"][1]["recall"])
    if mode in ("Audit", "Prototype"):
        row.update(precision=local["classes"][1]["precision"], matrix=local["matrix"],
                   actions=sum(int(model.predict_proba(x)[1] >= .60) for x,y in zip(test,truth) if y==1),
                   false_actions=sum(int(model.predict_proba(x)[1] >= .60) for x,y in zip(test,truth) if y!=1))
        return row
    for case in ("new", "restart"):
        fresh = SplitFailureClassifier(seed+7000)
        if case == "restart":
            fresh.Wh[:] = model.Wh
            fresh.bh[:] = model.bh
        if mode != "Fast only" or case == "restart":
            fresh.set_encoder_weights(model.get_encoder_weights())
        row[case] = scores(truth, predict(fresh, test), 3)["macro_f1"]
        x, y = failure_data(15, "B", 10*seed+7, (.45,.05,.50))
        for sample, label in zip(x, y):
            fresh.partial_fit(sample, int(label), 1.)
        row[case+"_15"] = scores(truth, predict(fresh, test), 3)["macro_f1"]
    return row
