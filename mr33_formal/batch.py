"""MR33-F1. Single-writer, create-only formal continuation. No development command."""
import argparse
import os
import re
import subprocess
import sys
import time
import traceback
import uuid
from evidence_v21b.archive import utc, need, load, save, sha, index, validate_index
from mr33 import batch as b
from mr33.prepare import FORMAL, STORE, ROOT, HOME
from .review import AUDIT, SOURCE, EXTERNAL, dev, inspect, identity
from .proof import assess

FOLDER = STORE/'formal'
TEST = 'mr33_formal/test_formal.py'


def fresh_checks(session, review, revision):
    need(re.fullmatch('[a-f0-9]{32}', session) and __debug__, 'fresh verification session required')
    files = dev.supplement(session)
    for profile, args in [('standard', []), ('strict', ['-c', 'pytest_118b.ini'])]:
        path = STORE/'logs'/f'{session}-formal-{profile}.txt'
        cmd = [sys.executable, '-B', '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '--tb=short', *args, TEST]
        with path.open('xb') as stream:
            stream.write((subprocess.list2cmdline(cmd)+'\n').encode())
            stream.flush()
            code = subprocess.run(cmd, cwd=HOME, stdout=stream, stderr=subprocess.STDOUT).returncode
            stream.write(f'\nexit {code}\n'.encode())
        text = path.read_text(errors='replace')
        print(text, flush=True)
        need(code == 0 and re.findall(r'^(\d+) passed in ', text, re.M) == ['34'], 'formal tests')
        files.update(index([path], ROOT))
    identity(review, revision)
    path = STORE/'logs'/f'{session}-formal-gate.json'
    save(path, dict(review=review, revision=revision, files=files, at=utc()))
    return sha(path)


def prior(revision, full):
    rows = b.ledger(FOLDER, FORMAL, revision, full)
    need({p.name for p in FOLDER.glob('*') if p.is_dir()} <= {r['key'] for r in rows}, 'unknown formal folder')
    if not full:
        return rows
    for row in rows:
        need('terminal' in row, 'unsealed attempt, preserve and investigate')
        d = FOLDER/row['key']
        r = load(d/'result.json')
        gate = STORE/'logs'/f"{r['session']}-formal-gate.json"
        need(sha(gate) == r['formal_gate'] and load(gate)['revision'] == r['revision'] == revision,
             'formal gate drift')
        validate_index(ROOT, load(gate)['files'])
        if 'report' in r:
            need(sha(d/'verified.json') == r['report'], 'formal report changed')
            report = assess(d, r, ROOT/r['raw'], ROOT/'work'/r['run'])
            need(report == load(d/'verified.json') and report['liveness'] == r['state'], 'formal reassessment')
    return rows


def remaining(action, rows, paused):
    need(action in ('execute', 'resume'), 'explicit action required')
    need([r['key'] for r in rows] == FORMAL[:len(rows)], 'out of order')
    need(len(rows) < len(FORMAL), 'already complete')
    need(not rows if action == 'execute' else bool(rows) or paused, 'wrong action for ledger')
    b.good(rows)
    available = set(EXTERNAL)
    for slot in FORMAL:
        b.dependencies(slot, available)
        available.add(slot)
    return FORMAL[len(rows):]


def trial(key, previous, session, revision, gate):
    """Preserve MR33 launch, job, timing, cleanup, seal and chain. Bind the formal assessor."""
    b.port_check()
    need(b.frozen() == SOURCE, 'source drift')
    d = FOLDER/key
    marker = dict(key=key, session=session, attempt=uuid.uuid4().hex, start=utc(), previous=previous,
                  source=SOURCE, phase='formal', gate=sha(STORE/'logs'/f'{session}-gate.json'),
                  formal_gate=gate, revision=revision)
    need(not d.exists(), 'existing slot')
    save(FOLDER/f'{key}.reserved.json', marker)
    d.mkdir()
    (d/'events').mkdir()
    save(d/'started.json', marker)
    r = dict(marker, state='unverified')
    print(utc(), 'reserved', key, marker['attempt'], flush=True)
    start = time.monotonic()
    try:
        raw, run = b.launch(d, r)
        r['seconds'] = time.monotonic()-start
        identity(sha(dev.QUALIFIED), revision)
        report = assess(d, r, raw, run)
        save(d/'verified.json', report)
        r.update(state=report['liveness'], report=sha(d/'verified.json'))
    except BaseException:
        r['error'] = traceback.format_exc()
        raise
    finally:
        if r.get('closed'):
            try:
                r['snapshot'] = b.seal(d, r)
            except BaseException:
                r.update(state='seal_failed', error=traceback.format_exc())
        save(d/'result.json', r)
        save(d/'terminal.json', dict(previous=previous, result=sha(d/'result.json')))
        print(utc(), key, r['state'], flush=True)
    need('snapshot' in r, 'missing seal')
    b.verify_snapshot(d/'snapshot.zip', r['snapshot'], ROOT)
    return sha(d/'terminal.json')


def summary(rows, review, revision):
    results = []
    for row in rows:
        d = FOLDER/row['key']
        report = load(d/'verified.json') if (d/'verified.json').exists() else None
        results.append(dict(slot=row, report=report, error=load(d/'result.json').get('error')))
    dest = STORE/('formal-summary-'+uuid.uuid4().hex+'.json')
    save(dest, dict(review=review, revision=revision, frozen=SOURCE, development_review=load(AUDIT),
                    formal=results, reserved=len(rows), unstarted=FORMAL[len(rows):],
                    distinct_launches_planned=28, shared_slot={'C14': 'D7'}))
    print('Combined summary', dest, sha(dest))


def drive(action, review, revision):
    identity(review, revision)
    rows = prior(revision, True)
    need(inspect(review) == load(AUDIT), 'independent audit drift')
    print('Review verified. Formal reservations', len(rows), '/ 28.', flush=True)
    if action == 'review':
        return
    if action == 'summary':
        return summary(rows, review, revision)
    session = os.environ['X33_SESSION']
    gate = fresh_checks(session, review, revision)
    if action == 'verify':
        return
    suffix = remaining(action, rows, b.PAUSE.exists())
    if action == 'resume' and b.PAUSE.exists():
        b.PAUSE.rename(STORE/('resumed-'+uuid.uuid4().hex))
    FOLDER.mkdir(exist_ok=True)
    previous = rows[-1]['terminal'] if rows else revision
    available = EXTERNAL | b.good(rows)
    for key in suffix:
        if b.PAUSE.exists():
            print('Paused before', key, flush=True)
            return
        identity(review, revision)
        b.dependencies(key, available)
        previous = trial(key, previous, session, revision, gate)
        available.add(key)
    rows = prior(revision, True)
    need(len(b.good(rows)) == len(FORMAL), 'incomplete formal ledger')
    summary(rows, review, revision)


def main():
    import msvcrt
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['review', 'verify', 'execute', 'resume', 'summary', 'status', 'pause'])
    parser.add_argument('review')
    parser.add_argument('revision')
    args = parser.parse_args()
    if args.action in ('status', 'pause'):
        from .review import QUAL, PIN
        need(args.review == QUAL == sha(dev.QUALIFIED) and args.revision == sha(PIN), 'wrong ledger')
        if args.action == 'pause':
            b.PAUSE.touch(exist_ok=True)
            print('Pause requested. Allow the active trial to finish and seal.')
            return
        rows = prior(args.revision, False)
        print(utc(), len(rows), '/28 reserved.', 'Pause requested.' if b.PAUSE.exists() else '')
        for row in rows:
            print(row['key'], row['state'], row.get('seconds', ''))
        return
    with (STORE/'batch.lock').open('r+b') as writer:
        msvcrt.locking(writer.fileno(), msvcrt.LK_NBLCK, 1)
        drive(args.action, args.review, args.revision)


if __name__ == '__main__':
    main()

