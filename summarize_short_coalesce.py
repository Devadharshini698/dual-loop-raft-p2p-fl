"""Summarize all policy, encoder and coalescing configurations."""
import csv
import json
from statistics import mean
from run_matched_study import ROOT
from run_incremental_validation import POLICIES,MODES,CASES


def summarize(rows):
    output = []
    for policy in POLICIES:
        for encoder in MODES:
            for variant in ('baseline','previous','short'):
                group = [r for r in rows if (r['policy'],r['mode'],r['variant'])==(policy,encoder,variant)]
                valid = [r for r in group if not r.get('error')]
                loss = [r for r in valid if r['case']==CASES[2]]
                row = dict(policy=policy,encoder=encoder,variant=variant,runs=len(group),errors=len(group)-len(valid))
                for k in ('crashes','hits','failovers','attempts','false_episodes','completed','exact'):
                    row[k] = sum(r[k] for r in valid)
                row.update(loss_elections=sum(r['attempts'] for r in loss),
                           loss_handovers=sum(r['leaders'] for r in loss),
                           bytes=mean(r['total_bytes'] for r in valid),
                           accuracy=mean(r['accuracy'] for r in valid))
                output.append(row)
    return output


if __name__=='__main__':
    rows = json.loads((ROOT/'short_coalesce_factorial.json').read_text())
    summary = summarize(rows)
    with (ROOT/'short_coalesce_summary.csv').open('w',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    for r in summary:
        if r['encoder']=='original' or r['policy']=='adaptive':
            print(r)
