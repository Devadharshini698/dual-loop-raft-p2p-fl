"""Public, integrity-checked projections of the archived 11.8B ledgers."""
import csv
import io
import gzip
import json
from collections import Counter, defaultdict

from fastapi import HTTPException

from .overview import COMMIT, EXPORT, PIN, _read, load_overview

FIELDS = """id cohort seed mode original_state assessed completed target full physical_manifests
members acknowledged pending compared_rounds max_abs_error checkpoint_sha256 frame_bytes
duplicate_logical_observed unauthorized_observed reference""".split()


class Archive:
    def __init__(self, project):
        self.root = project / EXPORT
        manifest = _read(self.root, 'SHA256SUMS', PIN)
        self.hashes = {p: h for h, p in (line.split('  ', 1) for line in manifest.splitlines())}
        self.used = []

    def read(self, name):
        self.used.append(name)
        return _read(self.root, name, self.hashes[name], binary=name.endswith('.gz'))

    def rows(self, name):
        return list(csv.DictReader(io.StringIO(self.read('data/' + name + '.csv'))))

    def trials(self):
        return json.loads(self.read('FINAL_RESULTS.json'))['trials']


def require(ok):
    if not ok:
        raise HTTPException(409, 'Inconsistent retained records in the 11.8B export')


def group(rows):
    out = defaultdict(list)
    for row in rows:
        out[row['id']].append(row)
    return out


def check_members(t, members, receipts):
    def key(r):
        return r['logical'], r['client'], r['contribution_id']
    applied = {key(r) for r in members if r['state'] == 'applied'}
    require(len(applied) == t['members'] == 5*t['completed'])
    require(len({k[:2] for k in applied}) == len(applied))
    if t['mode'] == 'N0':
        require(not receipts and t['acknowledged'] is None and t['pending'] is None)
        return
    matched = {key(r) for r in receipts if r['state'] == 'committed'}
    pending = {key(r) for r in receipts if r['state'] == 'pending'}
    require(applied == matched and len(matched) == t['acknowledged'])
    require(len(pending) == t['pending'] and not pending.intersection(matched))
    require(len(receipts) == len(matched) + len(pending))
    require(pending == {key(r) for r in members if r['state'] == 'pending'})


def check_prefix(prefix, rounds, members):
    applied = {(int(m['logical']),m['client']):(m['contribution_id'],m['payload_sha256'],int(m['samples']))
               for m in members if m['state']=='applied'}
    require(len(prefix)==sum(len(r['index_term'].split('|')) for r in rounds))
    seen = set()
    for r in rounds:
        logical = int(r['logical'])
        first = None
        for position in r['index_term'].split('|'):
            index, term = map(int,position.split('@'))
            require(index not in seen and 0<=index<len(prefix))
            seen.add(index)
            actual, manifest = prefix[index]
            require(actual==term and manifest['round']==logical and manifest['base']==r['base'])
            require(first is None or first==manifest)
            first = manifest
            require(len({c['client'] for c in manifest['contributions']})==len(manifest['contributions'])==5)
            for c in manifest['contributions']:
                require(applied[logical,c['client']]==(c['contribution_id'],c['digest'],c['samples']))


def check_rounds(t, rounds):
    require([int(r['logical']) for r in rounds] == list(range(1, t['completed']+1)))
    require(bool(t['full']) == (t['completed'] == t['target']))
    require(sum(len(r['index_term'].split('|')) for r in rounds) == t['physical_manifests'])
    require((rounds[-1]['checkpoint_sha256'] if rounds else None) == t['checkpoint_sha256'])
    return [dict(id=t['id'], logical=int(r['logical']), positions=r['index_term'].split('|'))
            for r in rounds if '|' in r['index_term']]


def leadership(archive, rounds):
    result = []
    for item in archive.rows('leadership'):
        r = rounds[item['id']][int(item['target'])-1]
        origin = int(item['observed_ns'])
        delay = (int(r['checkpoint_ns'])-origin)/1e6
        require(delay == float(item['target_checkpoint_ms']))
        result.append(dict(id=item['id'], trigger=item['trigger'], terms=item['terms'],
                           leaders=item['leaders'], target=int(item['target']),
                           election=float(item['election_ms']) if item['election_ms'] else None,
                           checkpoint=delay, authorization=(int(r['auth_ns'])-origin)/1e6))
    return result


def records(project):
    archive = Archive(project)
    overview = load_overview(project)
    trials = archive.trials()
    prefix = json.loads(gzip.decompress(archive.read('data/prefix.json.gz')))
    rounds = group(archive.rows('rounds'))
    members = group(archive.rows('members'))
    receipts = group(archive.rows('receipts'))
    frames = Counter()
    for row in archive.rows('frames'):
        frames[row['id']] += int(row['size'])
    ids = {t['id'] for t in trials}
    require(set(rounds) | set(members) | set(receipts) | set(frames) <= ids)
    repeated = []
    for t in trials:
        k = t['id']
        check_members(t, members[k], receipts[k])
        check_prefix(prefix[k], rounds[k], members[k])
        repeated.extend(check_rounds(t, rounds[k]))
        if t['frame_bytes'] is not None:
            require(k in frames and t['frame_bytes'] == frames[k])
    totals = overview['totals']
    totals['ordinary'] = sum(t['members'] for t in trials if t['mode'] == 'N0')
    totals['eligible'] = totals['members'] - totals['ordinary']
    totals['current'] = sum(t['checkpoint_sha256'] is not None for t in trials)
    labels = {r['key']:r['boundary'] for r in csv.DictReader(io.StringIO(
        archive.read('tables/05_extended_controls.csv')))}
    return dict(trials=[{field:t[field] for field in FIELDS} for t in trials], totals=totals,
                repeated=repeated, leadership=leadership(archive, rounds), labels=labels,
                commit=COMMIT, sources=archive.used)
