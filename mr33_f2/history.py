"""Freeze a separate adjudication. The F1 records and snapshots stay byte-for-byte original."""
from mr33_formal import batch as first, review as prior
from mr33.prepare import HOME, FORMAL, ROOT, STORE, RESULT
from evidence_v21b.archive import sha, index, load, need, save, validate_index
from .verify import assess

QUAL = prior.QUAL
F1 = '58f2ba77da11ab329b68e632a518a366d1e71a7307fa1991d87d9f73d6cc18b5'
SUMMARY = STORE/'formal-summary-61c67fb87b9440f18e7c68e2ade370f6.json'
SUMMARY_HASH = 'ed187c4d0ab7edac39e77cf50774e4f7f6627f7beba385e0885bdbf4f3f540ac'
END = '81a5e8467cc8dec874e8192af4d1ce9297e548c0193973c7b926c75041597e4e'
OUT = RESULT.parent/'mr33_f2'
RECORD = OUT/'reassessment.json'
PIN = OUT/'release.json'
TAIL = ['D11', 'D12', 'C14', 'L1', 'C11', 'C12', 'L2', 'L3', 'CF3', 'CF5', 'CF6']


def fixed():
    prior.identity(QUAL, F1)
    need(sha(SUMMARY) == SUMMARY_HASH and sha(first.FOLDER/'D10/terminal.json') == END, 'F1 changed')
    s = load(SUMMARY)
    need(s['review'] == QUAL and s['revision'] == F1 and s['frozen'] == prior.SOURCE, 'F1 source')
    need(s['development_review'] == load(prior.AUDIT), 'development drift')
    need(s['reserved'] == len(s['formal']) == 17 and s['unstarted'] == FORMAL[17:] == TAIL, 'inventory')
    need([x['slot']['key'] for x in s['formal']] == FORMAL[:17], 'F1 order')
    need(sha(prior.dev.QUALIFIED) == QUAL, 'qualification')
    return s


def prefix(s, rows):
    need(rows == [item['slot'] for item in s['formal']], 'sealed formal prefix mismatch')
    first.b.good(rows[:-1])
    last = rows[-1]
    need(last['key'] == 'D10' and last['state'] == 'unverified' and last['terminal'] == END
         and last['snapshot'] and last['exit'] == 0, 'wrong D10 attempt')
    need(len({x['attempt'] for x in rows}) == 17, 'duplicate trial identity')


def reassess():
    s = fixed()
    rows = first.b.ledger(first.FOLDER, FORMAL, F1)
    prefix(s, rows)
    checks, gates = [], {}
    for row, old in zip(rows, s['formal'], strict=True):
        d = first.FOLDER/row['key']
        r = load(d/'result.json')
        gate = STORE/'logs'/f"{r['session']}-formal-gate.json"
        need(sha(gate) == r['formal_gate'] and r['revision'] == load(gate)['revision'] == F1, 'session drift')
        if r['session'] not in gates:
            validate_index(ROOT, load(gate)['files'])
            gates[r['session']] = sha(gate)
        proof = assess(d, r, ROOT/r['raw'], ROOT/'work'/r['run'])
        if row['key'] != 'D10':
            need(sha(d/'verified.json') == r['report'] and old['report'] == load(d/'verified.json') == proof
                 and proof['liveness'] == r['state'], 'historical recheck failed '+row['key'])
        else:
            need('report' not in r and old['report'] is None and old['error'] == r['error'] and
                 'ValueError: positions, stages, receipts' in r['error'], 'wrong D10 failure')
        checks.append(dict(key=row['key'], attempt=r['attempt'], terminal=row['terminal'], original=r['state'],
                           reviewed=proof['liveness'], files=len(r['snapshot']['files']), seal=r['snapshot']['archive']))
    return dict(version='MR33-F2', scope='retrospective D10 and prospective suffix', original_summary=SUMMARY_HASH,
                qualification=QUAL, initial_release=F1, trials=checks, gates=gates, remaining=TAIL,
                D10=dict(classification='A', original_result=sha(first.FOLDER/'D10/result.json'), raw=r['raw'],
                         run=r['run'], original_state=r['state'], terminal=END, proof=proof))


def release():
    return dict(version='MR33-F2', qualification=QUAL, original_release=F1, last_original=END,
                original_summary=SUMMARY_HASH, suffix=TAIL, runtime=prior.SOURCE,
                files=index([*HOME.glob('mr33_f2/*.py'), HOME/'run_mr33_f2.ps1', RECORD], HOME))


def identity(review, revision):
    need(review == QUAL and sha(PIN) == revision and release() == load(PIN), 'wrong F2 release or review')
    original = fixed()
    need(len(list(first.FOLDER.glob('*.reserved.json'))) == 17, 'additional F1 slot')
    return original


if __name__ == '__main__':
    save(RECORD, reassess())
    print(sha(RECORD))

