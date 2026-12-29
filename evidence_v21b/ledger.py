"""Create-only start and terminal ledger segments. No previous slot is rewritten."""
from collections import Counter
from .archive import EV, KEYS, OUT, load, need, save, sha, utc, validate_index, verify_snapshot

NEW=EV/'results/revision11/11_8b/continuation_v21b'
DIAG=NEW/'diagnostics'


def reference(seed, mode, rows):
    row=next((r for r in rows if r['key']==f'{seed}-smoke-{mode}'),None)
    if row and row['state']=='verified' and row['seed']==seed and row['mode']==mode:
        return row['key']
    return None


def pending(plan, records):
    need(len(records)<=len(plan),'excess attempts')
    for p,r in zip(plan,records):
        need(all(r[k]==v for k,v in p.items()),'duplicate, reordered or changed slot')
        need(r['state']=='verified' and not any(r.get(k) for k in
             ('duplicate_application','integrity_violation','divergence','error','safety_violation')),
             'review required '+p['key'])
    return plan[len(records):]


def verify_terminal(directory,r):
    verify_snapshot(directory/'snapshot.zip',r['snapshot'],EV)
    v=directory/'verification.json'
    need(sha(v)==r['verification_sha256'],'verification drift')
    validate_index(EV,load(v)['raw_hashes'])


def records(root,plan,strict=True):
    result=[]
    previous=sha(OUT/'amendment.json')
    for slot in plan:
        d=root/slot['key']
        reservation=root/(slot['key']+'.reservation.json')
        if not d.exists() and not reservation.exists():
            continue
        if strict:
            need(load(reservation)['previous']==previous,'missing or inconsistent reservation')
        if not (d/'terminal.json').exists():
            result.append(dict(slot,state='interrupted' if strict else 'unsealed_or_active'))
            continue
        r=load(d/'result.json')
        if strict:
            need(load(d/'terminal.json')==dict(result=sha(d/'result.json'),previous=previous),
                 'broken ledger link')
            need(load(d/'started.json')['attempt']==r['attempt'] and r['previous']==previous
                 and r['amendment']==sha(OUT/'amendment.json'),'attempt mismatch')
            if r['state']!='verified' and 'snapshot' in r:
                verify_snapshot(d/'snapshot.zip',r['snapshot'],EV)
            if r['state']=='verified':
                verify_terminal(d,r)
        previous=sha(d/'terminal.json')
        result.append(r)
    return result


def summary(rows):
    counts=Counter(r['state'] for r in rows)
    crashes=[r for r in rows if r['case']!='smoke']
    pairs={}
    for r in crashes:
        ref=reference(r['seed'],'N2',rows)
        pairs[r['key']]=dict(n0=reference(r['seed'],'N0',rows),healthy_n2=ref,
             delta_total_s=(r['total_s']-next(x['total_s'] for x in rows if x['key']==ref))
             if ref and r['state']=='verified' else None)
    return dict(planned=len(KEYS),attempted=len(rows),unstarted=len(KEYS)-len(rows),
                states=counts,verified=counts['verified'],timeouts=counts['timeout'],
                infrastructure_including_original_timeout=1+counts['infrastructure_failure'],
                safe_rejections=counts['safe_rejection'],confirmed_incorrect_applications=[
                    r['key'] for r in rows if r.get('duplicate_application') is True],
                recovery_failures_confirmed=sum(r['state']=='recovery_failure' for r in crashes),
                recovery_verified=sum(r['state']=='verified' for r in crashes),
                recovery_not_verified=[r['key'] for r in crashes if r['state']!='verified'],
                unavailable_final=[r['key'] for r in rows if r['state']!='verified'],
                pairs=pairs,results=[{k:r.get(k) for k in ('key','state','total_s','initial_s','resubmission_s')}
                                    for r in rows])


def finish(d,row):
    save(d/'result.json',row)
    save(d/'terminal.json',dict(result=sha(d/'result.json'),previous=row['previous']))
    print(utc(),row['key'],row['state'],flush=True)
