"""MR33-C12.1 retrospective verifier for the sealed development case only."""
import json
from evidence_v21b.archive import digest, load, need
from mr33.models import CLIENTS
from mr33.boundaries import one


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def lines(path):
    return [json.loads(s) for s in path.read_text(encoding='utf8').splitlines()]


def positions(states):
    """Allow exactly one current-term copy at index 2. Account for the entire log."""
    need(set(states) == set(CLIENTS), 'peer coverage')
    log = states['node1']['log']
    need(len(log) == 6, 'physical positions')
    for s in states.values():
        need(not s.get('snapshot') and s['commit_index'] == 5 and canonical(s['log']) == canonical(log),
             'prefix disagreement or uncommitted suffix')
        need(s['current_term'] == log[-1][0], 'final term')
    first, second = log[1][0], log[2][0]
    need(0 < first < second and [t for t, _ in log] == [first]*2 + [second]*4, 'term order')
    need(all(isinstance(v, dict) and v.get('type') == 'flower_round' for _, v in log), 'unexplained entry')
    need([v['round'] for _, v in log] == [1, 2, 2, 3, 4, 5], 'unexpected round position')
    need(canonical(log[1][1]) == canonical(log[2][1]), 'contradictory authorization')
    return log


def majority(names, leader):
    need(leader in names and 3 <= len(names) == len(set(names)) and set(names) <= set(CLIENTS),
         'distinct in-cluster majority required')


def trace(log, rows, death, fix):
    need(len(rows) == 20 and rows == sorted(rows, key=lambda e: e['ns']), 'peer trace order/count')
    old, new = rows[0], rows[7]
    need(old['node'] != new['node'] and old['pid'] != new['pid'], 'independent successor')
    need(death == rows[6] and death['phase'] == 'commit' and death['round'] == 2, 'wrong crash marker')
    need(death['ns'] <= fix['observed'] < new['ns'] < fix['restart'], 'replacement timing')
    commits = []
    for leader, start, stop, inherited in [(old, 0, 7, -1), (new, 7, 20, 0)]:
        need(leader['phase'] == 'election' and leader['commit'] == inherited, 'election state')
        majority(leader['voters'], leader['node'])
        for j in range(start+1, stop, 3):
            before, append, commit = rows[j:j+3]
            i = len(commits)
            term, manifest = log[i]
            need(term == leader['term'], 'leader term')
            for e, phase, index in [(before, 'before', i-1), (append, 'append', i), (commit, 'commit', i)]:
                need(all(e[k] == leader[k] for k in ('node', 'pid', 'boot', 'term')), 'leader provenance')
                need(e['phase'] == phase and e['index'] == index and e['round'] == manifest['round']
                     and canonical(e['manifest']) == canonical(manifest), 'proposal mismatch')
            need(before['commit'] == append['commit'] == inherited and commit['commit'] == i, 'commit edge')
            majority(commit['acks'], leader['node'])
            commits.append({k: v for k, v in commit.items() if k != 'manifest'})
            commits[-1]['manifest_sha256'] = digest(canonical(manifest))
            inherited = i
    return [old, new], commits


def restart(d, fix, procs, starts, leaders):
    victim, = fix['stopped']
    restored, = fix['new_pids']
    old, new = leaders
    node = old['node']
    need(victim['node'] == node and victim['exit'] == 86, 'wrong victim')
    need(any(p['name'] == node and p['pid'] == victim['pid'] and p['exit_code'] == 86 for p in procs),
         'original launcher termination')
    need(any(p['name'] == node+'-restored' and p['pid'] == restored for p in procs), 'restart launcher')
    for leader in leaders:
        need(starts[leader['node']][0]['pid'] == leader['pid'] and leader['boot'] == 1, 'leader process')
    reboot = starts[node][1]
    need(reboot['boot_id'] == 2 and reboot['pid'] != old['pid'], 'worker restart')
    owned = lines(d/'ownership.jsonl')
    before = {victim['pid'], old['pid']}
    after = {restored, reboot['pid'], new['pid']}
    need(owned[-1]['exit'] == 0 and not owned[-1]['owned'], 'cleanup')
    last = max(i for i, row in enumerate(owned) if before <= set(row['owned']))
    first = next(row for row in owned[last+1:] if after <= set(row['owned']) and before.isdisjoint(row['owned']))
    return dict(restarted_worker=reboot['pid'], last_old=owned[last]['at'], first_replacement=first['at'])


def observations(d, run, states, leaders, procs, fix):
    starts, timeouts, lag = {}, [], {}
    for node in CLIENTS:
        events = lines(run/'runs/demo'/f'{node}.jsonl')
        need(all(e['node_id'] == node for e in events), 'foreign status')
        starts[node] = [e for e in events if e['event'] == 'node_started']
        need([s['boot_id'] for s in starts[node]] == list(range(1, states[node]['boot_id']+1)), 'boot sequence')
        samples = [e for e in events if e['event'] == 'status']
        for field in ['term', 'commit_index']:
            seq = [e[field] for e in samples]
            need(seq and seq == sorted(seq), 'observed regression '+field)
        for e in events:
            if e['event'] == 'election_timeout':
                timeouts.append(dict(node=node, term_before=e['term'], utc=e['utc']))
        lag[node] = [e['utc'] for e in samples if e['log_length'] == 2 and e['commit_index'] == 0]
    worker = restart(d, fix, procs, starts, leaders)
    return dict(worker=worker, timeouts=sorted(timeouts, key=lambda e: e['utc']), inherited_before_commit=lag)


def verify(d, run, procs, ev):
    states = {node: load(run/'state'/f'{node}.json') for node in CLIENTS}
    log = positions(states)
    rows = []
    for path in run.glob('peer-*.jsonl'):
        group = lines(path)
        need(all(path.stem == 'peer-'+e['node'] for e in group), 'wrong peer file')
        for field in ('term', 'ns'):
            seq = [e[field] for e in group]
            need(seq == sorted(seq), 'peer event regression')
        rows.extend(group)
    fix = load(run/'replacement.json')
    leaders, commits = trace(log, sorted(rows, key=lambda e: e['ns']), load(run/'leader-death.json'), fix)
    evidence = observations(d, run, states, leaders, procs, fix)
    for c in commits:
        if c['index'] != 2:
            need(c['ns'] <= one(ev, 'RAFT_AUTHORIZATION_CONFIRMED', c['round'])['ns'], 'premature authority')
    info = {k: {key: v for key, v in s.items() if key != 'log'} for k, s in states.items()}
    return log, dict(elections=leaders, commits=commits, replacement=fix, final=info, **evidence)
