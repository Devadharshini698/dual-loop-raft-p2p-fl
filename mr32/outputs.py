"""Create-only result tables and SVG panels for one ledger at a time."""
import csv, time, statistics
from html import escape
from mr3a.plan import save,load


def table(path,rows,default):
    with path.open('x',newline='',encoding='utf8') as f:
        keys=list(dict.fromkeys([*default,*(k for r in rows for k in r)]))
        w=csv.DictWriter(f,fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def communication(items):
    adapter=[i for i in items if i['route']!='native']
    fields=['direct_bytes','relay_in_bytes','relay_out_bytes','ack_bytes','control_bytes',
            'total_bytes','replay_bytes','frames']
    counts={name:sum(i[name] for i in adapter) if adapter else None for name in fields}
    counts['original_tensor_bytes']=sum(i['payload_bytes'] for i in items if not i['replay'])
    counts['direct_attempts']=len(adapter) if adapter else None
    counts['direct_failures']=sum(i['DIRECT_FAILURE'] is not None for i in adapter) if adapter else None
    counts['forwarded']=sum(i['route']=='forwarded' and i['committed'] for i in adapter) if adapter else None
    deliveries=[(i['submission'],i['logical'],i['token']) for i in adapter if i['route'] in ('direct','forwarded')]
    counts['duplicate_deliveries']=len(deliveries)-len(set(deliveries)) if adapter else None
    counts['replayed_fits']=sum(i['replay'] for i in adapter) if adapter else None
    return counts


def aggregate(r,report):
    row=dict(key=r['key'],state=r['state'],original_state=r.get('original_state',r['state']),attempt=r.get('attempt'),elapsed_s=r.get('total_s'))
    if not report or r['state'] not in ('completed','safe_noncompletion','unexpected_safe_noncompletion'):
        return row
    n=report['completed']
    items=report['items']
    c=communication(items)
    total=c['total_bytes']
    recovered=[x for x in items if x['route']=='forwarded' and x['committed']]
    delays=[i['renewed_ms'] for i in items if 'renewed_ms' in i]
    return dict(**row,**c,completed=n,included=sum(x['committed'] for x in items),
                acknowledgements=sum(s['receipt_matches'] for s in report['journals']) if total!=None else None,
                first_incomplete=report['first_incomplete'],safety=report['safety'],
                outside_submissions_s=r['total_s']-sum(a['seconds'] for a in report['attempts']),
                final_accuracy=report['final_accuracy'],initial_s=report['attempts'][0]['seconds'],
                resubmission_s=report['attempts'][1]['seconds'] if len(report['attempts'])>1 else None,
                bytes_per_round=total/n if total!=None and n else None,
                bytes_per_forwarded=statistics.mean(i['total_bytes'] for i in recovered) if recovered else None,
                renewed_ms=statistics.median(delays) if delays else None,
                max_error=max(report['trajectory']['final'].get('absolute_errors',[]),default=None))


def chart(folder,rows,field,title):
    values=[r[field] for r in rows if r.get(field)!=None]
    peak=max([1,*values])
    body=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="{160+35*len(rows)}">',
          '<rect width="100%" height="100%" fill="white"/>','<g font-family="Arial,sans-serif" fill="#112c47">',
          f'<text x="22" y="36" font-size="24" font-weight="bold">{escape(title)}</text>',
          f'<text x="22" y="68">Observed {len(values)}/{len(rows)} slots · NA = unavailable or inapplicable · one seed</text>']
    for j,r in enumerate(rows):
        y=110+j*35
        v=r.get(field)
        value='NA' if v is None else f'{v:,.2f}'
        color='#08776a' if r['state']=='completed' else '#b35e17'
        body.extend([f'<text x="22" y="{y}">{r["key"]}</text>',
                     f'<text x="138" y="{y}">{r["state"]}</text>',
                     f'<rect x="363" y="{y-13}" width="{(v or 0)/peak*490}" height="13" fill="{color}"/>',
                     f'<text x="875" y="{y}">{value}</text>'])
    with (folder/(field+'.svg')).open('x',encoding='utf8') as f:
        f.write('\n'.join(body+['</g></svg>']))


def comparisons(rows):
    lookup={r['key']:r for r in rows}
    for i in range(1,9):
        a,b=[lookup.get(f'MR{i}-N{x}',{}) for x in (1,2)]
        ok=all(x.get('safety') for x in (a,b))
        row=dict(case=f'MR{i}',N1=a.get('state'),N2=b.get('state'),seed=42,
                 paired=bool(ok),same_completed_count=a['completed']==b['completed'] if ok else None,
                 exact_common_rounds=min(a['completed'],b['completed']) if ok else None,
                 N1_direct_failures=a.get('direct_failures'),N2_direct_failures=b.get('direct_failures'),
                 N2_authorized_forwards=b.get('forwarded'),N1_renewed_ms=a.get('renewed_ms'),
                 N2_renewed_ms=b.get('renewed_ms'))
        for field in ('total_bytes','completed','elapsed_s','included'):
            row['N2_minus_N1_'+field]=b[field]-a[field] if ok else None
        yield row


def details(out,reports,trials):
    from mr3a.plan import matrix
    plans={p['key']:p for p in matrix()}
    save(out/'trajectory.json',{k:v['trajectory'] for k,v in reports.items()})
    save(out/'observed_schedule.json',{x['key']:dict(planned=plans[x['key']]['schedule'],
         state=x['state'],observed=reports.get(x['key'],{}).get('observed_schedule')) for x in trials})
    save(out/'safety.json',{x['key']:dict(state=x['state'],prefix=x.get('completed'),
         verdict=x.get('safety'),memberships=x.get('included'),reconciled=x.get('acknowledgements'),
         authorized=reports.get(x['key'],{}).get('trajectory',{}).get('authorized_positions'),
         clients=reports.get(x['key'],{}).get('journals')) for x in trials})


def summarize(folder,keys,entries):
    out=folder/('summary-'+str(time.time_ns()))
    out.mkdir()
    trials=[aggregate(r,v) for r,v in entries]+[dict(key=k,state='unstarted') for k in keys[len(entries):]]
    table(out/'trials.csv',trials,['key','state'])
    reports={r['key']:v for r,v in entries if v and r['state'] in ('completed','safe_noncompletion','unexpected_safe_noncompletion')}
    items=[dict(key=k,**x) for k,v in reports.items() for x in v['items']]
    table(out/'contributions.csv',items,['key','submission','logical','client','digest'])
    rounds=[]
    for k,v in reports.items():
        for x in v['rounds']:
            group=[i for i in v['items'] if (i['logical'],i['submission'])==(x['logical'],x['submission'])]
            rounds.append(dict(key=k,**x,**communication(group)))
    table(out/'rounds.csv',rounds,['key','submission','logical'])
    table(out/'communication.csv',[{k:v for k,v in x.items() if k not in
          ('blocked','missing','dispatch_ns','selection_ns','checkpoint_ns','authorized_ns')} for x in rounds],
          ['key','submission','logical','total_bytes'])
    table(out/'timing.csv',[{k:v for k,v in x.items() if k.isupper() or k.endswith(('_ms','_ns')) or
          k in ('key','submission','logical','client')} for x in items],['key','logical','client'])
    table(out/'paired.csv',list(comparisons(trials)) if folder.name=='formal' else [],['case','N1','N2'])
    details(out,reports,trials)
    save(out/'summary.json',dict(scope=folder.name,seed=42,planned=len(keys),attempted=len(entries),
         completed=sum(r['state']=='completed' for r in trials),
         unexpected_safe_stops=sum(r['state']=='unexpected_safe_noncompletion' for r in trials),trials=trials))
    for field,label in [('completed','Durable checkpoints / 10'),('total_bytes','Application TCP frame bytes'),
                        ('included','Committed contribution memberships / 50'),
                        ('renewed_ms','Median refusal to first renewed checkpoint (ms)')]:
        chart(out,trials,field,label)
    print(out,flush=True)
