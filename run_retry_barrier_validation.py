"""Second held-out factorial study with current-term leader barrier and measured probe bytes."""
import json
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np
from run_incremental_validation import CASES,MODES
from run_raft_fl_independent import POLICIES
from measure_retry_total_traffic import MeterProbe, Prior, Fresh
from run_matched_study import ROOT,save,interval


def execute(seed,case,policy,mode,enhanced,coalesce_limit=None, stable_order=False):
    if seed<580100:
        trial=Prior(seed,case,policy,mode,True)
        for n in trial.nodes.values():
            n.stop_crashed_heartbeats=True
            n.stagger_retries=enhanced
            n.coalesce_heartbeats=enhanced
    else:
        trial=Fresh(seed,case,policy,mode,enhanced)
    for n in trial.nodes.values():
        n.replication.leader_barrier=enhanced
        n.replication.heartbeat_coalesce_limit_ms=coalesce_limit
        n.replication.stable_retry_order=stable_order
    result=trial.run()
    result.update(enhanced=enhanced,error=None,
                  alternate_bytes=sum(p.study_bytes for p in trial.probes.values()))
    result['total_bytes']=result['traffic_bytes']+result['alternate_bytes']
    return result


def batch(seed):
    rows=[]
    for case in CASES:
        for policy in (POLICIES if seed>=680100 else ('adaptive',)):
            for mode in (MODES if seed>=680100 else ('original',)):
                for flag in (False,True):
                    try:
                        r=execute(seed,case,policy,mode,flag)
                    except (AssertionError,ValueError,RuntimeError) as e:
                        r=dict(seed=seed,case=case,policy=policy,mode=mode,enhanced=flag,error=f'{type(e).__name__}: {e}')
                    rows.append(r)
    return rows


def run():
    seeds=[*range(480100,480120),*range(580100,580120),*range(680100,680120)]
    folder=ROOT/'retry_barrier_seed_rows'
    folder.mkdir(exist_ok=True)
    todo=[seed for seed in seeds if not (folder/f'{seed}.json').exists()]
    with ProcessPoolExecutor(max_workers=4) as pool:
        tasks={pool.submit(batch,seed):seed for seed in todo}
        for task in as_completed(tasks):
            seed=tasks[task]
            rows=task.result()
            (folder/f'{seed}.json').write_text(json.dumps(rows,allow_nan=False),encoding='utf8')
            print('finished',seed,'errors',sum(bool(r.get('error')) for r in rows),flush=True)
    all_rows=[r for seed in seeds for r in json.loads((folder/f'{seed}.json').read_text())]
    save('retry_barrier_factorial.json',all_rows)
    for cohort in (4801,5801,6801):
        for policy in (POLICIES if cohort==6801 else ('adaptive',)):
            for flag in (False,True):
                g=[r for r in all_rows if r['seed']//100==cohort and r['policy']==policy and r['mode']=='original' and r['enhanced']==flag and not r.get('error')]
                link=[r for r in g if r['case']=='alternating directional loss']
                print(cohort,policy,flag,[sum(r[k] for r in g) for k in ('crashes','hits','failovers','attempts','false_episodes','completed','exact')],
                      sum(r['attempts'] for r in link),sum(r['leaders'] for r in link),
                      np.mean([r['total_bytes'] for r in g]),np.mean([r['accuracy'] for r in g]),flush=True)


if __name__=='__main__':
    run()
