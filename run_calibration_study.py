"""Fit on separate fault traces and validate scores and actions on held-out faults."""
import numpy as np
from src.ml.crash_calibration import CrashCalibrator
from src.evaluation import failure_data,fit_model
from src.fault_stream import stream
from run_partition_study import configure
from run_flower_network_validation import evaluate
from run_matched_study import save


def fit():
    cal=CrashCalibrator()
    for seed in range(101000,101060):
        case=('Short restart','Crash during partition','Variable partition','All paths blocked')[seed%4]
        samples=stream(seed,'custom',guarded=True,plan=lambda net:configure(net,seed,case))[0][40:]
        model=fit_model(*failure_data(180,'A',seed+40000),seed,2)
        cal.fit_trace(np.array([model.predict_proba(s['vector'])[1] for s in samples]),samples)
    return cal


def run():
    cal=fit()
    rows=[]
    for seed in range(107000,107030):
        case=('Restart during partition','Crash + witness outage','Lossy alternate path')[seed%3]
        for mode in ('original','lossless','int16'):
            for name,estimator in [('before',None),('after',cal)]:
                rows.append(dict(stage=name,case=case,**evaluate(seed,mode,estimator,case)))
    save('flower_calibration.json',rows)
    for mode in ('original','lossless','int16'):
        for stage in ('before','after'):
            group=[r for r in rows if r['mode']==mode and r['stage']==stage]
            print(mode,stage,[np.mean([r[k] for r in group]) for k in ('ece','brier','accuracy','bytes')],
                  [sum(r[k] for r in group) for k in ('hits','miss','mistakes')])

if __name__=='__main__':
    run()
