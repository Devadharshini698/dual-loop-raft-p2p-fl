"""Descriptive statistics. No imputation. Times in seconds."""
import csv,json,statistics as st,math,sys
from pathlib import Path
from itertools import chain

ARMS=['N0','N2','C3','C9','C10']
FAULTS=ARMS[2:]


def write(path,data):
    with path.open('x',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(chain.from_iterable(data))))
        w.writeheader()
        w.writerows(data)


def interval(k,n):
    z=st.NormalDist().inv_cdf(.975)
    d=n+z*z
    c=(k+z*z/2)/d
    h=z*math.sqrt(k*(1-k/n)+z*z/4)/d
    return max(0,c-h),min(1,c+h)


def describe(x):
    if not x:
        return dict(n=0)
    return dict(n=len(x),mean=st.mean(x),median=st.median(x),sd=st.stdev(x) if len(x)>1 else None,
                minimum=min(x),maximum=max(x))


def matched(rows):
    data={(r['seed'],r['arm']):r for r in rows}
    for seed in range(42,47):
        for arm,ref in [('N2','N0')]+[(a,'N2') for a in FAULTS]:
            a,b=data[seed,arm],data[seed,ref]
            ok=a['state']==b['state']=='verified'
            yield dict(seed=seed,contrast=arm+'-'+ref,trial=a['key'],reference=b['key'],
                       difference_s=a['total_s']-b['total_s'] if ok else None,
                       version=a['version'] if a['version']==b['version'] else 'cross-version',
                       availability='paired' if ok else '43-smoke-N2 timeout')


def statistics(rows,pairs):
    data=[]
    for g in ['All','Recovery',*ARMS,'V2.1','B.1',*range(42,47)]:
        group=[r for r in rows if g=='All' or g in (r['arm'],r['version'],r['seed'])
               or (g=='Recovery' and r['arm'] in FAULTS)]
        ok=[r for r in group if r['state']=='verified']
        k,n=len(ok),len(group)
        lo,hi=interval(k,n)
        data.append(dict(group=g,metric='verification',n=n,k=k,rate=k/n,lower95=lo,upper95=hi))
        for field in ('total_s','initial_s','resubmission_s','exit_to_progress_s','restart_to_progress_s'):
            vals=[r[field] for r in ok if r.get(field)!=None]
            if vals:
                data.append(dict(group=g,metric=field,**describe(vals)))
    for contrast in dict.fromkeys(p['contrast'] for p in pairs):
        for version in ('all','V2.1','B.1'):
            vals=[p['difference_s'] for p in pairs if p['contrast']==contrast and
                  p['difference_s']!=None and version in ('all',p['version'])]
            data.append(dict(group=contrast,metric='paired_s_'+version,**describe(vals)))
    return data


def export(out):
    a=json.loads((out/'audit.json').read_text())
    rows=a['trials']
    pairs=list(matched(rows))
    stats=statistics(rows,pairs)
    write(out/'trials.csv',rows)
    write(out/'pairs.csv',pairs)
    write(out/'statistics.csv',stats)
    write(out/'recoveries.csv',[r for r in rows if r['arm'] in FAULTS])
    with (out/'statistics.json').open('x') as f:
        json.dump(dict(statistics=stats,pairs=pairs,interval='Wilson 95%, descriptive only'),f,indent=2)
    from .figures import plot
    plot(out,rows,pairs,stats)


if __name__=='__main__':
    export(Path(sys.argv[1]))
