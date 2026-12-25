"""Unseen network distribution and full factorial retry-policy validation."""
import json
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np
from src.core.types import FaultEvent,FaultType
from run_incremental_validation import NewTrial,CASES,MODES
from run_raft_fl_independent import POLICIES
from run_matched_study import ROOT,save,interval


class FreshTrial(NewTrial):
    def __init__(self,seed,case,policy,mode,staggered):
        super().__init__(seed,case,policy,mode,True)
        rng=np.random.default_rng(seed+73431)
        for a in self.ids:
            for b in self.ids:
                if a!=b:
                    self.net.set_link(a,b,mean_ms=float(rng.uniform(8,38)),
                                      sigma_ms=float(rng.uniform(3,15)),loss_ratio=float(rng.uniform(.005,.022)))
        if case=='partition then two crashes':
            peer=next(p for p in self.ids if p not in (self.observer,self.target))
            self.net.add_fault(FaultEvent(1050,1750,FaultType.LINK_DELAY,(peer,self.observer),{'delay_ms':125}))
        for node in self.nodes.values():
            node.stop_crashed_heartbeats=True
            node.stagger_retries=staggered
            node.coalesce_heartbeats=staggered
        self.staggered=staggered


def seed_batch(seed):
    rows=[]
    for case in CASES:
        for policy in POLICIES:
            for mode in MODES:
                for flag in (False,True):
                    try:
                        row=FreshTrial(seed,case,policy,mode,flag).run()
                        row['error']=None
                    except (AssertionError,ValueError,RuntimeError) as e:
                        row=dict(seed=seed,case=case,policy=policy,mode=mode,error=f'{type(e).__name__}: {e}')
                    row['staggered']=flag
                    rows.append(row)
    return rows


def run():
    directory=ROOT/'election_retry_fresh_seeds'
    directory.mkdir(exist_ok=True)
    seeds=range(580100,580120)
    todo=[s for s in seeds if not (directory/f'{s}.json').exists()]
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs={pool.submit(seed_batch,s):s for s in todo}
        for job in as_completed(jobs):
            seed=jobs[job]
            result=job.result()
            (directory/f'{seed}.json').write_text(json.dumps(result,allow_nan=False),encoding='utf8')
            print('finished seed',seed,'errors',sum(bool(r.get('error')) for r in result),flush=True)
    rows=[r for seed in seeds for r in json.loads((directory/f'{seed}.json').read_text())]
    save('election_retry_fresh_factorial.json',rows)
    for policy in POLICIES:
        for flag in (False,True):
            g=[r for r in rows if r['policy']==policy and r['mode']=='original' and r['staggered']==flag and not r.get('error')]
            link=[r for r in g if r['case']=='alternating directional loss']
            print(policy,flag,[sum(r[k] for r in g) for k in ('hits','failovers','crashes','attempts','false_episodes','completed','exact')],
                  sum(r['attempts'] for r in link),sum(r['leaders'] for r in link),
                  np.mean([r['traffic_bytes'] for r in g]),np.mean([r['accuracy'] for r in g]),flush=True)

if __name__=='__main__':
    run()
