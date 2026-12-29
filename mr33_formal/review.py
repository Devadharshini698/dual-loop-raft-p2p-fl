"""Independent, read-only MR33 development review. No simulator or native launcher."""
import re
from collections import Counter
from contextlib import chdir
from evidence_v21b import runner, ledger
from evidence_v21b.archive import load, need, sha, index, validate_index, save
from c12_review import continue_dev as dev
from c12_review.review import SOURCE, DEVROOT, REVIEW, prior
from mr33 import audit, batch as b
from mr33.prepare import ROOT, STORE, HOME, RESULT, DEV, FORMAL, PREREQ, matrix
from .proof import assess

QUAL = '9bbaa0075d2f1af8f7d3fec81aa00a6a607499dbb142c0178ccc9e591cc10657'
AMEND = '01637a630942acb871efc2ba7e434fd4f77022beef1412699f1791a9b41da5d6'
SESSION = 'bda617c2404041bb86669cdabfe66088'
OUT = RESULT.parent/'mr33_formal'
AUDIT = OUT/'development.json'
PIN = OUT/'release.json'
EXTERNAL = {'C10', 'MR2-N2', 'MR3-N2', 'lost'}


def older():
    original = runner.check()
    with chdir(runner.EV):
        later = ledger.records(ledger.NEW, original['remaining'])
        need(not ledger.pending(original['remaining'], later), 'historical continuation incomplete')
    rows = original['records']+later
    old = load(RESULT.parent/'closure_v21c/audit.json')
    need([r['key'] for r in rows] == ledger.KEYS and len(rows) == 25 and
         sha(ledger.NEW/rows[-1]['key']/'terminal.json') == old['terminal'], '25-slot inventory')
    for r, t in zip(rows, old['trials'], strict=True):
        need(all(r[f] == t[f] for f in ('key', 'state', 'attempt', 'run')), 'historical evidence drift')
        need(r['state'] == ('timeout' if r['key'] == '43-smoke-N2' else 'verified'), 'old outcome')
        if r['case'] == 'C10':
            need(t['rounds'] == 5 and t['client_acks'] == 25, 'C10 control')
    return dict(states=dict(Counter(x['state'] for x in rows)), terminal=old['terminal'],
                timeout='43-smoke-N2', C10=[x['key'] for x in rows if x['case'] == 'C10'])


def historical():
    previous = older()
    controls = {}
    slots = audit.history()
    for (d, r, _), info in zip(slots, load(RESULT/'audit.json')['trials'], strict=True):
        need(r['key'] == info['key'] and r['state'] == info['original_state'] and r['attempt'] == info['attempt']
             and sha(d/'terminal.json') == info['terminal'] and r['snapshot']['archive'] == info['seal'], 'MR link')
        controls[r['key']] = dict(outcome=info['assessment'], rounds=info['completed'], terminal=info['terminal'])
    need(len(controls) == 17 and controls['MR2-N2']['rounds'] == controls['MR3-N2']['rounds'] == 10
         and controls['MR4-N2']['rounds'] == 9, 'MR prerequisites')
    return dict(previous25=previous, previous17=controls)


def gate_logs(session, supplemental):
    path = STORE/'logs'/f'{session}-gate.json'
    original = load(path)
    need(original['counts'] == [93, 568, 568] and original['source'] == SOURCE, 'original tests')
    validate_index(ROOT, original['files'])
    expected = {'focused': 93, 'standard': 568, 'strict': 568}
    if supplemental:
        g = STORE/'logs'/f'{session}-c12-gate.json'
        extra = load(g)
        need(extra['action'] == 'development' and extra['review'] == AMEND and extra['allowed'] == DEV[-2:],
             'development continuation gate')
        validate_index(ROOT, extra['files'])
        need(extra['files'][path.relative_to(ROOT).as_posix()] == sha(path), 'session file')
        expected.update({'c12-standard': 32, 'c12-strict': 32})
    summaries = {}
    for stage, count in expected.items():
        file = STORE/'logs'/f'{session}-{stage}.txt'
        hashes = extra['files'] if stage.startswith('c12-') else original['files']
        need(hashes[file.relative_to(ROOT).as_posix()] == sha(file), 'gate file')
        data = file.read_bytes()
        text = data.decode('utf-16' if data.startswith(b'\xff\xfe') else 'utf-8-sig')
        lines = re.findall(r'^\d+ passed in [^\r\n]+', text, re.M)
        need(len(lines) == 1 and lines[0].startswith(f'{count} passed in ') and text.strip().endswith('exit 0'),
             'regression '+stage)
        summaries[stage] = lines[0]
    return summaries


def qualification(review):
    need(review == QUAL == sha(dev.QUALIFIED), 'review SHA mismatch')
    dev.identity(AMEND)
    rows = b.ledger(DEVROOT, DEV, SOURCE)
    need(not prior(rows) and len({r['attempt'] for r in rows}) == 14, 'incomplete qualification')
    need(len({load(DEVROOT/r['key']/'result.json')['run'] for r in rows}) == 14, 'shared run')
    sessions = {}
    for k in DEV[-2:]:
        sid = load(DEVROOT/k/'result.json')['session']
        need(sid == SESSION, 'unknown continuation')
        sessions[k] = sha(STORE/'logs'/f'{sid}-c12-gate.json')
    need(load(dev.QUALIFIED) == dict(original=rows, reassessment=sha(REVIEW), amendment=AMEND,
         development_sessions=sessions, source=SOURCE, formal_authorized=False), 'qualification content')
    ids = {load(DEVROOT/x/'result.json')['session'] for x in DEV}
    return rows, {sid: gate_logs(sid, sid == SESSION) for sid in sorted(ids)}


def control(row):
    k = row['key']
    d = DEVROOT/k
    r = load(d/'result.json')
    report = assess(d, r, ROOT/r['raw'], ROOT/'work'/r['run'])
    if k == 'C12':
        prior_review = load(REVIEW)
        need(prior_review['original'] == row and prior_review['result_sha256'] == sha(d/'result.json')
             and report['evidence'] == prior_review['raft'] and prior_review['decision'] == 'accepted_on_review'
             and report['checkpoints'] == [x['journal_sha256'] for x in prior_review['rounds']]
             and prior_review['delivery']['reconciled'] == report['acknowledgements']['committed'], 'C12 review')
    else:
        need(sha(d/'verified.json') == r['report'] and report['liveness'] == r['state'], 'development state')
        original = load(d/'verified.json')
        need(all(report[name] == val for name, val in original.items()), 'historical mismatch '+k)
    details = {name: value for name, value in report.items() if name != 'evidence'}
    if k == 'D3':
        details['parallel'] = report['evidence']
    return dict(original=row, native=r['run'], seal=r['snapshot']['archive'], files=len(r['snapshot']['files']),
                evidence=details)


def plan():
    schedule = matrix()
    need(len(FORMAL) == len(set(FORMAL)) == 28 and [s['key'] for s in schedule] == FORMAL, 'plan')
    need([s['key'] for s in schedule if 'D7' in s['also']] == ['C14'] and 'D7' not in FORMAL, 'shared arm')
    available = set(EXTERNAL)
    for key in FORMAL:
        b.dependencies(key, available)
        available.add(key)
    return schedule


def inspect(review):
    rows, regression = qualification(review)
    return dict(version='MR33-F1', qualification=review, source=SOURCE, amendment=AMEND,
                regression=regression, development=[control(row) for row in rows],
                historical=historical(), formal=plan(), external=sorted(EXTERNAL))


def release():
    paths = [*HOME.glob('mr33_formal/*.py'), HOME/'run_mr33_formal.ps1', AUDIT,
             RESULT.parent/'closure_v21c/audit.json', *HOME.glob('evidence_v21b/*.py'),
             *HOME.glob('mr31/*.py'), *HOME.glob('mr32/*.py'), *HOME.glob('mr3a/*.py')]
    return dict(version='MR33-F1', qualification=QUAL, amendment=AMEND, files=index(paths, HOME))


def identity(review, revision):
    need(review == QUAL == sha(dev.QUALIFIED), 'wrong development review')
    need(revision == sha(PIN) and release() == load(PIN), 'formal verifier drift')
    dev.identity(AMEND)

