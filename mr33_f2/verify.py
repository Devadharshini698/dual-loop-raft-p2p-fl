"""MR33-F2. Separate wire round, active round and physical Raft indices."""
from collections import Counter
from c12_review import review
from c12_review.raft import canonical
from evidence_v21b.archive import digest, need, load
from mr31.transport import check_frames, frames, frame, validate_view
from mr33 import assess as a, models as m
from mr33.boundaries import take, one, target
from mr33_formal import proof as old
from mr33_formal.batch import b
from .physical import review_log

STALE = ('D10', 'D11', 'D12')


def negative_frame(k, ev, body):
    wire_round = 1 if k == 'D10' else 2
    metrics = body['metrics']
    need(metrics['receipt_round'] == wire_round and metrics['node_id'] == 'node1', 'wire context')
    trial, refused, closed = [one(ev, name, 2) for name in ('D_CHALLENGE', 'D_REJECTED', 'D_CLOSED')]
    token = digest(canonical(body))
    need(trial['case'] == closed['case'] == k and trial['token'] == refused['token'] == closed['token'] == token
         and refused['reason'] == 'context mismatch', 'wrong rejection or token')
    sender = target(ev, 'CLIENT_SUBMITTED')
    dispatch = one(ev, 'DISPATCH', 2)
    selected = one(ev, 'MEMBERSHIP_SELECTED', 2)
    need(sender['boot'] == trial['boot'] == closed['boot'] and sender['seq'] < trial['seq'] < closed['seq']
         and sender['pid'] == trial['pid'] == closed['pid'], 'sender lifetime')
    need(dispatch['boot'] == refused['boot'] == selected['boot'] and
         dispatch['seq'] < refused['seq'] < selected['seq'] and
         trial['ns'] <= refused['ns'] <= closed['ns'], 'wrong receiver window')
    sent = [e for e in take(ev, 'FRAME_SENT') if e['boot'] == trial['boot']
            and trial['seq'] < e['seq'] < closed['seq']]
    msg = dict(route='direct', token=token, body=body)
    check_frames(sent, [('direct', False, msg, sender['pid'])])
    need(sent[0]['logical'] == wire_round and sent[0]['token'] == token, 'wrong encoded round')
    return msg, dict(case=k, wire_round=wire_round, active_round=2, sender=trial['pid'], receiver=refused['pid'],
                     frame_sha=digest(frame(msg)), size=len(frame(msg)), token=token, route='direct',
                     rejection=refused['reason'], sent=sent[0]['utc'], rejected=refused['utc'])


def receipts(ev, chain):
    """Every accepted model input must have its own receipt for this exact round and base."""
    wire = []
    server = one(ev, 'SERVER_STARTED')
    for rid, item in enumerate(chain, 1):
        for member in item['manifest']['contributions']:
            node = member['client']
            def by_node(name):
                return one([e for e in ev if e.get('client') == node], name, rid)
            fit, sub, got, ack = map(by_node, ('FIT_VIEW', 'CLIENT_SUBMITTED', 'CONTRIBUTION_COLLECTED',
                                               'RECEIPT_RECONCILED'))
            validate_view(fit, rid, item['manifest']['base'], member)
            need(ack['ns'] >= one(ev, 'CHECKPOINT_PERSISTED', rid)['ns'] and
                 sub['boot'] == fit['boot'] and got['boot'] == server['boot'], 'receipt timing or origin')
            for event in (sub, got, ack):
                need(event['base'] == item['manifest']['base'] and
                     all(event[k] == v for k, v in member.items()), 'receipt or membership reused')
            row = item['members'][m.CLIENTS.index(node)]
            body = dict(version=1, metrics=fit['metrics'], count=row['samples'], tensors=row['tensors'])
            token = digest(canonical(body))
            need(token == sub['token'] == got['token'] and got['route'] == 'direct', 'wrong accepted payload')
            for name in ('CONTRIBUTION_RECEIVED', 'CONTRIBUTION_VALIDATED'):
                event = by_node(name)
                need(event['token'] == token and event['boot'] == got['boot'] and event['route'] == 'direct'
                     and event['seq'] < got['seq'], 'wrong authority input')
            wire.extend(frames('direct', body, token, member, sub['pid'], server['pid'], None, ack['pid'], rid))
    return wire


def replay(k, run, ev, chain):
    body = old.replay_body(k, run, ev)
    msg, evidence = negative_frame(k, ev, body)
    original = target(ev, 'CLIENT_SUBMITTED', 1 if k == 'D10' else 2)
    current = target(ev, 'CLIENT_SUBMITTED', 2)
    need(current['token'] != msg['token'], 'challenge matches live submission')
    if k == 'D10':
        need(canonical(load(run/'prior-body.json')) == canonical(body) and original['token'] == msg['token'],
             'not original retained wire body')
        need(original['contribution_id'] != current['contribution_id'] and original['base'] != current['base'],
             'round context reused')
        need(target(ev, 'RECEIPT_RECONCILED', 1)['ns'] <= one(ev, 'DISPATCH', 2)['ns'], 'original ack missing')
    for name in ('FIT_BEGIN', 'FIT_VIEW', 'CLIENT_SUBMITTED', 'CONTRIBUTION_RECEIVED', 'CONTRIBUTION_VALIDATED',
                 'CONTRIBUTION_COLLECTED', 'RECEIPT_RECONCILED'):
        need(len(take(ev, name)) == 25, 'unexpected event count '+name)
    for rid in range(1, 6):
        dedup = one(ev, 'DEDUPLICATED', rid)
        need(dedup['unique'] == 5 and dedup['duplicates'] == 0, 'unexpected selection')
    expected = receipts(ev, chain)
    expected.append(('direct', False, msg, evidence['sender']))
    check_frames(take(ev, 'FRAME_SENT'), expected)
    fields = ('client', 'logical', 'base', 'contribution_id', 'samples', 'digest', 'token', 'pid')
    evidence.update(original={k:original[k] for k in fields}, current={k:current[k] for k in fields},
                    confirmed_frames=len(expected), new_receipt_for_challenge=False)
    return evidence


def validate_args(rec, k):
    args = rec['args']
    for flag, value in [('peer-seed','42'), ('application-seed','42'), ('study-rounds','5'),
                        ('delivery-mode','N2'), ('study-case',k), ('recovery-policy','standard')]:
        name = '--'+flag
        need(args.count(name)==1 and args[args.index(name)+1]==value, 'configuration drift '+name)


def extended(d, r, raw, run):
    k = r['key']
    need(k in (*STALE, 'C14', 'CF5'), 'separate leadership proof required')
    b.b.cleanup(d, r['exit'])
    rec = load(raw/'record.json')
    validate_args(rec, k)
    procs, attempts = a.processes(k, rec, run, raw, r['exit'])
    need(r['closed'] and r['exit'] == 0 and attempts[-1]['after'] == 5, 'incomplete trajectory')
    events = a.read(d/'events', k, r['attempt'])
    need(not take(events, 'STATUS_READ_FAILED'), 'unavailable native state')
    chain, meta = review_log(run, events, rec)
    states = Counter(m.receipts(run, events, chain).values())
    need(states == {'committed':25}, 'receipt coverage')
    boundary = a.verify(k, events, d, run, raw, rec, chain, procs)
    final = one(events, 'CHECKPOINT_PERSISTED', 5)
    window = [x for x in events if x['ns'] >= final['ns']]
    metric = review.held_out(window, chain[-1]['arrays'])
    report = dict(key=k, attempt=r['attempt'], attempts=attempts, committed=5, unique=25,
                  acknowledgements=states, evidence=boundary, checkpoint=chain[-1]['checkpoint'],
                  communication=a.cost(events), events=dict(Counter(x['event'] for x in events)),
                  accuracy=metric['accuracy'], training_complete=True, safety='verified observed prefix',
                  liveness='completed', physical=len(meta['positions']), job_empty=True,
                  nonfinal_test_callbacks=len(take(events,'EVALUATED',5))-5,
                  checkpoints=[x['checkpoint'] for x in chain], rule='MR33-F2 physical and logical proof')
    report['proof'] = {k:replay(k,run,events,chain)} if k in STALE else old.extra(k,run,events,report)
    report.update(raft=meta, evaluation=metric, rounds=[dict(round=i, aggregate=x['aggregate'],
                  checkpoint=x['checkpoint'], manifest=x['manifest'], max_abs_error=x['max_abs_error'])
                  for i,x in enumerate(chain,1)])
    return report


def assess(d, r, raw, run):
    """Preserve F1's stronger case-specific voter and intervention proofs."""
    k = r['key']
    if k == 'D10':
        return extended(d, r, raw, run)
    if k in ('D11', 'D12', 'C14', 'CF5') and len(m.states(run)) > 5:
        return extended(d, r, raw, run)
    report = old.assess(d, r, raw, run)
    if k in ('D11', 'D12'):
        events = a.read(d/'events', k, r['attempt'])
        report['proof'][k] = replay(k, run, events, m.reconstruct(run))
        report['rule'] = 'MR33-F1 plus F2 wire proof'
    return report
