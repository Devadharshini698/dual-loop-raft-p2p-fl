"""Second held-out factorial study with current-term leader barrier and measured probe bytes."""
import json
from concurrent.futures import ProcessPoolExecutor,as_completed
import numpy as np
from run_incremental_validation import CASES,MODES
from run_raft_fl_independent import POLICIES
from measure_retry_total_traffic import MeterProbe, Prior, Fresh
from run_matched_study import ROOT,save,interval


def execute(seed,case,policy,mode,enhanced,coalesce_limit=None):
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
    result=trial.run()
    result.update(enhanced=enhanced,error=None,
                  alternate_bytes=sum(p.study_bytes for p in trial.probes.values()))
    result['total_bytes']=result['traffic_bytes']+result['alternate_bytes']
    return result


def batch(seed):
    rows=[]
    for case in CASES:
        for policy in (POLICIES if seed>=780100 else ('adaptive',)):
            for mode in (MODES if seed>=780100 else ('original',)):
                for label, flag, limit in (("baseline",False,None),("previous",True,None),("short",True,5)):
                    try:
                        r=execute(seed,case,policy,mode,flag,limit)
                    except (AssertionError,ValueError,RuntimeError) as e:
                        r=dict(seed=seed,case=case,policy=policy,mode=mode,enhanced=flag,error=f'{type(e).__name__}: {e}')
                    r["variant"]=label
                    rows.append(r)
    return rows


def run():
    seeds=range(780100,780120)
    folder=ROOT/'short_coalesce_seeds'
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
    save('short_coalesce_factorial.json',all_rows)
    print('rows',len(all_rows),'errors',sum(bool(r.get('error')) for r in all_rows))

if __name__=='__main__':
    run()
