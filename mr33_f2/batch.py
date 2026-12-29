"""Separate, linked F2 suffix. Absolute prohibition on reserving any F1 case."""
import argparse
import os
import re
import subprocess
import sys
import time
import traceback
import uuid
from evidence_v21b.archive import utc, need, load, save, sha, index, validate_index, verify_snapshot
from mr33.prepare import STORE, ROOT, HOME, FORMAL
from mr33_formal import batch as first
from . import history as h
from .verify import assess

FOLDER = STORE/'formal-f2'
TEST = 'mr33_f2/test_f2.py'
b = first.b


def supplement(session, revision):
    parent = first.fresh_checks(session, h.QUAL, h.F1)
    base = STORE/'logs'/f'{session}-formal-gate.json'
    need(sha(base) == parent, 'baseline gate')
    hashes = dict(load(base)['files'])
    hashes.update(index([base], ROOT))
    for name, flags in [('standard', []), ('strict', ['-c', 'pytest_118b.ini'])]:
        path = STORE/'logs'/f'{session}-f2-{name}.txt'
        cmd = [sys.executable, '-B', '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '--tb=short', *flags, TEST]
        with path.open('xb') as log:
            log.write((subprocess.list2cmdline(cmd)+'\n').encode())
            log.flush()
            code = subprocess.run(cmd, cwd=HOME, stdout=log, stderr=subprocess.STDOUT).returncode
            log.write(f'\nexit {code}\n'.encode())
        text = path.read_text(errors='replace')
        print(text, flush=True)
        need(code == 0 and re.findall(r'^(\d+) passed in ', text, re.M) == ['44'], 'F2 regression')
        hashes.update(index([path], ROOT))
    h.identity(h.QUAL, revision)
    gate = STORE/'logs'/f'{session}-f2-gate.json'
    save(gate, dict(review=h.QUAL, revision=revision, files=hashes, at=utc()))
    return sha(gate)


def suffix(revision, full=True):
    rows = b.ledger(FOLDER, h.TAIL, revision, full)
    need({x.name for x in FOLDER.glob('*') if x.is_dir()} <= {x['key'] for x in rows}, 'extra F2 directory')
    if not full:
        return rows
    attempts = {x['attempt'] for x in load(h.RECORD)['trials']}
    for row in rows:
        need('terminal' in row, 'open reservation, investigate before continuing')
        d = FOLDER/row['key']
        r = load(d/'result.json')
        need(r['attempt'] not in attempts and r['revision'] == revision and r['phase'] == 'formal-f2', 'F2 identity')
        attempts.add(r['attempt'])
        gate = STORE/'logs'/f"{r['session']}-f2-gate.json"
        need(sha(gate) == r['formal_gate'] and load(gate)['revision'] == revision, 'F2 session drift')
        validate_index(ROOT, load(gate)['files'])
        if 'report' in r:
            need(sha(d/'verified.json') == r['report'], 'report changed')
            proof = assess(d, r, ROOT/r['raw'], ROOT/'work'/r['run'])
            need(proof == load(d/'verified.json') and proof['liveness'] == r['state'], 'F2 evidence mismatch')
    return rows


def available(rows):
    need([x['key'] for x in rows] == h.TAIL[:len(rows)], 'suffix gap')
    return h.prior.EXTERNAL | set(FORMAL[:17]) | b.good(rows)


def pending(action, rows, paused):
    need(action in ('execute','resume') and len(rows) < 11, 'wrong action or complete')
    need(not rows if action == 'execute' else bool(rows) or paused, 'incorrect action for reservation count')
    done = available(rows)
    for k in h.TAIL[len(rows):]:
        b.dependencies(k, done)
        done.add(k)
    return h.TAIL[len(rows):]


def trial(key, previous, session, revision, gate):
    need(key in h.TAIL and key not in FORMAL[:17], 'not a suffix case')
    b.port_check()
    h.identity(h.QUAL, revision)
    d = FOLDER/key
    start = dict(key=key, session=session, attempt=uuid.uuid4().hex, start=utc(), previous=previous,
                 source=h.prior.SOURCE, phase='formal-f2', gate=sha(STORE/'logs'/f'{session}-gate.json'),
                 formal_gate=gate, revision=revision)
    need(not d.exists(), 'existing slot')
    save(FOLDER/f'{key}.reserved.json', start)
    d.mkdir()
    (d/'events').mkdir()
    save(d/'started.json', start)
    r = dict(start, state='unverified')
    print(utc(), 'reserved', key, r['attempt'], flush=True)
    begin = time.monotonic()
    try:
        raw, run = b.launch(d, r)
        r['seconds'] = time.monotonic()-begin
        h.identity(h.QUAL, revision)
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
    need('snapshot' in r, 'unsealed attempt')
    verify_snapshot(d/'snapshot.zip', r['snapshot'], ROOT)
    return sha(d/'terminal.json')


def summary(original, rows, revision):
    tail = []
    for slot in rows:
        d = FOLDER/slot['key']
        r = load(d/'result.json')
        tail.append(dict(slot=slot, report=load(d/'verified.json') if 'report' in r else None, error=r.get('error')))
    path = STORE/('formal-f2-summary-'+uuid.uuid4().hex+'.json')
    save(path, dict(revision=revision, qualification=h.QUAL, source=h.prior.SOURCE, F1_summary=h.SUMMARY_HASH,
                    original=original['formal'], reassessment=load(h.RECORD), suffix=tail, reserved=17+len(rows),
                    unstarted=h.TAIL[len(rows):], development_review=original['development_review'],
                    planned=28, shared={'C14':'D7'}))
    print('Combined report', path, sha(path))


def drive(action, review, revision):
    original = h.identity(review, revision)
    rows = suffix(revision)
    need(h.reassess() == load(h.RECORD), 'D10 or historical evidence drift')
    h.prior.qualification(review)
    print('Verified F1, D10 correction and development seals.', 17+len(rows), '/28 reserved.', flush=True)
    if action == 'review':
        return
    if action == 'summary':
        return summary(original, rows, revision)
    if action != 'verify':
        rest = pending(action, rows, b.PAUSE.exists())
    session = os.environ['X33_SESSION']
    gate = supplement(session, revision)
    if action == 'verify':
        return
    if action == 'resume' and b.PAUSE.exists():
        b.PAUSE.rename(STORE/('resumed-'+uuid.uuid4().hex))
    FOLDER.mkdir(exist_ok=True)
    previous = rows[-1]['terminal'] if rows else revision
    done = available(rows)
    for key in rest:
        if b.PAUSE.exists():
            print('Paused before', key)
            return
        b.dependencies(key, done)
        previous = trial(key, previous, session, revision, gate)
        done.add(key)
    checked = suffix(revision)
    need(len(b.good(checked)) == 11, 'incomplete suffix')
    summary(original, checked, revision)


def main():
    import msvcrt
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['review','verify','execute','resume','summary','pause','status'])
    parser.add_argument('review')
    parser.add_argument('revision')
    args = parser.parse_args()
    if args.action in ('status','pause'):
        need(args.review == h.QUAL == sha(h.prior.dev.QUALIFIED) and args.revision == sha(h.PIN), 'review mismatch')
        if args.action == 'pause':
            if not b.PAUSE.exists():
                b.PAUSE.touch(exist_ok=False)
            print('Pause requested. Let the active slot seal.')
            return
        rows = suffix(args.revision, False)
        print(utc(), 17+len(rows), '/28 reserved. D10 accepted separately. Pause requested:', b.PAUSE.exists())
        for row in rows:
            print(row['key'], row['state'], row.get('seconds', ''))
        print('Unreserved:', h.TAIL[len(rows):])
        return
    with (STORE/'batch.lock').open('r+b') as writer:
        msvcrt.locking(writer.fileno(), msvcrt.LK_NBLCK, 1)
        drive(args.action, args.review, args.revision)


if __name__ == '__main__':
    main()
