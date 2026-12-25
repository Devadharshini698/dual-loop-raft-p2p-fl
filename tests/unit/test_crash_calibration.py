import numpy as np
from src.ml.crash_calibration import CrashCalibrator


def test_calibration_uses_evidence_and_handles_empty_bins():
    cal = CrashCalibrator()
    p = np.full(20,.6)
    rows = [dict(received=i<10,alive=0,replies=3,down=i>=10) for i in range(20)]
    np.testing.assert_allclose(cal(p,rows),p)
    cal.fit_trace(p,rows)
    scores = cal(p,[{k:v for k,v in r.items() if k!='down'} for r in rows])
    assert scores[0] < .3 and scores[-1] > .8
