"""Summarize sampled Windows process and socket counters over a native training interval."""
import json
from pathlib import Path
import sys


def summarize(root, interval='interval.json'):
    start,end=json.loads((root/interval).read_text())
    total=dict(cpu=0,tcp=0,udp=0)
    samples=[]
    for path in (root/'profile').glob('*.jsonl'):
        rows=[json.loads(line) for line in path.read_text().splitlines()]
        before=[r for r in rows if r['ts']<start]
        inside=[r for r in rows if start<=r['ts']<=end]
        if not inside:
            continue
        for field in total:
            total[field]+=inside[-1][field]-(before[-1][field] if before else 0)
        samples.append(inside)
    rss=[]
    for tick in range(int((end-start)*4)):
        t=start+tick/4
        values=[next((r['rss'] for r in reversed(rows) if r['ts']<=t),0)
                for rows in samples if rows[0]['ts']<=t<=rows[-1]['ts']]
        rss.append(sum(values))
    return dict(wall_s=end-start,processes=len(samples),peak_sampled_rss=max(rss),
                checkpoint_bytes=(root/('resume.db' if interval.startswith('interrupted') else 'healthy.db')).stat().st_size,
                raft_bytes=sum(p.stat().st_size for p in (root/'state').glob('node*.json')),
                **total)


if __name__=='__main__':
    report={k:summarize(Path(v)) for k,v in zip(('local','manifest'),sys.argv[1:],strict=True)}
    from experiment_artifacts import run_directory, provenance, sidecar
    path = run_directory("summaries") / "native_profile.json"
    path.write_text(json.dumps(report,indent=2), encoding="utf8")
    sidecar(path, provenance("native_profile", 42, {"inputs":sys.argv[1:]},
                "Retained local process logs", "Recomputed profile and recovery data from input directories"))
    print(path)
    print(report)
