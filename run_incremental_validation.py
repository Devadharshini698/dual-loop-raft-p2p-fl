"""Paired full/incremental simulation under new compound fault schedules."""
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from run_raft_fl_independent import Trial,POLICIES
from src.core.types import FaultEvent,FaultType,Role
from src.core.streams import generator
from src.fl.p2p_fl_task import flower_runtime_status
from run_matched_study import ROOT,save,interval

CASES=('successor crash under jitter','partition then two crashes','alternating directional loss')
MODES=('original','lossless','int16')


class NewTrial(Trial):
    def __init__(self,seed,case,policy,mode,incremental):
        super().__init__(seed,case,policy,mode,incremental)
        self.replica_mode=incremental
        self.rng_fault=generator(seed,"fault_schedule")
        profile_rng=generator(seed,"incremental_links")
        self.observed_terms={}
        self.round_interrupted=[]
        self.fault_targets=[]
        for a in self.ids:
            for b in self.ids:
                if a!=b:
                    self.net.set_link(a,b,mean_ms=float(profile_rng.uniform(12,33)),
                                      sigma_ms=float(profile_rng.uniform(4,12)),loss_ratio=.012)

    def fault(self,now,second=False):
        leader=self.leader()
        if leader is None:return False
        target=leader.node_id
        if self.case=='alternating directional loss':
            for i,peer in enumerate(self.ids):
                if peer!=target:
                    edge=(target,peer) if second else (peer,target)
                    self.net.add_fault(FaultEvent(now+i*15,now+400+i*15,FaultType.ASYMMETRIC_LOSS,
                                                 edge,{'loss_ratio':.98}))
            return True
        if self.case=='partition then two crashes' and not second:
            for peer in self.ids:
                if peer!=target:
                    self.net.add_fault(FaultEvent(now,now+330,FaultType.LINK_DROP,(target,peer)))
        return self.crash_leader(now)

    def crash_leader(self,now):
        leader=self.leader()
        if leader is None:return False
        target=leader.node_id
        end=now+int(self.rng_fault.integers(440,820))
        self.events.append((target,now,end))
        self.fault_targets.append(target)
        book=self.sessions[target].book
        self.round_interrupted.append((book.round_id,len(book.accepted)))
        self.net.add_fault(FaultEvent(now,end,FaultType.NODE_CRASH,(target,)))
        self.probe_for(target).net.add_fault(FaultEvent(now,end,FaultType.NODE_CRASH,('leader',)))
        return True

    def inspect(self,now):
        for node in self.nodes.values():
            if node.role is Role.LEADER and node.node_id not in self.net.crashed:
                previous=self.observed_terms.setdefault(node.current_term,node.node_id)
                assert previous==node.node_id,'election safety violation'
        return super().inspect(now)

    def run(self):
        first=second=third=False
        for now in range(675,4501,25):
            self.clock.advance_to(now)
            leader=self.inspect(now)
            if self.case=='partition then two crashes':
                if now==850 and leader:
                    for peer in self.ids:
                        if peer!=leader.node_id:
                            self.net.add_fault(FaultEvent(now,now+325,FaultType.LINK_DROP,(leader.node_id,peer)))
                if now>=1250 and not first:first=self.crash_leader(now)
                if now>=1950 and not second:second=self.crash_leader(now)
            else:
                if now>=900 and not first:first=self.fault(now)
                if now>=1550 and not second:second=self.fault(now,True)
            if now%50==0 and self.observer not in self.net.crashed:self.evidence(now)
            if now>=750 and now%50==0 and self.observer not in self.net.crashed:self.dispatch(now)
            if now in (750,1250,1750,2250,2750):self.exchange_encoder(leader,now)
        row=self.result()
        row.update(incremental=self.replica_mode, fault_targets=self.fault_targets,
                   interrupted=self.round_interrupted, raft_bytes=self.net.categories.get('raft',0)-self.base_categories.get('raft',0))
        return row


def seed_batch(seed):
    rows=[]
    for case in CASES:
        for policy in POLICIES:
            for mode in MODES:
                for replication in (False,True):
                    trial=None
                    try:
                        trial=NewTrial(seed,case,policy,mode,replication)
                        row=trial.run()
                        row['error']=None
                    except (AssertionError,ValueError,RuntimeError) as exc:
                        row=dict(seed=seed,case=case,policy=policy,mode=mode,
                                 incremental=replication,error=f'{type(exc).__name__}: {exc}')
                        if trial is not None:
                            row['failure_ms']=trial.clock.now_ms
                        print('FAILED',row,flush=True)
                    rows.append(row)
    return rows


def run():
    assert flower_runtime_status()['backend']=='flower'
    rows=[]
    seeds=list(range(480100,480120))
    # Keep seed results in the unique directory for this invocation.
    directory=ROOT/'incremental_seed_rows'
    directory.mkdir(parents=True, exist_ok=True)
    todo=[s for s in seeds if not (directory/f'{s}.json').exists()]
    if todo:
        with ProcessPoolExecutor(max_workers=4) as pool:
            from concurrent.futures import as_completed
            jobs={pool.submit(seed_batch,s):s for s in todo}
            for job in as_completed(jobs):
                seed=jobs[job]
                result=job.result()
                save(str(directory.name) + f'/{seed}.json', result)
                print('finished seed',seed,flush=True)
    for seed in seeds:
        rows.extend(json.loads((directory/f'{seed}.json').read_text()))
    save('incremental_full_factorial.json',rows)
    print('failed trials',[(r['seed'],r['case'],r['policy'],r['mode'],r['incremental'],r['error']) for r in rows if r.get('error')],flush=True)
    summarize(rows)


def summarize(rows):
    for policy in POLICIES:
        for incremental in (False,True):
            group=[r for r in rows if r['policy']==policy and r['mode']=='original' and r['incremental']==incremental and not r.get('error')]
            print(policy,incremental,[sum(r[k] for r in group) for k in ('hits','crashes','failovers','attempts','false_episodes','completed','exact')],
                  np.mean([r['accuracy'] for r in group]),np.mean([r['traffic_bytes'] for r in group]))
    for mode in MODES:
        for replication in (False,True):
            g=[r for r in rows if r['policy']=='adaptive' and r['mode']==mode and r['incremental']==replication and not r.get('error')]
            print(mode,replication,[sum(r[k] for r in g) for k in ('hits','crashes','failovers','completed','exact')],
                  np.mean([r['accuracy'] for r in g]),np.mean([r['traffic_bytes'] for r in g]),np.mean([r['encoder_bytes'] for r in g]))

if __name__=='__main__':
    run()
