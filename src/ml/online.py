"""Optional bounded reweighting and replay for the existing fast loop."""
from collections import deque
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class LearningOptions:
    class_weighting: bool = False
    replay_per_class: int = 0
    adapt: bool = True
    drift: bool = True

    def __post_init__(self):
        if type(self.replay_per_class) is not int or not 0 <= self.replay_per_class <= 32:
            raise ValueError("replay capacity must be 0–32 per class")


class OnlineLearner:
    def __init__(self, engine, options=LearningOptions()):
        self.engine, self.options = engine, options
        self.history = [deque(maxlen=options.replay_per_class) for _ in range(3)]
        self.replays = 0

    def weight(self, label, confidence):
        if not self.options.class_weighting:
            return confidence
        counts = self.engine.class_counts
        # Downweight common labels while retaining the existing confidence bounds.
        factor = np.sqrt((counts.min() + 1) / (counts[label] + 1))
        return float(max(.1, confidence * max(.25, factor)))

    def train(self, vector, label, confidence):
        if label not in (0, 1, 2):
            raise ValueError("only resolved protocol labels are trainable")
        weight = self.weight(label, confidence)
        loss = self.engine.train(vector, label, weight, adapt=self.options.adapt,
                                 drift=self.options.drift)
        if self.options.replay_per_class:
            self.replay(label)
            self.history[label].append((np.array(vector, copy=True), float(confidence)))
        return loss

    def replay(self, current):
        # At most one historical update, from a previously observed minority class.
        counts = self.engine.class_counts
        choices = [i for i, rows in enumerate(self.history)
                   if rows and i != current and counts[i] < counts[current]]
        if not choices:
            return
        label = min(choices, key=lambda i: counts[i])
        vector, confidence = self.history[label].popleft()
        self.engine.classifier.partial_fit(vector, label, self.weight(label, confidence),
                                           lr=self.engine.base_lr)
        self.replays += 1
