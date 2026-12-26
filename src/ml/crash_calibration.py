"""Estimate crash frequency conditional on score and recent reachability evidence."""
import numpy as np


class CrashCalibrator:
    def __init__(self):
        self.positive = np.zeros((3,10))
        self.count = np.zeros((3,10))
        self.fit_seeds = set()

    def keys(self,p,samples):
        evidence = [0 if s['received'] or s['alive'] or s.get('confirmed') else
                    1 if s['replies'] < 2 else 2 for s in samples]
        return np.array(evidence), np.clip((p*10).astype(int),0,9)

    def fit_trace(self, p, samples, truth, *, seed, split):
        if split not in ("train", "validation") or seed in self.fit_seeds:
            raise ValueError("calibration requires a unique training or validation trace")
        p = np.asarray(p)
        truth = np.asarray(truth)
        if (p.shape != (len(samples),) or truth.shape != p.shape
                or not np.isfinite(p).all() or np.any((p < 0) | (p > 1))
                or not np.isin(truth, [0, 1]).all()):
            raise ValueError("invalid calibration observations")
        keys = self.keys(p, samples)
        np.add.at(self.count, keys, 1)
        np.add.at(self.positive, keys, truth)
        self.fit_seeds.add(seed)

    def check_holdout(self, seed):
        if seed in self.fit_seeds:
            raise ValueError("evaluation seed was used to fit calibration")

    def __call__(self,p,samples):
        keys=self.keys(p,samples)
        return (self.positive[keys]+4*p)/(self.count[keys]+4)
