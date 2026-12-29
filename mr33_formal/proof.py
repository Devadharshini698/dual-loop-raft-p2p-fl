"""MR33-F1. Verify one native attempt using only its files and the pinned healthy control."""
import base64
from collections import Counter
from c12_review import raft, review
from evidence_v21b.archive import digest, need, load
from mr31.transport import frame
from mr33 import assess as a, models as m
from mr33.boundaries import one, take, target
from mr33.prepare import ROOT, GROUP


def copy_case(d, r, raw, run, events, record, reference):
    """Only C12 with a proven second physical commitment, never arbitrary deduplication."""
    need(r['key'] == 'C12' and r['exit'] == 0, 'wrong scope')
    procs, attempts = a.processes('C12', record, run, raw, r['exit'])
    need(len(attempts) == 1 and attempts[0]['after'] == 5 and attempts[0]['exit'] == 0, 'progression')
    need(not any(take(events, k) for k in ['STATUS_READ_FAILED', 'CRASH_INJECTION_ARMED', 'DIRECT_FAILURE']),
         'unexpected fault or missing status')
    log, safety = raft.verify(d, run, procs, events)
    chain, table = review.reconstruction(run, events, log, safety['commits'], record['verification'], reference)
    delivery = review.delivery(run, events, chain)
    need(len(table) == 5 and delivery['reconciled'] == 25, 'incomplete duplicate audit')
    return chain, dict(key='C12', attempt=r['attempt'], attempts=attempts, committed=5, unique=25,
                       acknowledgements={'committed': 25}, evidence=safety, checkpoint=chain[-1]['checkpoint'],
                       communication=delivery['traffic'], events=dict(Counter(e['event'] for e in events)),
                       accuracy=review.held_out(events, chain[-1]['arrays'])['accuracy'],
                       training_complete=True, safety='verified observed prefix', liveness='completed')


def replay_body(k, run, events):
    rid = 1 if k == 'D10' else 2
    view = target(events, 'FIT_VIEW', rid)
    client = load(run/'clients/node1'/f'{rid}.json')
    body = dict(version=1, metrics=dict(view['metrics']), count=client['samples'], tensors=list(client['tensors']))
    need(digest(raft.canonical(body)) == target(events, 'CLIENT_SUBMITTED', rid)['token'], 'original token')
    if k == 'D9':
        tensor = bytearray(base64.b64decode(body['tensors'][0], validate=True))
        tensor[-8] ^= 1
        body['tensors'][0] = base64.b64encode(tensor).decode()
    if k == 'D11':
        body['metrics']['receipt_session'] = 'previous'
    if k == 'D12':
        body['metrics']['receipt_base'] = '0'*64
    return body


def challenge(k, run, events):
    body = replay_body(k, run, events)
    token = digest(raft.canonical(body))
    trial = one(events, 'D_CHALLENGE', 2)
    refused = one(events, 'D_REJECTED', 2)
    closed = one(events, 'D_CLOSED', 2)
    need(trial['case'] == k and trial['token'] == refused['token'] == closed['token'] == token,
         'challenge identity')
    frames = [e for e in take(events, 'FRAME_SENT', 2) if e['token'] == token and e['boot'] == trial['boot']
              and trial['seq'] < e['seq'] < closed['seq'] and not e['reply']]
    wire = frame(dict(route='direct', body=body, token=token))
    need(len(frames) == 1 and frames[0]['frame_sha'] == digest(wire) and frames[0]['size'] == len(wire),
         'challenge frame')
    detail = dict(token=token, reason=refused['reason'], receiver=refused['pid'], frame_sha=digest(wire))
    if k == 'C14':
        restore = one(events, 'RECOVERY_STARTED', 2)
        start = one(events, 'DISPATCH', 3)
        stream = [restore, trial, refused, closed, start]
        need(all(e['boot'] == restore['boot'] and e['pid'] == restore['pid'] for e in stream)
             and all(x['seq'] < y['seq'] for x, y in zip(stream, stream[1:])), 'D7 replacement boundary')
        need(restore['boot'] != one(events, 'CHECKPOINT_PERSISTED', 2)['boot']
             and len(take(events, 'DISPATCH', 2)) == 1, 'C14 re-execution')
        detail['replacement_sequences'] = [x['seq'] for x in stream]
    return detail


def leadership(k, run, report, events):
    e = report['evidence']
    fix = e['replacement']
    commits = e.get('commits') or [x for x in e['peer_events'] if x['phase'] == 'commit']
    for row in [*e['elections'], *commits]:
        raft.majority(row.get('voters', row.get('acks')), row['node'])
    result = dict(elections=e['elections'], replacement=fix,
                  commits=[{k: x[k] for k in ['node', 'index', 'term', 'acks', 'ns']} for x in commits])
    if k in ('L2', 'CF6'):
        rid = 2 if k == 'L2' else 4
        minority, = [x for x in e['peer_events'] if x['phase'] == 'minority']
        victims = {x['node'] for x in fix['stopped']}
        need(len(victims) == len(set(fix['new_pids'])) == 3 and victims <= set(m.CLIENTS), 'victim set')
        need(set(minority['acks']) == set(m.CLIENTS)-victims and minority['node'] in minority['acks'],
             'wrong minority')
        commit, = [x for x in commits if x['index'] == minority['index']]
        need(one(events, 'QUORUM_REQUEST', rid)['ns'] <= fix['observed'] <=
             one(events, 'MINORITY_RELEASE', rid)['ns'] <= minority['ns'] <= fix['restart'] <= commit['ns']
             <= one(events, 'RAFT_AUTHORIZATION_CONFIRMED', rid)['ns'], 'minority timing')
        result['minority'] = {key: minority[key] for key in ('index', 'commit', 'acks', 'ns')}
    else:
        death = load(run/'leader-death.json')
        need(death['ns'] <= fix['observed'] <= fix['restart'], 'leader exit observation')
        result['trigger'] = {key: death[key] for key in ('node', 'phase', 'term', 'index', 'pid', 'ns')}
        if k == 'C12':
            need(death['index'] == death['commit'] == one(events, 'RAFT_AUTHORIZATION_CONFIRMED', 2)['index'],
                 'wrong C12 authorization')
            result['checkpoint_ns'] = one(events, 'CHECKPOINT_PERSISTED', 2)['ns']
    return result


def extra(k, run, ev, report):
    evidence = {}
    if take(ev, 'CRASH_INJECTION_ARMED'):
        trigger = one(ev, 'CRASH_INJECTION_ARMED', 2)
        exit_row = report['evidence']['observed_exit']
        need(trigger['ns'] <= exit_row['ns'], 'exit precedes injection')
        evidence[k] = dict(worker=trigger['pid'], exit=exit_row, armed=trigger['ns'])
        if k in ('C4', 'C5'):
            need(one(ev, 'RELAY_BOOT')['boot'] == trigger['boot'], 'relay worker identity')
        if k in ('C6', 'C7', 'C8', 'C14'):
            restored = one(ev, 'RECOVERY_STARTED')
            need(exit_row['ns'] <= restored['ns'], 'overlapping server recovery')
            evidence[k]['replacement'] = restored['pid']
    if k in ('D4', 'D5', 'D6', 'D9', 'D10', 'D11', 'D12', 'CF5', 'C14'):
        evidence['D7' if k == 'C14' else k] = challenge(k, run, ev)
    if k in ('lost', 'CF5'):
        missing = one(ev, 'DURABLE_REPLY_DROPPED', 2)
        ack = target(ev, 'RECEIPT_RECONCILED')
        frames = [x for x in take(ev, 'FRAME_SENT', 2) if x['token'] == missing['identity'] and x['route'] == 'receipt']
        need(sum(x['reply'] for x in frames) == 1 and sum(not x['reply'] for x in frames) >= 2
             and one(ev, 'CHECKPOINT_PERSISTED', 2)['ns'] <= missing['ns'], 'receipt loss proof')
        evidence['loss'] = dict(drop=missing['ns'], eof=one(ev, 'RECEIPT_EOF', 2)['ns'], ack=ack['ns'])
    if k in GROUP:
        evidence[k] = leadership(k, run, report, ev)
    return evidence


def assess(d, r, raw, run):
    from mr33.batch import b
    b.cleanup(d, r['exit'])
    k = r['key']
    record = load(raw/'record.json')
    args = record['args']
    for option, value in [('peer-seed', '42'), ('application-seed', '42'), ('recovery-policy', 'standard'),
                          ('study-rounds', '5'), ('delivery-mode', 'N2'), ('study-case', k)]:
        flag = '--'+option
        need(args.count(flag) == 1 and args[args.index(flag)+1] == value, 'configuration '+flag)
    ev = a.read(d/'events', k, r['attempt'])
    states = [load(run/'state'/f'{node}.json') for node in m.CLIENTS]
    need(all(len(s['log']) == s['commit_index']+1 and s['log'] == states[0]['log'] for s in states),
         'unexplained log suffix')
    ref = m.reconstruct(ROOT/'work'/load(review.DEVROOT/'smoke/result.json')['run'])
    physical = len(states[0]['log'])
    if k == 'C12' and physical == 6:
        chain, report = copy_case(d, r, raw, run, ev, record, ref)
        rule = 'MR33-C12.1 physical proof / F1 prospective binding'
    else:
        report = a.assess(d, r, raw, run)
        chain = m.reconstruct(run, ref)
        need(physical == len(chain), 'unexplained position')
        rule = 'MR33 original'
    need(r['closed'] and len(chain) == (1 if k == 'C4' else 5), 'incorrect durable count')
    checks = take(ev, 'EVALUATED', 5)
    report['nonfinal_test_callbacks'] = len(checks)
    if k != 'C4':
        final = one(ev, 'CHECKPOINT_PERSISTED', 5)
        window = [e for e in ev if e['ns'] >= final['ns']]
        need(review.held_out(window, chain[-1]['arrays'])['accuracy'] == report['accuracy'], 'evaluation disagreement')
        report['nonfinal_test_callbacks'] -= 5
    else:
        need(report['acknowledgements'] == {'committed': 5, 'pending': 5} and report['accuracy'] is None, 'C4 journals')
    supplement = extra(k, run, ev, report)
    report.update(rule=rule, physical=physical, checkpoints=[x['checkpoint'] for x in chain],
                  job_empty=True, proof=supplement)
    return report
