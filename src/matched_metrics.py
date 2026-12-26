"""Shared observation times, binary crash decisions, and censored episodes."""
import numpy as np

from .baselines.detectors import (BanditTimeoutTuner, FixedTimeoutDetector,
                                  PhiAccrualDetector, SWIMLifeguardDetector)
from .ml.fast_loop import FastLoopNodeEngine, SplitFailureClassifier
from .ml.slow_loop import EncoderReport, SlowFederatedAggregator
from .rare_guard import RareGuard
from .evaluation import fit_model, predict
from .evaluation_protocol import derive_protocol_dataset, protocol_training, prequential
from .ml.self_labeler import FailureLabel


def scores(actual, predicted, classes=3):
    """Rows are true classes. The last column represents abstention only."""
    if classes not in (2, 3):
        raise ValueError("invalid class count")
    matrix = np.zeros((classes, classes+1), dtype=int)
    for truth, guess in zip(actual, predicted, strict=True):
        if truth not in range(classes) or guess not in (*range(classes), -1, classes):
            raise ValueError("invalid class or prediction")
        matrix[truth, classes if guess == -1 else guess] += 1
    metrics = []
    for i in range(classes):
        hit = int(matrix[i, i])
        support, guesses = int(matrix[i].sum()), int(matrix[:, i].sum())
        metrics.append(dict(precision=hit/max(1, guesses), recall=hit/max(1, support),
                            f1=2*hit/max(1, guesses+support), support=support))
    return dict(matrix=matrix.tolist(), classes=metrics,
                macro_f1=float(np.mean([row["f1"] for row in metrics])))


def detector_series(samples, labels, seed, predictions=None):
    from .core.streams import stream_seed
    fixed, phi = FixedTimeoutDetector(stream_seed(seed, "fixed_timeout")), PhiAccrualDetector()
    swim, bandit = SWIMLifeguardDetector(), BanditTimeoutTuner(stream_seed(seed, "bandit"))
    x, y, weights = protocol_training()
    frozen = fit_model(x, y, seed, 2, weights)
    fast = FastLoopNodeEngine(fit_model(x, y, seed, 2, weights))
    outcomes = {name: [] for name in ("Fixed", "Phi", "SWIM", "Bandit", "Frozen", "Online")}
    online = prequential(fast, samples, labels)
    for item, probabilities in zip(samples, online, strict=True):
        if predictions is not None:
            predictions.append(probabilities.tolist())
        now, vector = item["time"], item["vector"]
        if item["received"]:
            for detector in (fixed, phi, swim, bandit):
                detector.observe_heartbeat(now)
        bandit.select_timeout(np.array([1., vector[0], vector[4]]), 140.)
        guesses = (fixed.should_suspect(now), phi.should_suspect(now),
                   swim.should_suspect(now, item["alive"], 3), bandit.should_suspect(now),
                   frozen.predict_proba(vector)[1] >= .60,
                   probabilities[1] >= .60)
        for values, guess in zip(outcomes.values(), guesses):
            values.append(bool(guess))
        if item["received"] or item["alive"]:
            bandit.update(-1. if guesses[3] else 1.)
    return outcomes


def intervals(flags):
    bounds = np.flatnonzero(np.diff(np.r_[False, flags, False]))
    return list(zip(bounds[::2].tolist(), bounds[1::2].tolist()))


def detector_metrics(truth, guessed):
    down, alarms = np.asarray(truth, bool), np.asarray(guessed, bool)
    if down.ndim != 1 or down.shape != alarms.shape:
        raise ValueError("truth and alarms must be aligned")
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
                false_ms=int((alarms & ~down).sum())*100, recurrence_ms=np.diff([a*100 for a,b in errors]).tolist(),
                healthy_ms=int((~down).sum())*100, detection_ms=delays,
                active_at_crash=sum(bool(alarms[a-1]) for a, _ in intervals(down) if a),
                missed_crashes=len(intervals(down))-len(delays))


def fault_metrics(seed, scenario, samples, labels, pending, truth):
    predictions = []
    results = detector_series(samples, labels, seed, predictions)
    down = [state == FailureLabel.CRASH for state in truth]
    resolved = [label for label in labels if label.label >= 0]
    errors = sum(int(label.label) != int(truth[int(label.started_ms//100)]) for label in resolved)
    return dict(seed=seed, scenario=scenario, schedule="fixed", episodes=len(labels)+pending, resolved=len(resolved),
                errors=errors, pending=pending, unresolved=len(labels)-len(resolved),
                resolution_ms=[x.resolved_ms-x.started_ms for x in resolved],
                online_predictions=predictions[40:], actual_classes=[int(t) for t in truth[40:]],
                online_scores=scores(truth[40:], np.argmax(predictions[40:], axis=1)),
                detectors={name: detector_metrics(down[40:], flags[40:])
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
    data = [derive_protocol_dataset(100, "B", 10*seed+i, rare=True).training() for i in range(5)]
    for step in range(100):
        for peer, (features, labels) in zip(peers, data):
            peer.classifier.predict_proba(features[step])
            if mode == "Slow only":
                peer.classifier.partial_fit(features[step], int(labels[step]), 1., peer.base_lr)
                peer.trained_labels += 1
            else:
                peer.train(features[step], int(labels[step]))
        guard.observe(data[0][0][step], int(data[0][1][step]))
        if mode != "Fast only" and (step+1)%20 == 0:
            share(peers)
    model = peers[0].classifier
    holdout = derive_protocol_dataset(500, "B", 10*seed+6, split="test", rare=True)
    test, truth = holdout.features, holdout.truth
    if mode == "Prototype":
        model = guard
    local = scores(truth, predict(model, test), 3)
    row = dict(seed=seed, mode=mode, recall=local["classes"][1]["recall"],
               updates=100*len(peers), crash_support=local["classes"][1]["support"])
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
        x, y = derive_protocol_dataset(15, "B", 10*seed+7, split="adapt", rare=True).training()
        for sample, label in zip(x, y):
            fresh.predict_proba(sample)
            fresh.partial_fit(sample, int(label), 1.)
        row[case+"_15"] = scores(truth, predict(fresh, test), 3)["macro_f1"]
    return row
