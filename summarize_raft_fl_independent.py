from experiment_artifacts import run_directory, study_metadata, sidecar
from pathlib import Path
import sys
"""Summarize per-seed end-to-end Raft and Flower checkpoint results."""
import json
import numpy as np
from run_matched_study import interval
from run_raft_fl_independent import POLICIES,CASES


def summarize(rows):
    for policy in POLICIES:
        group=[r for r in rows if r['policy']==policy and r['mode']=='original']
        print(policy,dict((k,sum(r[k] for r in group)) for k in
            ('crashes','hits','failovers','attempts','leaders','false_episodes','completed','exact')),
            'delay',np.mean([v for r in group for v in r['failover_delays']]),
            'final round ms',np.mean([r['round_finished']['3']-650 for r in group if '3' in r['round_finished']]),
            'bytes',np.mean([r['traffic_bytes'] for r in group]))
    for case in CASES:
        group=[r for r in rows if r['policy']=='adaptive' and r['mode']=='original' and r['case']==case]
        print(case,dict((k,sum(r[k] for r in group)) for k in
              ('crashes','hits','failovers','attempts','leaders','false_episodes','completed','exact')))
    modes={m:[r for r in rows if r['policy']=='adaptive' and r['mode']==m] for m in ('original','lossless','int16')}
    for m,g in modes.items():
        print(m,dict((k,sum(r[k] for r in g)) for k in ('hits','crashes','failovers','completed','exact','alternate_attempts')),
              'accuracy',np.mean([r['accuracy'] for r in g]),'bytes',np.mean([r['traffic_bytes'] for r in g]),
              'encoder',np.mean([r['encoder_bytes'] for r in g]))
        if m!='original':
            base=modes['original']
            print('paired seed-cluster bytes difference interval',interval([
                sum(b['traffic_bytes']-a['traffic_bytes'] for a,b in zip(base,g) if a['seed']==seed)
                for seed in sorted({r['seed'] for r in base})]))
            print('different final accuracy',sum(a['accuracy']!=b['accuracy'] for a,b in zip(base,g)))


if __name__=='__main__':
    ROOT = Path(sys.argv[1]) if len(sys.argv)>1 else Path('results/legacy/pre-integrity/matched')
    summarize(json.loads((ROOT/'raft_fl_independent.json').read_text()))
