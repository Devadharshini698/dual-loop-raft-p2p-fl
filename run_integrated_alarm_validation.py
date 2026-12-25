"""Paired tests of the deployed monitor under three compound simulated faults."""
import numpy as np
from run_flower_network_validation import evaluate
from run_partition_study import configure
from run_matched_study import save
from src.core.types import FaultEvent, FaultType


def plan(net,seed):
    index=seed%3
    base=('Restart during partition','Crash + witness outage','Variable partition')[index]
    probe=configure(net,seed,base)
    rng=np.random.default_rng(seed+131)
    for start in range(3800,13000,1100):
        stop=start+int(rng.integers(250,850))
        probe.net.add_fault(FaultEvent(start,stop,FaultType.LINK_DROP,('observer','leader')))
        net.add_fault(FaultEvent(start,stop,FaultType.LINK_DELAY,('c','observer'),{'delay_ms':150}))
    return probe


def run():
    rows=[]
    for seed in range(131100,131130):
        for mode in ('original','lossless','int16'):
            rows.append(evaluate(seed,mode,raw_alarm=True,setup=lambda net:plan(net,seed)))
    save('integrated_alarm_validation.json',rows)
    for mode in ('original','lossless','int16'):
        group=[r for r in rows if r['mode']==mode]
        print(mode,[sum(r[k] for r in group) for k in ('hits','miss','mistakes')],
              np.mean([v for r in group for v in r['delays']]),
              [np.mean([r[k] for r in group]) for k in ('accuracy','bytes','ece')])
    for a,b,c in zip(rows[::3],rows[1::3],rows[2::3]):
        for key in ('curve','hits','miss','mistakes','delays'):
            assert a[key]==b[key]==c[key]

if __name__=='__main__':
    run()
