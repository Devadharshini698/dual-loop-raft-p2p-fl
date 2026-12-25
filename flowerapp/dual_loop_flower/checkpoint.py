"""Transactional model checkpoints for explicitly resumed Flower experiments."""
import hashlib
import io
import json
import sqlite3
from contextlib import closing
from pathlib import Path
import numpy as np
from .receipts import digest_arrays


class RoundCheckpoint:
    def __init__(self, path, experiment, feature_count):
        self.path = Path(path)
        if not self.path.is_absolute() or not experiment or feature_count < 3:
            raise ValueError('checkpoint requires absolute path, experiment ID, and >=3 features')
        self.experiment, self.feature_count = experiment, feature_count
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db:
            db.execute('CREATE TABLE IF NOT EXISTS checkpoint '
                       '(id INTEGER PRIMARY KEY CHECK(id=1), experiment TEXT, '
                       'round INTEGER, term INTEGER, leader TEXT, digest TEXT, payload BLOB)')
            db.execute('CREATE TABLE IF NOT EXISTS completed_round '
                       '(experiment TEXT, round INTEGER, term INTEGER, leader TEXT, '
                       'base TEXT, digest TEXT, receipts TEXT, '
                       'PRIMARY KEY(experiment,round))')
            db.commit()

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('PRAGMA synchronous=FULL')
        return db

    def _validate(self, arrays):
        shapes = [(self.feature_count, 3), (3,)]
        if len(arrays) != 2 or any(a.shape != s or not np.isfinite(a).all()
                                    for a, s in zip(arrays, shapes)):
            raise ValueError('checkpoint model shape or values are invalid')

    def load(self):
        with closing(self._connect()) as db:
            row = db.execute('SELECT experiment,round,term,leader,digest,payload '
                             'FROM checkpoint WHERE id=1').fetchone()
            journal = db.execute('SELECT round,term,leader,digest FROM completed_round '
                                 'WHERE experiment=? ORDER BY round DESC LIMIT 1',
                                 (self.experiment,)).fetchone()
            if journal and (not row or journal != row[1:5]):
                raise ValueError('checkpoint and completed-round journal disagree')
        if row is None:
            return None
        experiment, round_id, term, leader, digest, payload = row
        if experiment != self.experiment or hashlib.sha256(payload).hexdigest() != digest:
            raise ValueError('checkpoint identity or checksum mismatch')
        with np.load(io.BytesIO(payload), allow_pickle=False) as archive:
            arrays = [archive['weights'].copy(), archive['bias'].copy()]
        self._validate(arrays)
        return round_id, term, leader, arrays

    def load_receipts(self, round_id):
        """Read immutable committed contributions from this experiment."""
        import base64
        import struct
        from flwr.common import Parameters, parameters_to_ndarrays

        with closing(self._connect()) as db:
            row = db.execute('SELECT receipts FROM completed_round WHERE experiment=? AND round=?',
                             (self.experiment,round_id)).fetchone()
        if row is None:
            return []
        records = json.loads(row[0])
        clients = set()
        for record in records:
            client = record['client']
            if client in clients:
                raise ValueError('duplicate client in completed round')
            clients.add(client)
            params = Parameters(tensors=[base64.b64decode(t, validate=True) for t in record['tensors']],
                                tensor_type='numpy.ndarray')
            arrays = parameters_to_ndarrays(params)
            self._validate(arrays)
            digest = hashlib.sha256(struct.pack('<Q',record['samples']))
            digest.update(digest_arrays(arrays).encode('ascii'))
            if digest.hexdigest() != record['digest']:
                raise ValueError('contribution payload digest mismatch')
        return records

    def save(self, round_id, term, leader, arrays, *, base=None, receipts=None):
        self._validate(arrays)
        if type(round_id) is not int or round_id < 1 or type(term) is not int or term < 0 or not leader:
            raise ValueError('invalid checkpoint round or Raft metadata')
        buffer = io.BytesIO()
        np.savez(buffer, weights=arrays[0], bias=arrays[1])
        payload = buffer.getvalue()
        with closing(self._connect()) as db:
            db.execute('BEGIN IMMEDIATE')
            previous = db.execute('SELECT experiment,round,term,leader,digest,payload FROM checkpoint WHERE id=1').fetchone()
            if previous and (previous[0] != self.experiment or round_id <= previous[1]
                             or term < previous[2] or (term == previous[2] and leader != previous[3])):
                raise ValueError('checkpoint would regress or conflict with existing state')
            if receipts is not None:
                expected = previous[1]+1 if previous else 1
                if round_id != expected:
                    raise ValueError('durable round must follow the last completed round')
                if previous:
                    if hashlib.sha256(previous[5]).hexdigest()!=previous[4]:
                        raise ValueError('previous checkpoint checksum mismatch')
                    with np.load(io.BytesIO(previous[5]),allow_pickle=False) as stored:
                        if digest_arrays([stored['weights'],stored['bias']])!=base:
                            raise ValueError('base does not match previous checkpoint')
                db.execute('INSERT INTO completed_round VALUES (?,?,?,?,?,?,?)',
                           (self.experiment,round_id,term,leader,base,hashlib.sha256(payload).hexdigest(),
                            json.dumps(receipts, separators=(',',':'),allow_nan=False)))
            db.execute('INSERT OR REPLACE INTO checkpoint VALUES (1,?,?,?,?,?,?)',
                       (self.experiment, round_id, term, leader, hashlib.sha256(payload).hexdigest(), payload))
            db.commit()
