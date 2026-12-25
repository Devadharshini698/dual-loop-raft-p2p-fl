"""Seed-block paired summaries for the incremental replication factorial study."""
import csv
import json
import numpy as np
from run_matched_study import ROOT,interval
from run_incremental_validation import POLICIES,MODES


def compare(rows,policy,mode):
    pairs={}
    for r in rows:
        if r['policy']==policy and r['mode']==mode:
            pairs.setdefault((r['seed'],r['case']),{})[r['incremental']]=r
    valid=[pair for pair in pairs.values() if not pair[False].get('error') and not pair[True].get('error')]
    baseline=[pair[False] for pair in valid]
    incremental=[pair[True] for pair in valid]
    row={'policy':policy,'encoder':mode,'runs':len(baseline),'scheduled_pairs':len(pairs),
         'full_errors':sum(bool(pair[False].get('error')) for pair in pairs.values()),
         'incremental_errors':sum(bool(pair[True].get('error')) for pair in pairs.values())}
    for name,group in [('full',baseline),('incremental',incremental)]:
        for key in ('hits','crashes','failovers','attempts','false_episodes','leaders','completed','exact','alternate_attempts'):
            row[f'{name}_{key}']=sum(r[key] for r in group)
        for key in ('traffic_bytes','raft_bytes','encoder_bytes','accuracy'):
            row[f'{name}_{key}']=float(np.mean([r[key] for r in group]))
        delays=[d for r in group for d in r['failover_delays']]
        row[f'{name}_delay_ms']=float(np.mean(delays)) if delays else None
    row['traffic_savings_pct']=100*(1-row['incremental_traffic_bytes']/row['full_traffic_bytes'])
    row['raft_savings_pct']=100*(1-row['incremental_raft_bytes']/row['full_raft_bytes'])
    row['paired_accuracy_differences']=sum(a['accuracy']!=b['accuracy'] for a,b in zip(baseline,incremental))
    row['paired_failover_differences']=sum(a['failovers']!=b['failovers'] for a,b in zip(baseline,incremental))
    seeds=sorted({r['seed'] for r in baseline})
    for key in ('traffic_bytes','hits','failovers','completed','accuracy'):
        stats=interval([np.mean([b[key]-a[key] for a,b in zip(baseline,incremental) if a['seed']==seed]) for seed in seeds])
        for suffix,value in zip(('delta','ci_low','ci_high'),stats):
            row[f'{key}_{suffix}']=value
    return row


if __name__=='__main__':
    rows=json.loads((ROOT/'incremental_full_factorial.json').read_text())
    summary=[compare(rows,p,m) for p in POLICIES for m in MODES]
    with (ROOT/'incremental_summary.csv').open('w',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    for r in summary:
        if r['encoder']=='original' or r['policy']=='adaptive':
            print(r['policy'],r['encoder'],r['full_failovers'],r['incremental_failovers'],
                  r['full_completed'],r['incremental_completed'],round(r['traffic_savings_pct'],2),
                  r['full_accuracy'],r['incremental_accuracy'])
