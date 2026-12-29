"""Bounded control of one isolated local Flower study."""
import json
import sqlite3
from pathlib import Path
from contextlib import closing
import time


def completed(run):
    path = run/'healthy.db'
    if not path.exists():
        return 0
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='completed_round'").fetchone():
            return 0
        return db.execute("SELECT COUNT(*) FROM completed_round").fetchone()[0]


def execute(args, run, submit):
    from observer import observe
    done=observe()
    attempts = []
    for attempt, limit in enumerate((600,300)):
        before = completed(run)
        if before == args.study_rounds:
            break
        start = time.monotonic()
        child = submit('healthy',args.study_rounds-before,'study'+str(attempt))
        code = child.wait(timeout=limit)
        after = completed(run)
        attempts.append(dict(pid=child.pid,exit=code,before=before,after=after,
                             seconds=time.monotonic()-start))
        (run/'attempts.json').write_text(json.dumps(attempts,indent=2))
        if args.study_case in ('C4','C5'):
            break
        if args.study_case != 'MR8' and not args.study_case.startswith('C'):
            break
    done.set()
    if completed(run) != args.study_rounds:
        raise RuntimeError('incomplete durable trajectory')
