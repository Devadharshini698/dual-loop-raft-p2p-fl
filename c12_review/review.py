"""Retrospective MR33-C12.1. Never writes under the trial or changes its status."""
import json
from collections import Counter
import numpy as np
from evidence_v21b.archive import digest, load, need, sha, save, verify_snapshot
from mr31.transport import proof
from mr33 import assess as a, batch as b, models as m
from mr33.prepare import DEV, FORMAL, RESULT, ROOT, STORE, frozen
from . import raft

SOURCE = '46c8370b9331070bf16ed0a58b56d9d173ad69c867e3f1bf4091ad2ddd784175'
TERMINAL = 'bd8dc513a0d61a862f4627afc7feea205f569a7cd895a3364e10ef40ba215020'
OUT = RESULT.parent/'mr33c12'
REVIEW = OUT/'reassessment.json'
DEVROOT = STORE/'development'


def prior(rows):
    need(12 <= len(rows) <= 14 and [r['key'] for r in rows] == DEV[:len(rows)], 'development order')
    b.good(rows[:11])
    c = rows[11]
    need(c['state'] == 'unverified' and c['terminal'] == TERMINAL and c['snapshot'] and c['exit'] == 0,
         'not the original sealed C12')
    b.good(rows[12:])
    return DEV[len(rows):]


def ledger():
    need(frozen() == SOURCE and DEV[-2:] == ['L2', 'lost'], 'frozen inputs')
    need(len(FORMAL) == 28 and not b.ledger(STORE/'formal', FORMAL, None), 'formal activity')
    rows = b.ledger(DEVROOT, DEV, SOURCE)
    prior(rows)
    for row in rows:
        if row['key'] == 'C12':
            continue
        folder = DEVROOT/row['key']
        r = load(folder/'result.json')
        need(sha(folder/'verified.json') == r['report'], 'prior verification changed')
        need(b.assess(folder, r, ROOT/r['raw'], ROOT/'work'/r['run']) == load(folder/'verified.json'),
             'prior gate mismatch '+row['key'])
    return rows


def controls():
    folder = a.p.F/'MR0-N0'
    base = load(folder/'result.json')
    verify_snapshot(folder/'snapshot.zip', base['snapshot'], a.p.ROOT)
    smoke = load(DEVROOT/'smoke/result.json')
    ref = m.reconstruct(a.p.ROOT/'work'/base['run'])
    matched = m.reconstruct(ROOT/'work'/smoke['run'], ref)
    need(len(matched) == 5 and len(ref) >= 5, 'healthy reference')
    return matched, {'MR0-N0': base['run'], 'smoke-N2': smoke['run']}


def verify_round(run, rid, row, stage, manifest, base, seen, reference, leader):
    need(row[:5] == ('healthy', rid, base, leader['term'], leader['node']), 'round continuity')
    members = json.loads(row[6])
    need(stage[:2] == row[:2] and json.loads(stage[3]) == members, 'staged membership drift')
    need([x['signature'] for x in members] == [[row[3], row[4], n] for n in m.CLIENTS], 'voter mismatch')
    expected = [{k: item[k] for k in ('client', 'samples', 'digest', 'contribution_id')} for item in members]
    command = dict(type='flower_round', session='healthy', round=rid, base=base,
                   aggregation='fedavg-v1', contributions=expected)
    slot = digest(raft.canonical(['healthy', rid]))
    inbox = load(run/'inbox'/(slot+'.json'))
    need(all(raft.canonical(x) == raft.canonical(command) for x in
             (inbox, json.loads(stage[2]), manifest, reference['manifest'])), 'manifest conflict')
    arrays, payload = m.weighted(members, rid, base, seen)
    need(digest(payload) == row[5] == reference['checkpoint'], 'checkpoint mismatch')
    need(all(np.array_equal(x, y) for x, y in zip(arrays, reference['arrays'], strict=True)), 'tensor mismatch')
    return dict(manifest=command, checkpoint=row[5], arrays=arrays, members=members,
                aggregate=m.model(arrays), index=leader['index'], term=leader['term']), payload


def reconstruction(run, ev, log, commits, verification, ref):
    rows, stages, latest = m.read_db(run)
    need(len(rows) == len(stages) == len(verification['rounds']) == len(list((run/'inbox').glob('*.json')))
         == 5 and verification['authorized_positions'] == len(log) == 6, 'physical/logical cardinality')
    seen, chain, table = set(), [], []
    base = m.model([np.zeros((6, 3)), np.zeros(3)])
    for rid, (row, stage, report, healthy) in enumerate(zip(rows, stages, verification['rounds'], ref, strict=True), 1):
        positions = [[i, t] for i, (t, v) in enumerate(log) if v['round'] == rid]
        idx = positions[0][0]
        item, payload = verify_round(run, rid, row, stage, log[idx][1], base, seen, healthy, commits[idx])
        chain.append(item)
        fields = dict(round=rid, session='healthy', positions=positions, base=base, clients=m.CLIENTS, examples=450,
                      aggregate=item['aggregate'], manifest_sha256=commits[idx]['manifest_sha256'], journal_sha256=row[5])
        need(all(report[k] == v for k, v in fields.items()), 'native record mismatch')
        table.append(dict(**fields, contributions=item['manifest']['contributions'], healthy_checkpoint=healthy['checkpoint'],
                          max_abs_error=max(float(np.max(abs(x-y))) for x, y in zip(item['arrays'], healthy['arrays']))))
        base = item['aggregate']
    need(len(seen) == 25 and latest == [(5, digest(payload), payload)], 'final checkpoint or identity count')
    a.trajectory(chain, ev, 5)
    a.retained(ev, chain, run)
    return chain, table


def delivery(run, ev, chain):
    server = a.one(ev, 'SERVER_STARTED')
    relay = a.one(ev, 'RELAY_BOOT')
    need(all((e['pid'], e['boot']) == (server['pid'], server['boot']) for e in ev if e['role'] == 'server'),
         'unexpected ServerApp change')
    claims = m.receipts(run, ev, chain)
    need(Counter(claims.values()) == {'committed': 25}, 'receipt coverage')
    for name in ['FIT_VIEW', 'FIT_BEGIN', 'CLIENT_SUBMITTED', 'CONTRIBUTION_RECEIVED', 'CONTRIBUTION_VALIDATED',
                 'DIRECT_ATTEMPT', 'CONTRIBUTION_COLLECTED', 'RECEIPT_RECONCILED', 'EVALUATED']:
        need(len(a.take(ev, name)) == 25, 'event coverage '+name)
    stats = []
    for rid, item in enumerate(chain, 1):
        group = [e for e in ev if e['logical'] == rid]
        a.one(group, 'DISPATCH')
        dup = a.one(group, 'DEDUPLICATED')
        need(dup['duplicates'] == 0 and dup['unique'] == 5, 'duplicate submission')
        for member in item['manifest']['contributions']:
            node = member['client']
            view, = [x for x in a.take(group, 'FIT_VIEW') if x['client'] == node]
            row = load(run/'clients'/node/f'{rid}.json')
            stats.append(proof(group, view, row, member, 'direct', server['pid'], relay['pid'], None, True))
    traffic = a.cost(ev)
    need(all(sum(x[k] for x in stats) == traffic[k] for k in ('frames', 'total_bytes')), 'unmatched traffic')
    return dict(server=server['pid'], reconciled=len(claims), traffic=traffic)


def held_out(ev, arrays):
    weights, bias = arrays
    counts = {}
    for i, node in enumerate(m.CLIENTS):
        obs, = [x for x in a.take(ev, 'EVALUATED', 5) if x['client'] == node]
        rng = np.random.default_rng(np.random.SeedSequence(42, spawn_key=(i, 2)))
        labels = rng.choice(3, 30, p=[.7 if j == i % 3 else .15 for j in range(3)])
        x = 3*np.eye(3, 6)[labels] + rng.normal(0, .55, (30, 6))
        hits = int(((x @ weights+bias).argmax(axis=1) == labels).sum())
        need(obs['ns'] >= a.one(ev, 'CHECKPOINT_PERSISTED', 5)['ns'] and obs['split'] == 'test'
             and obs['count'] == 30 and obs['accuracy'] == hits/30, 'test comparison')
        counts[node] = hits
    return dict(correct=counts, samples=150, accuracy=sum(counts.values())/150)


def audit():
    rows = ledger()
    d = DEVROOT/'C12'
    r = load(d/'result.json')
    run, raw = ROOT/'work'/r['run'], ROOT/r['raw']
    record = load(raw/'record.json')
    need(r['closed'] and r['error'].strip().endswith('ValueError: positions, stages, receipts'), 'failure type')
    procs, attempts = a.processes('C12', record, run, raw, r['exit'])
    need(len(attempts) == 1 and attempts[0]['after'] == 5 and attempts[0]['exit'] == 0, 'progression')
    ev = a.read(d/'events', 'C12', r['attempt'])
    need(not any(a.take(ev, k) for k in ['STATUS_READ_FAILED', 'CRASH_INJECTION_ARMED', 'DIRECT_FAILURE']),
         'unexpected fault or missing status')
    log, safety = raft.verify(d, run, procs, ev)
    reference, names = controls()
    chain, table = reconstruction(run, ev, log, safety['commits'], record['verification'], reference)
    delivery_info = delivery(run, ev, chain)
    return dict(revision='MR33-C12.1', scope='retrospective single-host development only', source=SOURCE,
                original=rows[11], prior=rows[:11], session=r['session'], archive=r['snapshot']['archive'],
                run=r['run'], raw=r['raw'], result_sha256=sha(d/'result.json'), attempts=attempts,
                original_error=r['error'].strip().splitlines()[-1], decision='accepted_on_review',
                references=names, raft=safety, rounds=table, delivery=delivery_info,
                evaluation=held_out(ev, chain[-1]['arrays']), events=dict(Counter(x['event'] for x in ev)),
                timing_ns={k: a.one(ev, k, 2)['ns'] for k in ['RAFT_AUTHORIZATION_CONFIRMED', 'CHECKPOINT_PERSISTED']})


if __name__ == '__main__':
    save(REVIEW, audit())
    print(REVIEW, sha(REVIEW))

