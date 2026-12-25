from run_integrated_alarm_validation import plan
from run_flower_network_validation import evaluate
from run_matched_study import save
import numpy as np


def run():
    rows=[]
    for seed in list(range(179100,179130))+list(range(191100,191130)):
        for mode in ('original','lossless','int16'):
            for compound in ("adaptive","refined"):
                rows.append(dict(compound=compound, **evaluate(seed,mode,raw_alarm=True,
                                 setup=lambda net:plan(net,seed),compound=compound)))
            a,b=rows[-2:]
            assert a['curve']==b['curve'] and a['bytes']==b['bytes']
    save('refined_contact_holdout.json',rows)
    for mode in ('original','lossless','int16'):
        for policy in ("adaptive","refined"):
            g=[r for r in rows if r['mode']==mode and r['compound']==policy]
            print(mode,policy,[sum(r[k] for r in g) for k in ('hits','miss','mistakes')],
                  np.mean([v for r in g for v in r['delays']]),
                  np.mean([r['accuracy'] for r in g]),np.mean([r['bytes'] for r in g]))

if __name__=='__main__':
    run()

