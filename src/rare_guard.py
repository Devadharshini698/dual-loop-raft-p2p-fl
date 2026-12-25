"""Optional local class prototypes and a training-independent liveness alarm."""
import numpy as np


class RareGuard:
    """Keep per-class running means. Only reinforce well-supported crash predictions."""

    def __init__(self, model):
        self.model = model
        self.counts = np.zeros(3, dtype=int)
        self.centers = np.zeros((3, 10))

    def observe(self, vector, label):
        if label not in (0, 1, 2):
            return
        self.counts[label] += 1
        self.centers[label] += (vector - self.centers[label]) / self.counts[label]

    def predict_proba(self, vector):
        probs = self.model.predict_proba(vector)
        if min(self.counts[:2]) < 2 or probs[1] >= .60:
            return probs
        distances = np.linalg.norm(self.centers - vector, axis=1)
        other = min(distances[i] for i in (0, 2) if self.counts[i])
        if distances[1] > .35 or distances[1] * 2 >= other:
            return probs
        # Advisory score, not a calibrated probability.
        strength = 1 - distances[1] / other
        return (1 - strength) * probs + strength * np.array([0., 1., 0.])

    def predictive_entropy(self, probs):
        return self.model.predictive_entropy(probs)


def sustained_alarm(samples, baseline):
    """Flag persistent unavailability independently of training or election authority."""
    stale_since = None
    for item, alarm in zip(samples, baseline, strict=True):
        if item['received'] or item['alive'] or item['replies'] < 2:
            stale_since = None
        elif stale_since is None:
            stale_since = item['time']
        overdue = stale_since is not None and item['time'] - stale_since >= 3000
        yield bool(alarm or overdue)
