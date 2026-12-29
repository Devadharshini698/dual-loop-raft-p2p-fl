"""Selected observations from single attempts. Neither playback nor lookup changes simulation state."""
import gzip
import json
from collections import Counter
from datetime import datetime
from functools import lru_cache
from statistics import median

from .records import Archive, require


def pick(events, event, **match):
    found = [e for e in events if e['event'] == event and all(e.get(k) == v for k,v in match.items())]
    require(len(found) == 1)
    return found[0]


def proof(ns, code, logical=2):
    return dict(ns=ns, event=code, logical=logical, source='proofs.json')


def trace(items, failure, origin=None, **meta):
    utc = origin is None
    if utc:
        origin = datetime.fromisoformat(items[0][0]['utc'])
    steps = []
    for e, label in items:
        offset = ((datetime.fromisoformat(e['utc'])-origin).total_seconds()*1000 if utc
                  else (e['ns']-origin)/1e6)
        steps.append(dict(label=label, code=e['event'], ms=round(offset), logical=e['logical'],
                          utc=e.get('utc') if utc else None, source=e.get('source','events.json.gz')))
    require(all(x['ms'] <= y['ms'] for x,y in zip(steps,steps[1:])))
    return dict(events=steps, failure=next(i for i,s in enumerate(steps) if s['code']==failure),
                clock='UTC' if utc else 'monotonic', **meta)


def mr3(events, refusals):
    a = [e for e in events if e['logical'] == 2]
    sub = pick(a, 'CLIENT_SUBMITTED', client='node1')
    delivery = [e for e in a if e.get('token') == sub['token']]
    fail = pick(delivery,'DIRECT_FAILURE',error='ConnectionRefusedError')
    cp = pick(a,'CHECKPOINT_PERSISTED')
    member = dict(client='node1', contribution_id=sub['contribution_id'], digest=sub['digest'])
    row, = [r for r in refusals if r['id']=='M/MR3-N2' and r['logical']=='2']
    mono = (cp['ns']-fail['ns'])/1e6
    require(row['contribution_id']==member['contribution_id'] and mono==float(row['refusal_to_checkpoint_ms']))
    return trace([
        (fail,'Direct connection refused'),
        (pick(delivery,'RELAY_ATTEMPT'),'Relay attempt starts'),
        (pick(delivery,'RELAY_IN'),'Relay receives the update'),
        (pick(delivery,'RELAY_FAILURE',error='TimeoutError'),'Client times out waiting for a reply'),
        (pick(delivery,'FRAME_SENT',route='forwarded',reply=False),'Relay forwards the update'),
        (pick(delivery,'CONTRIBUTION_RECEIVED',route='forwarded'),'Collector receives the update'),
        (pick(delivery,'CONTRIBUTION_COLLECTED',**member),'Payload matches Flower control'),
        (pick(a,'MEMBERSHIP_SELECTED'),'Server selects membership'),
        (pick(a,'RAFT_AUTHORIZATION_CONFIRMED'),'Server confirms Raft authorization'),
        (cp,'Server persists the checkpoint'),
        (pick(a,'RECEIPT_RECONCILED',**member),'Client 1 reconciles its receipt')
    ], 'RELAY_FAILURE', monotonic=mono, baseline='direct refusal', contribution=sub['contribution_id'])


def mr4(events, refusals):
    a = [e for e in events if e['logical']==10]
    reports = [e['metrics'] for e in a if e['event']=='FIT_VIEW']
    views = sorted((m['raft_voter_id'],m['raft_term'],m['raft_leader']) for m in reports)
    arrivals = sorted([e for e in a if e['event']=='CONTRIBUTION_RECEIVED' and e['route']=='direct'],
                      key=lambda e: e['utc'])
    require(len(set(e['client'] for e in arrivals)) == len(arrivals) == len(set(v[0] for v in views)) == 5)
    highest = max(v[1] for v in views)
    agreement = max(Counter(v[2] for v in views if v[1]==highest).values())
    prior = [int(r['logical']) for r in refusals if r['id']=='M/MR4-N2'
             and r['committed']=='True' and r['received_route']=='forwarded']
    require(agreement < 3 and not any(e['event'] in ('MEMBERSHIP_SELECTED','CHECKPOINT_PERSISTED') for e in a))
    items = [(e,'Direct arrival from client '+e['client'][-1]) for e in arrivals]
    items.append((pick(a,'REJECTED',reason='no_consensus',selected=0),'Selection rejected · no consensus'))
    return trace(items,'REJECTED', views=views, highest=highest, agreement=agreement,
                 prior=prior, baseline='first round 10 arrival')


def recovery(t, events, worker):
    arm = worker['arm']
    if arm=='C3':
        submissions = [e for e in events if e['event']=='CLIENT_SUBMITTED' and e['logical']==2
                       and e.get('client')=='node1']
        require(len(submissions)==2 and len({(e['contribution_id'],e['digest']) for e in submissions})==1)
    start = pick(events,'RECOVERY_STARTED')
    end = pick(events,'RECOVERY_COMPLETED')
    cp = pick(events,'CHECKPOINT_PERSISTED',logical=worker['next_round'])
    exit_ns = worker['exit_ns']
    require(start['logical']==worker['restored'] and end['logical']==worker['restored']+1==worker['next_round'])
    require(worker['exit_code']==86 and worker['attempt']==t['attempt'])
    times = [(end['ns']-exit_ns)/1e9, (cp['ns']-exit_ns)/1e9, (end['ns']-start['ns'])/1e9]
    require(times[0]==t['exit_to_progress_s'] and times[2]==t['restart_to_progress_s'])
    titles = {'CRASH_INJECTION_ARMED':'Crash armed · '+arm, 'RECOVERY_STARTED':'Restore validated',
              'MANIFEST_RESTORED':'Staged manifest recovered','RECOVERY_COMPLETED':'Server confirms progress',
              'CHECKPOINT_PERSISTED':'Checkpoint persisted','RAFT_AUTHORIZATION_CONFIRMED':'Authorization confirmed',
              'CONTRIBUTION_RECEIVED':'Forwarded update received','RECEIPT_RECONCILED':'Client 1 reconciles receipt'}
    items = []
    for e in events:
        name, r = e['event'], e['logical']
        if name not in titles or (not name.startswith('RECOVERY_') and r not in (2,worker['next_round'],5)):
            continue
        if r==5 and name!='CHECKPOINT_PERSISTED':
            continue
        if name=='CONTRIBUTION_RECEIVED' and not (arm=='C3' and e.get('client')=='node1' and r==2):
            continue
        if name=='RECEIPT_RECONCILED' and (r!=2 or e.get('client')!='node1'):
            continue
        items.append((e,titles[name]))
        if name=='CRASH_INJECTION_ARMED':
            items.append((proof(exit_ns,'Worker exit 86'),('Client' if arm=='C3' else 'Server')+' exit observed'))
    items.sort(key=lambda item:item[0]['ns'])
    return trace(items,'Worker exit 86',exit_ns,baseline='observed worker exit',times=times,
                 progression=t['progression'], restored=worker['restored'], first=worker['next_round'])


def extended(case, a, p):
    e2 = [e for e in a if e['logical']==2]
    if case=='C12':
        fail = 'Leader exit observed'
        origin = p['replacement']['observed']
        successor = p['elections'][-1]
        require(p['trigger']['phase']=='commit' and p['trigger']['ns']<=origin)
        items = [(proof(p['trigger']['ns'],'commit'),'Leader commits the manifest'),
                 (proof(origin,fail),'Leader exit observed'),
                 (pick(e2,'RAFT_AUTHORIZATION_CONFIRMED'),'Server observes matching commitment'),
                 (pick(e2,'CHECKPOINT_PERSISTED'),'Round 2 checkpoint persists'),
                 (proof(successor['ns'],'election'),'Successor elected in term '+str(successor['term']))]
    elif case=='D10':
        require((p['wire_round'],p['active_round'])==(1,2))
        fail = 'D_CHALLENGE'
        items = [(pick(e2,fail),'Round 1 payload challenged during round 2'),
                 (pick(e2,'D_REJECTED',reason=p['rejection']),'Replay rejected · context mismatch'),
                 (pick(e2,'MEMBERSHIP_SELECTED'),'Current membership selected'),
                 (pick(e2,'CHECKPOINT_PERSISTED'),'Round 2 checkpoint persists')]
    else:
        fail = 'Relay exit 86'
        require(p['exit']['exit']==86)
        items = [(pick(e2,'DIRECT_FAILURE'),'Direct route fails'),(pick(e2,'RELAY_IN'),'Relay receives update'),
                 (pick(e2,'CRASH_INJECTION_ARMED'),'Crash armed at relay ingress'),
                 (proof(p['exit']['ns'],fail),'Relay exits before forwarding'),
                 (pick(e2,'REJECTED',selected=4),'Only four eligible clients · publication blocked')]
    if case!='C4':
        items.append((pick(a,'CHECKPOINT_PERSISTED',logical=5),'Round 5 checkpoint persists'))
    return trace(items,fail,origin if case=='C12' else items[0][0]['ns'],
                 baseline={'C12':'leader exit observation','D10':'replay challenge','C4':'direct failure'}[case])


@lru_cache(maxsize=1)
def histories(compressed):
    return json.loads(gzip.decompress(compressed))


def traces(project):
    archive = Archive(project)
    events = histories(archive.read('data/events.json.gz'))
    proofs = json.loads(archive.read('data/proofs.json'))
    refusals = archive.rows('refusals')
    cases, groups = {}, {}
    for t in archive.trials():
        k = t['id']
        if not (t.get('exit_to_progress_s') is not None or k in ('M/MR3-N2','M/MR4-N2','X/C12','X/C4','X/D10')):
            continue
        a = events[k]
        require(proofs[k]['attempt']==t['attempt'] and all(e['attempt']==t['attempt'] for e in a))
        if k.startswith('R/'):
            worker = proofs[k]['worker']
            cases[k] = recovery(t,a,worker)
            groups.setdefault(worker['arm'],[]).append(cases[k]['times'])
        elif k.startswith('M/'):
            cases[k] = (mr3 if k=='M/MR3-N2' else mr4)(a,refusals)
        else:
            code = t['key']
            cases[k] = extended(code,a,proofs[k]['proof'][code])
    groups['all'] = [value for group in groups.values() for value in group]
    return dict(cases=cases, medians={k:list(map(median,zip(*v))) for k,v in groups.items()}, sources=archive.used)
