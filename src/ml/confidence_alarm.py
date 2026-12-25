"""Advisory crash monitor shared by the Observatory and encoder validation."""
import json
from pathlib import Path
import numpy as np
from .crash_calibration import CrashCalibrator


class ConfidenceAlarm:
    def __init__(self, calibrator=None, compound="adaptive"):
        if calibrator is None:
            table = json.loads(Path(__file__).with_name('crash_calibration.json').read_text())
            calibrator = CrashCalibrator()
            calibrator.count[:] = table['count']
            calibrator.positive[:] = table['positive']
        self.calibrator = calibrator
        self.last_positive = None
        self.stale_since = None
        self.until = -1
        self.witness_gap = False
        self.interruptions = 0
        self.known_boot = None
        self.restart_at = None
        self.compound = compound
        self.last_alternate = None

    def observe(self, score, sample):
        now = sample['time']
        confirmed = sample.get('confirmed', False)
        positive = bool(sample['received'] or sample['alive'] or confirmed)
        if positive:
            self.last_positive = now
        if sample['received'] or sample['alive'] or sample['replies'] < 2:
            self.stale_since = None
        elif self.stale_since is None:
            self.stale_since = now
        if confirmed:
            self.until = now + 300
        if sample['received']:
            self.until = -1
        persistent = self.stale_since is not None and now-self.stale_since >= 3000
        early = (self.last_positive is not None and 400 <= now-self.last_positive <= 2400
                 and sample['replies'] >= 2)
        active = not positive and (early or (now > self.until and (score >= .60 or persistent)))
        active = self._compound_alarm(sample, positive, active)
        confidence = self.calibrator(np.array([score]), [sample])[0]
        return dict(raw_score=float(score), confidence=float(confidence), active=bool(active))


    def _compound_alarm(self, sample, positive, active):
        now = sample['time']
        confirmed = sample.get('confirmed', False)
        boot = max((sample[k] for k in ('direct_boot','alternate_boot')
                    if sample.get(k) is not None), default=None)
        if boot is not None and (self.known_boot is None or boot > self.known_boot):
            if self.known_boot is not None:
                self.restart_at = now
            self.known_boot = boot
        if self.compound and self.last_positive is not None:
            if confirmed and self.last_alternate is not None and now-self.last_alternate >= 400:
                self.interruptions += 1
            if confirmed:
                self.last_alternate = now
            if sample['received']:
                self.last_alternate = None
                self.interruptions = 0
            if positive:
                self.witness_gap = False
            elif sample['replies'] < 2:
                self.witness_gap = True
            age = now-self.last_positive
            if self.last_alternate is not None:
                active = not positive and age >= 500
            elif self.witness_gap and not positive:
                active = age >= 200
        if not positive and self.last_positive is not None:
            active = self._restart_grace(sample, now, active)
        return active

    def _restart_grace(self, sample, now, active):
        age = now-self.last_positive
        since_restart = None if self.restart_at is None else now-self.restart_at
        if self.compound == "refined" and self.last_alternate is not None:
            if since_restart is not None and since_restart <= 6000:
                return age >= 900
        if self.compound in ("adaptive", "refined"):
            if self.last_alternate is not None and self.interruptions >= 2:
                if since_restart is not None and since_restart <= 4000:
                    return age >= 800
            elif self.last_alternate is None and self.witness_gap and sample['replies'] == 0:
                return age >= 100
        return active
