"""Small NumPy multinomial logistic comparator for ten telemetry inputs."""
import numpy as np


class MultinomialLogistic:
    def __init__(self, default_lr=.05, l2_reg=1e-4):
        if default_lr <= 0 or l2_reg < 0:
            raise ValueError("invalid logistic optimization settings")
        self.weights = np.zeros((10, 3), dtype=float)
        self.bias = np.zeros(3, dtype=float)
        self.default_lr, self.l2_reg = float(default_lr), float(l2_reg)

    def predict_proba(self, x):
        vector = np.asarray(x, dtype=float)
        if vector.shape != (10,) or not np.isfinite(vector).all():
            raise ValueError("expected finite 10-feature vector")
        logits = vector @ self.weights + self.bias
        scores = np.exp(logits-logits.max())
        return scores / scores.sum()

    def partial_fit(self, x, label, confidence_weight, lr=None):
        self._validate_target(label, confidence_weight)
        rate = self.default_lr if lr is None else lr
        if not np.isfinite(rate) or rate <= 0:
            raise ValueError("invalid learning rate")
        vector = np.asarray(x, dtype=float)
        p = self.predict_proba(vector)
        loss = -confidence_weight * np.log(max(p[label], 1e-12))
        loss += .5 * self.l2_reg * np.square(self.weights).sum()
        gradient = p.copy()
        gradient[label] -= 1.
        gradient *= confidence_weight
        self.weights -= rate * (vector[:, None] * gradient + self.l2_reg*self.weights)
        self.bias -= rate * gradient
        return float(loss)

    @staticmethod
    def predictive_entropy(probs):
        values = np.asarray(probs, dtype=float)
        return float(-(values*np.log(np.clip(values, 1e-12, 1))).sum()/np.log(3))

    @staticmethod
    def _validate_target(label, confidence_weight):
        if label not in (0, 1, 2) or not .1 <= confidence_weight <= 1.:
            raise ValueError("invalid label or confidence")
