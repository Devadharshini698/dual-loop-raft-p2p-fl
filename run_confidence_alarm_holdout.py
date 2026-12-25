"""Compare confidence reporting and alarm decisions on previously unused seeds."""
import numpy as np
from run_calibration_study import fit
from run_flower_network_validation import evaluate
from run_matched_study import save


def run():
    cal = fit()
    rows = []
    for seed in range(118200,118230):
        case = ('Restart during partition','Crash + witness outage','Lossy alternate path')[seed%3]
        for mode in ('original','lossless','int16'):
            for policy, estimator, raw in [('baseline',None,False),('calibrated',cal,False),('split',cal,True)]:
                r = evaluate(seed,mode,estimator,case,raw)
                rows.append(dict(policy=policy,case=case,**r))
            baseline, calibrated, split = rows[-3:]
            assert split['ece']==calibrated['ece'] and split['brier']==calibrated['brier']
            for key in ('hits','miss','mistakes','delays','curve','bytes'):
                assert split[key]==baseline[key], (seed,mode,key)
    save('confidence_alarm_holdout.json',rows)
    for mode in ('original','lossless','int16'):
        for policy in ('baseline','calibrated','split'):
            g=[r for r in rows if r['mode']==mode and r['policy']==policy]
            print(mode,policy,[sum(r[k] for r in g) for k in ('hits','miss','mistakes')],
                  np.mean([v for r in g for v in r['delays']]),
                  [round(np.mean([r[k] for r in g]),6) for k in ('ece','brier','accuracy','bytes')])

if __name__=='__main__':
    run()
