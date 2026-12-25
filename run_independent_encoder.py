"""Encoder and frozen default validation on a second independent cohort."""
import numpy as np
from run_independent_checkpoints import CASES,plan
from run_flower_network_validation import evaluate
from run_matched_study import save

if __name__=='__main__':
    rows=[]
    for seed in range(290100,290130):
        for case in CASES:
            for mode in ('original','lossless','int16'):
                rows.append(dict(case=case,**evaluate(seed,mode,raw_alarm=True,
                    setup=lambda net:plan(net,seed,case),compound='adaptive')))
    save('independent_encoder.json',rows)
    for mode in ('original','lossless','int16'):
        g=[r for r in rows if r['mode']==mode]
        print(mode,[sum(r[k] for r in g) for k in ('hits','miss','mistakes','false_ms')],
              np.mean([v for r in g for v in r['delays']]),
              np.mean([r['accuracy'] for r in g]),np.mean([r['bytes'] for r in g]))
