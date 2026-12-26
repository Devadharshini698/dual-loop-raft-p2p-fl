"""Isolate the probe scheduling effect under new distributions."""
import numpy as np
from run_independent_checkpoints import CASES,plan,policies,metrics
from src.fault_stream import stream
from src.evaluation import fit_model
from src.evaluation_protocol import protocol_training
from run_matched_study import save,interval


def trial(seed,case,adaptive):
    probes=[]
    def setup(net):
        probes.append(plan(net,seed,case,adaptive))
        return probes[-1]
    samples,_,_,states=stream(seed,'custom',guarded=True,plan=setup)
    model=fit_model(*protocol_training()[:2], seed, 2, protocol_training()[2])
    p=np.array([model.predict_proba(s['vector'])[1] for s in samples])
    m=metrics([state == 1 for state in states][40:],policies(samples,p)['adaptive'][40:])
    return dict(seed=seed,case=case,adaptive=adaptive,messages=len(probes[0].net.records),**m)

if __name__=='__main__':
    rows=[trial(s,c,a) for s in range(280100,280130) for c in CASES for a in (False,True)]
    save('independent_probe_ablation.json',rows)
    for a in (False,True):
        g=[r for r in rows if r['adaptive']==a]
        print(a,[sum(r[k] for r in g) for k in ('messages','hits','misses','false','false_ms')])
    print('paired message delta CI',interval([sum(b['messages']-a['messages'] for a,b in zip(rows[::2],rows[1::2]) if a['seed']==s) for s in range(280100,280130)]))
