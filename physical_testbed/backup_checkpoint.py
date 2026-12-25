"""Create a consistent, standalone SQLite backup for manual standby recovery."""
import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path


def backup_checkpoint(source, destination):
    """Include committed WAL data; never overwrite an existing recovery point."""
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    if source == destination:
        raise ValueError('source and destination must differ')
    # Exclusive creation also prevents accidentally replacing a live database.
    descriptor = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(descriptor)
    try:
        with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as src:
            with closing(sqlite3.connect(destination)) as dst:
                src.backup(dst)
                if dst.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                    raise ValueError('backup integrity check failed')
                dst.execute('PRAGMA journal_mode=DELETE')
        with destination.open('r+b') as handle:
            os.fsync(handle.fileno())
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True)
    parser.add_argument('--destination', required=True)
    args = parser.parse_args()
    path = backup_checkpoint(args.source, args.destination)
    print(f'Backup complete: {path}')
    print('Manual recovery only: stop and fence the old host before standby startup.')


if __name__ == '__main__':
    main()
