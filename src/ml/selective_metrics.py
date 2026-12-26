"""Classification and abstention metrics over the full held-out population."""
import numpy as np

from .calibration import probabilities, reliability
from ..matched_metrics import scores


def quantiles(values):
    if not len(values):
        return None
    return np.quantile(values, [0, .25, .5, .75, 1], axis=0).tolist()


def selective(actual, actions):
    y, selected = np.asarray(actual), np.asarray(actions)
    if (len(y) == 0 or selected.shape != y.shape or not np.isin(y, [0, 1, 2]).all()
            or not np.isin(selected, [-1, 0, 1, 2]).all()):
        raise ValueError("invalid selective prediction population")
    applied = selected >= 0
    mistakes = applied & (selected != y)
    def group(mask):
        n, issued = int(mask.sum()), int((applied & mask).sum())
        errors = int((mistakes & mask).sum())
        return dict(total=n, issued=issued, abstentions=n-issued, errors=errors,
                    coverage=issued/n if n else None, abstention_rate=1-issued/n if n else None,
                    risk=errors/issued if issued else None)
    return dict(**group(np.ones(len(y), dtype=bool)), classes=[group(y == i) for i in range(3)])


def classification(actual, values):
    p = probabilities(values)
    y = np.asarray(actual)
    if y.shape != (len(p),) or y.dtype.kind not in "iu" or not np.isin(y, [0, 1, 2]).all():
        raise ValueError("invalid class assignments")
    guess = p.argmax(axis=1)
    confidence = p.max(axis=1)
    entropy = -(p * np.log(np.clip(p, 1e-15, 1))).sum(axis=1) / np.log(3.)
    metrics = scores(y, guess)
    metrics["balanced_accuracy"] = float(np.mean([c["recall"] for c in metrics["classes"]]))
    metrics["rare_crash_recall"] = metrics["classes"][1]["recall"]
    metrics["brier"] = float(np.mean(np.sum((p - np.eye(3)[y])**2, axis=1)))
    metrics["reliability"] = reliability(confidence, guess == y)
    metrics["class_reliability"] = [reliability(p[:, i], y == i) for i in range(3)]
    metrics["distribution"] = [dict(probability=quantiles(p[y == i]), entropy=quantiles(entropy[y == i]),
                                    confidence=quantiles(confidence[y == i])) for i in range(3)]
    metrics["risk_curve"] = [dict(threshold=t, **selective(y, np.where(confidence >= t, guess, -1)))
                             for t in (.34, .45, .50, .60, .70, .80, .90, .95, 1.)]
    return metrics


def label_metrics(rows):
    actual = [r["truth"] for r in rows]
    labels = [r["label"] for r in rows]
    resolved = [r for r in rows if r["label"] >= 0]
    known = [r for r in rows if r["resolved_ms"] is not None]
    errors = sum(r["label"] != r["truth"] for r in resolved)
    return dict(**scores(actual, labels), coverage=len(resolved)/len(rows), disagreements=errors,
                disagreement_rate=errors/len(resolved) if resolved else None,
                resolved=len(resolved), pending=len(rows)-len(known), unresolved=len(known)-len(resolved),
                abstentions=selective(actual, labels),
                delay_ms=quantiles([r["resolved_ms"]-r["started_ms"] for r in resolved]),
                weight=quantiles([r["weight"] for r in resolved]))
