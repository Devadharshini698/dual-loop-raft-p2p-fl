"""Verify the retained native SQLite payloads without calling the application aggregator."""
import base64
import hashlib
import io
import json
import sqlite3
import struct
from pathlib import Path

import numpy as np


def digest(arrays):
    result = hashlib.sha256()
    for a in arrays:
        result.update(str(a.shape).encode("ascii"))
        result.update(np.ascontiguousarray(a, dtype="<f8").tobytes())
    return result.hexdigest()


def check_round(rows, session, rid, base):
    values, counts, clients = [], [], set()
    for row in rows:
        client, n = row["client"], row["samples"]
        assert client not in clients and n > 0
        clients.add(client)
        arrays = [np.load(io.BytesIO(base64.b64decode(t, validate=True)), allow_pickle=False)
                  for t in row["tensors"]]
        content = hashlib.sha256(struct.pack("<Q", n) + digest(arrays).encode()).hexdigest()
        assert content == row["digest"]
        assert hashlib.sha256(repr((session, rid, base, client)).encode()).hexdigest() == row["contribution_id"]
        values.append(arrays)
        counts.append(n)
    def average(indices):
        return [sum(values[i][k] * counts[i] for i in indices) / sum(counts[i] for i in indices)
                for k in range(2)]
    full = average(range(len(values)))
    partial = average([i for i,r in enumerate(rows) if r["client"] != "node1"])
    delta = np.concatenate([(a-b).ravel() for a,b in zip(full,partial)])
    return full, dict(round=rid, clients=sorted(clients), examples=sum(counts),
                      exclusion_max=float(abs(delta).max()), exclusion_l2=float(np.linalg.norm(delta)))


def verify(path):
    with sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True) as db:
        assert db.execute("pragma integrity_check").fetchone() == ("ok",)
        current = db.execute("select round,digest,payload from checkpoint").fetchone()
        if not current:
            return {"completed":0}
        previous = None
        rounds = []
        for session,rid,base,receipts in db.execute("select experiment,round,base,receipts from completed_round order by round"):
            assert rid == len(rounds)+1
            assert previous is None or digest(previous)==base
            previous,record = check_round(json.loads(receipts),session,rid,base)
            rounds.append(record)
        rid,stored,payload = current
        assert rid==len(rounds) and hashlib.sha256(payload).hexdigest()==stored
        with np.load(io.BytesIO(payload),allow_pickle=False) as model:
            errors = [float(abs(model[k]-a).max()) for k,a in zip(("weights","bias"),previous)]
        assert errors == [0.,0.]
        return dict(rounds=rounds, checkpoint_sha256=stored, absolute_errors=errors)

if __name__ == "__main__":
    import sys
    for name in sys.argv[1:]:
        print(json.dumps(dict(run=name, verification=verify(Path(name)/"healthy.db"))))
