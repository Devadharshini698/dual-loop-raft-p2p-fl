"""Compare fusion against the existing adaptive schedule on identical traces."""
from run_adaptive_probe_study import trial
from run_partition_study import CASES
from run_matched_study import save

def run():
    for start in (72000,73000):
        rows = []
        for seed in range(start,start+30):
            for case in CASES:
                for fusion in ("adaptive",):
                    rows.append(dict(fusion=fusion, **trial(seed,case,True,fusion)))
        save(f'adaptive_fusion_{start}.json',rows)
        for fusion in ("adaptive",):
            group = [r for r in rows if r['fusion']==fusion]
            print(start,fusion,{k:sum(r[k] for r in group) for k in
                ('messages','episodes','false_ms','misses')},
                'permanent',sum(len(r['delays']) for r in group if r['case'] in
                ('Permanent crash','Crash during partition','Crash + witness outage')),flush=True)

if __name__=='__main__':
    run()
