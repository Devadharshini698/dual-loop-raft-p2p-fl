"""Backup preserves committed WAL records without replacing recovery points."""
import sqlite3
from contextlib import closing
import pytest
from physical_testbed.backup_checkpoint import backup_checkpoint


def test_backup_includes_live_wal(tmp_path):
    source, target = tmp_path / 'live.db', tmp_path / 'backup.db'
    with closing(sqlite3.connect(source)) as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE rounds (round INTEGER)')
        db.execute('INSERT INTO rounds VALUES (7)')
        db.commit()
        db.execute('INSERT INTO rounds VALUES (8)')
        backup_checkpoint(source, target)
        with closing(sqlite3.connect(target)) as restored:
            assert restored.execute('SELECT * FROM rounds').fetchall() == [(7,)]
        db.rollback()


def test_backup_refuses_overwrite_and_missing_source(tmp_path):
    source, target = tmp_path / 'live.db', tmp_path / 'backup.db'
    with closing(sqlite3.connect(source)) as db:
        db.execute('CREATE TABLE rounds (round INTEGER)')
        db.commit()
    target.write_bytes(b'existing recovery point')
    with pytest.raises(FileExistsError):
        backup_checkpoint(source, target)
    assert target.read_bytes() == b'existing recovery point'
    with pytest.raises(FileNotFoundError):
        backup_checkpoint(tmp_path / 'missing.db', tmp_path / 'new.db')
    assert not (tmp_path / 'new.db').exists()
