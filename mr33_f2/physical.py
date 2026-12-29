"""Verify inherited commands for non-intervention cases using retained native state."""
from c12_review.raft import canonical, lines
from c12_review import review
from evidence_v21b.archive import digest, load, need
from mr33 import models as m, assess as a
from mr33.boundaries import take, one


def group(log, rounds):
    """Never discard a physical entry. Only adjacent, identical, higher-term copies."""
    groups = []
    previous = 0
    for index, (term, value) in enumerate(log):
        need(type(term) is int and term >= previous and term > 0, 'term order')
        need(isinstance(value, dict) and value.get('type') == 'flower_round' and
             value.get('session') == 'healthy' and type(value.get('round')) is int, 'unexplained command')
        if value['round'] == len(groups)+1:
            groups.append([])
        else:
            need(groups and value['round'] == len(groups) and term > previous, 'invalid repeated position')
            need(canonical(value) == canonical(log[index-1][1]), 'conflicting repeated manifest')
        groups[-1].append([index, term])
        previous = term
    need(len(groups) == rounds, 'missing logical round')
    return groups


def full_log(states):
    need(set(states) == set(m.CLIENTS), 'missing durable peer')
    log = states['node1']['log']
    for state in states.values():
        need(log and not state.get('snapshot') and state['commit_index'] == len(log)-1
             and canonical(state['log']) == canonical(log), 'prefix mismatch or uncommitted position')
        need(state['current_term'] >= log[-1][0], 'durable term regression')
    return log


def status_history(run, states, log):
    hashes = ['0'*64]
    for item in log:
        hashes.append(digest(bytes.fromhex(hashes[-1])+canonical(item)))
    leaders, samples, timeouts = {}, {}, []
    for node in m.CLIENTS:
        events = lines(run/'runs/demo'/f'{node}.jsonl')
        samples[node] = []
        for e in events:
            need(e['node_id'] == node, 'peer mismatch')
            if e['event'] == 'leader_elected':
                need(e['term'] not in leaders, 'competing leaders')
                leaders[e['term']] = dict(node=node, utc=e['utc'])
            if e['event'] == 'election_timeout':
                timeouts.append(dict(node=node, term_before=e['term'], utc=e['utc']))
            if e['event'] == 'status':
                ci, n = e['commit_index'], e['log_length']
                need(e['checksum_algorithm'] == 'sha256-chain-v1' and -1 <= ci < n <= len(log)
                     and e['committed_checksum'] == hashes[ci+1] and e['log_checksum'] == hashes[n],
                     'inconsistent sampled prefix')
                samples[node].append(e)
        for key in ('term', 'commit_index'):
            values = [e[key] for e in samples[node]]
            need(values and values == sorted(values) and values[-1] <= states[node][
                'current_term' if key == 'term' else 'commit_index'], 'status regression')
    return leaders, samples, hashes, sorted(timeouts, key=lambda e: e['utc'])


def corroborate(log, groups, leaders, samples, hashes):
    history = []
    for rid, copies in enumerate(groups, 1):
        for j, (i, term) in enumerate(copies):
            need(term in leaders, 'missing election')
            leader = leaders[term]['node']
            need(any(x['term'] == term and x['role'] == 'LEADER' and x['leader_id'] == leader
                     for x in samples[leader]), 'missing leader sample')
            row = dict(index=i, term=term, leader=leader, round=rid, prefix=hashes[i+1],
                       manifest=digest(canonical(log[i][1])), type='flower_round', copy=bool(j))
            if j:
                prior = [n for n, events in samples.items() if any(e['log_length'] == i and
                         e['commit_index'] == copies[0][0]-1 and e['term'] <= term for e in events)]
                need(leader in prior and len(prior) >= 3, 'no corroborated inherited prefix')
                final = [n for n, events in samples.items() if any(e['commit_index'] >= i for e in events)]
                need(leader in final and len(final) >= 3, 'insufficient observed convergence')
                row.update(inherited_by=prior, committed_by=final)
            history.append(row)
    return history


def reconstruction(run, events, log, groups, native, reference):
    rows, stages, latest = m.read_db(run)
    need(len(rows) == len(stages) == len(groups) == len(native['rounds']) == 5, 'logical count')
    need(native['authorized_positions'] == len(log) == sum(map(len, groups)), 'physical count')
    need(len(list((run/'inbox').glob('*.json'))) == 5, 'pending manifest count')
    chain, seen = [], set()
    for rid, (row, stage, positions, recorded) in enumerate(zip(rows, stages, groups, native['rounds'], strict=True), 1):
        idx, term = positions[0]
        base = reference[0]['manifest']['base'] if rid == 1 else chain[-1]['aggregate']
        training = take(events, 'FIT_VIEW', rid)[0]['metrics']
        origin = dict(index=idx, term=training['raft_term'], node=training['raft_leader'])
        item, payload = review.verify_round(run, rid, row, stage, log[idx][1], base, seen, reference[rid-1], origin)
        item['term'] = term  # training view and first durable authorization can have different terms
        expected = dict(positions=positions, session='healthy', round=rid, clients=m.CLIENTS, examples=450,
                        base=base, aggregate=item['aggregate'], journal_sha256=item['checkpoint'],
                        manifest_sha256=digest(canonical(item['manifest'])))
        need(all(recorded[k] == x for k, x in expected.items()), 'native trajectory disagreement')
        need(all(canonical(log[i][1]) == canonical(item['manifest']) and log[i][0] == t
                 for i, t in positions), 'physical authorization mismatch')
        item['max_abs_error'] = max(float(abs(x-y).max()) for x, y in zip(
            item['arrays'], reference[rid-1]['arrays'], strict=True))
        chain.append(item)
    need(len(seen) == 25 and latest == [(5, digest(payload), payload)]
         and native['final']['checkpoint_sha256'] == digest(payload), 'checkpoint or membership count')
    a.retained(events, chain, run)
    a.trajectory(chain, events, 5)
    return chain


def review_log(run, events, record):
    states = {n: load(run/'state'/f'{n}.json') for n in m.CLIENTS}
    log = full_log(states)
    groups = group(log, 5)
    leaders, samples, hashes, timeouts = status_history(run, states, log)
    positions = corroborate(log, groups, leaders, samples, hashes)
    healthy = load(review.DEVROOT/'smoke/result.json')
    reference = m.reconstruct(review.ROOT/'work'/healthy['run'])
    chain = reconstruction(run, events, log, groups, record['verification'], reference)
    for x in positions:
        item = chain[x['round']-1]
        x.update(checkpoint=item['checkpoint'], applications=int(not x['copy']),
                 contributors=[u['client'] for u in item['members']])
    meta = dict(positions=positions, elections=[dict(term=t, **leaders[t]) for t in sorted(leaders)],
                timeouts=timeouts, samples={n: len(events) for n, events in samples.items()},
                votes={n: x['voted_for'] for n, x in states.items()}, final_commit=len(log)-1,
                direct_quorum_probe=False)
    return chain, meta
