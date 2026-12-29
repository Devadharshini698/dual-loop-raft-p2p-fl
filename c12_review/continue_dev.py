"""Only the two outstanding development reservations. Never dispatch a formal slot."""
import argparse
import os
import re
import subprocess
import sys
from evidence_v21b.archive import index, load, need, save, sha, utc, validate_index
from mr33 import batch as b
from mr33.prepare import DEV, HOME, ROOT, STORE, frozen
from .review import DEVROOT, OUT, REVIEW, SOURCE, TERMINAL, audit, ledger, prior

PIN = OUT/'revision.json'
QUALIFIED = DEVROOT/'qualified-c12-review.json'
TEST = 'c12_review/test_review.py'


def revision():
    files = [*HOME.glob('c12_review/*.py'), HOME/'run_c12_development.ps1', REVIEW]
    return dict(version='MR33-C12.1', source=SOURCE, terminal=TERMINAL, suffix=DEV[-2:], test_count=32, files=index(files, HOME))


def identity(review):
    need(sha(PIN) == review and revision() == load(PIN) and frozen() == SOURCE, 'amendment drift')
    return review


def supplement(session):
    original = STORE/'logs'/f'{session}-gate.json'
    gate = load(original)
    validate_index(ROOT, gate['files'])
    need(gate['source'] == SOURCE and gate['counts'] == [93, 568, 568], 'original qualification incomplete')
    logs = []
    for name, flags in [('standard', []), ('strict', ['-c', 'pytest_118b.ini'])]:
        path = STORE/'logs'/f'{session}-c12-{name}.txt'
        cmd = [sys.executable, '-B', '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '--tb=short', *flags, TEST]
        with path.open('xb') as log:
            log.write((subprocess.list2cmdline(cmd)+'\n').encode())
            log.flush()
            code = subprocess.run(cmd, cwd=HOME, stdout=log, stderr=subprocess.STDOUT).returncode
            log.write(f'\nexit {code}\n'.encode())
        text = path.read_text(errors='replace')
        print(text, flush=True)
        need(code == 0 and re.findall(r'^(\d+) passed in ', text, re.M) == [str(load(PIN)['test_count'])],
             'clean amendment regression required')
        logs.append(path)
    return index([original, *logs], ROOT)


def finalize(rows, review):
    need(not prior(rows) and load(REVIEW) == audit(), 'incomplete or changed evidence')
    sessions = {}
    for case in DEV[-2:]:
        data = load(DEVROOT/case/'result.json')
        g = STORE/'logs'/(data['session']+'-c12-gate.json')
        proof = load(g)
        need(proof['review'] == review and case in proof['allowed'] and proof['action'] == 'development',
             'suffix gate')
        validate_index(ROOT, proof['files'])
        sessions[case] = sha(g)
    identity(review)
    save(QUALIFIED, dict(original=rows, reassessment=sha(REVIEW), amendment=review,
                         development_sessions=sessions, source=SOURCE, formal_authorized=False))
    print('STOP for independent development review.', QUALIFIED, sha(QUALIFIED))


def run(action, review):
    identity(review)
    need(load(REVIEW) == audit(), 'C12 reassessment mismatch')
    rows = b.ledger(DEVROOT, DEV, SOURCE)
    suffix = prior(rows)
    print('Original C12 unverified. Independently accepted on review.', len(rows), '/ 14 reserved.',
          'Pending:', suffix, 'Formal 0/28.', flush=True)
    if action == 'status':
        return
    session = os.environ['X33_SESSION']
    need(re.fullmatch('[a-f0-9]{32}', session) and __debug__, 'fresh gate session')
    files = supplement(session)
    identity(review)
    save(STORE/'logs'/f'{session}-c12-gate.json',
         dict(review=review, action=action, files=files, allowed=suffix, at=utc()))
    if action == 'verify':
        return
    need(action == 'development' and not QUALIFIED.exists() and not b.QUAL.exists(), 'no replacement')
    previous = rows[-1]['terminal']
    for case in suffix:
        need(case in ('L2', 'lost') and not b.PAUSE.exists(), 'paused or outside scope')
        identity(review)
        validate_index(ROOT, files)
        previous = b.trial(DEVROOT, case, session, SOURCE, previous)
        b.good(b.ledger(DEVROOT, DEV, SOURCE)[12:])
    finalize(ledger(), review)


def main():
    import msvcrt
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['verify', 'development', 'status'])
    parser.add_argument('review')
    args = parser.parse_args()
    with (STORE/'batch.lock').open('r+b') as f:
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        run(args.action, args.review)


if __name__ == '__main__':
    main()
