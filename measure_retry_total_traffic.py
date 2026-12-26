"""Measure alternate-path serialized bytes on the chosen policy, without changing messages."""
import json
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from run_incremental_validation import NewTrial,CASES,MODES
from run_election_retry_fresh import FreshTrial
from run_matched_study import save,ROOT


class MeterProbe:
    def probe_for(self,target):
        probe=super().probe_for(target)
        if not hasattr(probe,'study_bytes'):
            probe.study_bytes=0
            send=probe.net.send
            def measured(msg):
                wire=dict(sender=msg.sender_id,receiver=msg.receiver_id,term=msg.term,kind=msg.msg_type.name,
                          boot=msg.boot_id,index=msg.log_index,log_term=msg.log_term,heard=msg.peer_heard_map,payload=msg.payload)
                result=send(msg)
                if probe.net.records[-1].transmitted:
                    probe.study_bytes+=len(json.dumps(wire,separators=(',',':')).encode())+28
                return result
            probe.net.send=measured
        return probe


class Prior(MeterProbe,NewTrial):
    pass

class Fresh(MeterProbe,FreshTrial):
    pass


def batch(seed):
    fresh=seed>=580100
    rows=[]
    for case in CASES:
        for mode in (MODES if fresh else ('original',)):
            for flag in (False,True):
                if fresh:
                    t=Fresh(seed,case,'adaptive',mode,flag)
                else:
                    t=Prior(seed,case,'adaptive',mode,True)
                    for node in t.nodes.values():
                        node.stop_crashed_heartbeats=True
                        node.stagger_retries=flag
                        node.coalesce_heartbeats=flag
                r=t.run()
                r['staggered']=flag
                r['alternate_bytes']=sum(p.study_bytes for p in t.probes.values())
                r['total_bytes']=r['traffic_bytes']+r['alternate_bytes']
                rows.append(r)
    return rows

if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=[r for group in pool.map(batch,[*range(480100,480120),*range(580100,580120)]) for r in group]
    save('election_retry_total_traffic.json',rows)
    for cohort in (4801,5801):
        for mode in MODES:
            for flag in (False,True):
                g=[r for r in rows if r['seed']//100==cohort and r['mode']==mode and r['staggered']==flag]
                if g:print(cohort,mode,flag,len(g),np.mean([r['total_bytes'] for r in g]),np.mean([r['alternate_bytes'] for r in g]),flush=True)
