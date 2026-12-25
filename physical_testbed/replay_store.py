"""Durable authenticated-packet watermarks, committed before message delivery."""
import sqlite3
import threading


class ReplayStore:
    def __init__(self, path):
        self._lock = threading.Lock()
        self.connection = sqlite3.connect(str(path), timeout=5, check_same_thread=False)
        self.connection.execute('PRAGMA journal_mode=WAL')
        self.connection.execute('PRAGMA synchronous=FULL')
        self.connection.execute('CREATE TABLE IF NOT EXISTS replay '
                                '(scope TEXT, peer TEXT, boot INTEGER, sequence INTEGER, '
                                'PRIMARY KEY(scope, peer))')
        self.connection.commit()

    def accept(self, scope, peer, boot, sequence):
        with self._lock:
            try:
                self.connection.execute('BEGIN IMMEDIATE')
                row = self.connection.execute(
                    'SELECT boot,sequence FROM replay WHERE scope=? AND peer=?',
                    (scope, peer)).fetchone()
                if row is not None and (boot, sequence) <= tuple(row):
                    raise ValueError('replayed or reordered encrypted datagram')
                self.connection.execute('INSERT OR REPLACE INTO replay VALUES (?,?,?,?)',
                                        (scope, peer, boot, sequence))
                self.connection.commit()
            except Exception:
                self.connection.rollback()
                raise

    def close(self):
        with self._lock:
            self.connection.close()
