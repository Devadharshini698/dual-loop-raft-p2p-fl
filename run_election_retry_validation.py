"""Paired retry scheduling study on corrected simulated heartbeat traffic."""
import json
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import numpy as np
from run_incremental_validation import NewTrial,CASES,MODES
from run_raft_fl_independent import POLICIES
from run_matched_study import ROOT,save,interval

def trial(seed,case,policy,mode,staggered):
    t=NewTrial(seed,case,policy,mode,True)
    for node in t.nodes.values():
        node.stop_crashed_heartbeats=True
        node.stagger_retries=staggered
        node.coalesce_heartbeats=staggered
    row=t.run()
    row['staggered']=staggered
    row['case']=case
    return row

def pilot():
    rows=[trial(seed,case,'adaptive','original',stagger)
          for seed in range(480100,480120) for case in CASES for stagger in (False,True)]
    save('election_retry_coalesced_pilot.json',rows)
    summarize(rows)

def summarize(rows):
    for flag in (False,True):
        g=[r for r in rows if r['staggered']==flag]
        link=[r for r in g if r['case']=='alternating directional loss']
        print(flag,len(g),[sum(r[k] for r in g) for k in ('crashes','hits','failovers','attempts','false_episodes','completed','exact')],
              'link votes',sum(r['attempts'] for r in link),'mean traffic',np.mean([r['traffic_bytes'] for r in g]),
              'accuracy',np.mean([r['accuracy'] for r in g]),flush=True)

if __name__=='__main__':
    pilot()
