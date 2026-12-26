"""Frozen policy comparison on distribution shifts and repeated outages."""
import numpy as np
from src.core.types import FaultType,FaultEvent
from src.fault_stream import stream,schedule,WITNESSES
from src.partition_guard import AlternateProbe,checked_alarm,fused_alarm,adaptive_fused_alarm
from src.rare_guard import sustained_alarm
from src.ml.confidence_alarm import ConfidenceAlarm
from src.matched_metrics import detector_metrics,intervals
from src.evaluation import fit_model
from src.evaluation_protocol import protocol_training
from run_matched_study import save,interval

CASES=('back-to-back','shared isolation','bursty asymmetry','rolling witnesses','long jitter','mixed recurrence')


def plan(net,seed,case,adaptive=True):
    rng=np.random.default_rng(seed)
    probe=AlternateProbe(net.clock,seed+900000,loss=float(rng.uniform(.01,.12)),delay=8.)
    probe.adaptive=adaptive
    def crash(a,b):
        for path in (net,probe.net):
            path.add_fault(FaultEvent(a,b,FaultType.NODE_CRASH,('leader',)))
    if case in ('back-to-back','mixed recurrence'):
        schedule(net,'leader_partition',4000,12000)
        a=4500+int(rng.integers(0,5))*100
        b=a+int(rng.integers(5,10))*100
        crash(a,b)
        c=b+int(rng.integers(2,8))*100
        crash(c,c+int(rng.integers(3,9))*100)
        if case=='mixed recurrence':
            crash(13000,17000)
    elif case=='shared isolation':
        schedule(net,'leader_partition',4000,11000)
        probe.net.add_fault(FaultEvent(4000,11000,FaultType.LINK_DROP,('observer','leader')))
    elif case=='bursty asymmetry':
        for a in range(4000,14000,700):
            net.add_fault(FaultEvent(a,a+int(rng.integers(150,650)),FaultType.ASYMMETRIC_LOSS,('leader','observer'),{'loss_ratio':.95}))
    elif case=='rolling witnesses':
        crash(6000,17000)
        for i,w in enumerate(WITNESSES):
            net.add_fault(FaultEvent(4000+i*1100,7400+i*1100,FaultType.LINK_DROP,(w,'observer')))
    elif case=='long jitter':
        for w in ('observer',*WITNESSES):
            net.set_link('leader',w,mean_ms=95,sigma_ms=55,loss_ratio=.07)
    return probe


def policies(samples,p):
    raw=p>=.60
    sustained=list(sustained_alarm(samples,raw))
    checked=list(checked_alarm(samples,sustained))
    out={'raw':raw,'sustained':sustained,'alternate':checked,
         'fusion':list(fused_alarm(samples,checked)),
         'bounded':list(adaptive_fused_alarm(samples,checked))}
    for name,mode in [('calibrated-report',False),('compound',True),('adaptive','adaptive'),('refined','refined')]:
        monitor=ConfidenceAlarm(compound=mode)
        out[name]=[monitor.observe(score,s)['active'] for score,s in zip(p,samples)]
    return out


def metrics(truth,flags):
    d=detector_metrics(truth,flags)
    return dict(misses=d['missed_crashes'],hits=len(d['detection_ms']),false=d['mistakes'],
                false_ms=int(np.sum(np.asarray(flags)&~np.asarray(truth)))*100,
                delays=d['detection_ms'])


def trial(seed,case):
    samples,_,_,states=stream(seed,'custom',guarded=True,plan=lambda net:plan(net,seed,case))
    model=fit_model(*protocol_training()[:2], seed, 2, protocol_training()[2])
    p=np.array([model.predict_proba(s['vector'])[1] for s in samples])
    truth=[state == 1 for state in states][40:]
    return dict(seed=seed,case=case,episodes=len(intervals(truth)),
                policies={k:metrics(truth,v[40:]) for k,v in policies(samples,p).items()})


def summarize(rows):
    for name in rows[0]['policies']:
        group=[r['policies'][name] for r in rows]
        print(name, [sum(x[k] for x in group) for k in ('hits','misses','false','false_ms')],
              round(np.mean([d for x in group for d in x['delays']]),1))
    for case in CASES:
        g=[r for r in rows if r['case']==case]
        print(case,[(k,sum(r['policies'][k]['hits'] for r in g),sum(r['policies'][k]['false'] for r in g))
                    for k in ('compound','adaptive','refined')])
    print('paired false duration delta CI',interval([np.mean([r['policies']['refined']['false_ms']-r['policies']['adaptive']['false_ms']
                    for r in rows if r['seed']==s]) for s in sorted({r['seed'] for r in rows})]))


if __name__=='__main__':
    rows=[trial(s,c) for s in range(280100,280130) for c in CASES]
    save('independent_checkpoints.json',rows)
    summarize(rows)
