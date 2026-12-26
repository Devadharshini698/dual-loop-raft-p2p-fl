"""Paired validation on jittered overlapping features and intermittent alternate paths."""
import sys
from time import process_time
import numpy as np
from src.ml.compact_encoder import pack, unpack, diagnosis, pack_exact, unpack_exact
from src.matched_metrics import share, detector_series, detector_metrics
from src.evaluation import predict
from src.evaluation_protocol import derive_protocol_dataset
from src.ml.fast_loop import FastLoopNodeEngine, SplitFailureClassifier
from src.fault_stream import stream
from src.partition_guard import checked_alarm, adaptive_fused_alarm
from src.rare_guard import sustained_alarm
from run_partition_study import configure
from src.core.types import FaultEvent,FaultType
from run_matched_study import interval,save


def learning(seed,compact):
    rng=np.random.default_rng(seed)
    peers=[FastLoopNodeEngine(SplitFailureClassifier(seed)) for _ in range(5)]
    encode,decode = (pack_exact,unpack_exact) if compact=="exact" else (pack,unpack)
    traffic=0
    start=process_time()
    for step in range(5):
        for i,peer in enumerate(peers):
            x,y=derive_protocol_dataset(20,'B',seed*100+step*5+i,rare=True).training()
            for v,label in zip(x,y):
                vector=np.clip(v+rng.normal(0,.12,10),0,1)
                peer.classifier.predict_proba(vector)
                peer.train(vector,int(label))
        if compact:
            for p in peers:
                payload=encode(p.classifier.get_encoder_weights())
                traffic+=len(payload)
                p.classifier.set_encoder_weights(decode(payload))
        else:
            traffic+=sum(v.nbytes for p in peers for v in p.classifier.get_encoder_weights().values())
        w=share(peers)
        if compact:
            payload=encode(w)
            traffic+=len(peers)*len(payload)
            for p in peers:
                p.classifier.set_encoder_weights(decode(payload))
        else:
            traffic+=len(peers)*sum(v.nbytes for v in w.values())
    cpu=process_time()-start
    test=derive_protocol_dataset(500,'B',seed*100+90,split='test',rare=True)
    x,y=test.features,test.truth
    pred=predict(peers[0].classifier,np.clip(x+rng.normal(0,.12,x.shape),0,1))
    return [traffic,cpu,float(np.mean(pred==y)),float(np.mean(pred[y==1]==1))]


def detection(seed):
    def setup(net):
        probe=configure(net,seed,'Crash during partition')
        probe.adaptive=True
        rng=np.random.default_rng(seed)
        for t in range(3900,12500,1100):
            probe.net.add_fault(FaultEvent(t,t+int(rng.integers(100,900)),FaultType.LINK_DROP,('observer','leader')))
        return probe
    samples,labels,_,actual=stream(seed,'custom',guarded=True,plan=setup)
    raw=detector_series(samples,labels,seed)['Online']
    flags=list(adaptive_fused_alarm(samples,checked_alarm(samples,sustained_alarm(samples,raw))))
    states=[diagnosis(a,s) for a,s in zip(flags,samples)]
    truth=[state == 1 for state in actual][40:]
    return [detector_metrics(truth,v[40:]) for v in (flags,[s=='suspected crash' for s in states])],states[40:].count('uncertain')/len(truth)


if __name__=='__main__':
    rows=[]
    fresh = "--fresh" in sys.argv
    for seed in (range(85000,85030) if fresh else range(84000,84030)):
        d,u=detection(seed)
        rows.append(dict(seed=seed,base=learning(seed,False),compact=learning(seed,True),exact=learning(seed,"exact"),d=d,u=u))
    save('compact_holdout.json' if fresh else 'compact_validation.json',rows)
    for k in ('base','compact','exact'):
        print(k,np.mean([r[k] for r in rows],axis=0))
    print('paired accuracy change',interval([r['compact'][2]-r['base'][2] for r in rows]))
    for i in (0,1):
        print('misses mistakes mean-delay',sum(r['d'][i]['missed_crashes'] for r in rows),sum(r['d'][i]['mistakes'] for r in rows),np.mean([t for r in rows for t in r['d'][i]['detection_ms']]))
    print('uncertain',np.mean([r['u'] for r in rows]))
