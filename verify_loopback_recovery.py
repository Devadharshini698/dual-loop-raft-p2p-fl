"""Audit retained local process evidence without starting or modifying a run."""
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import base64
import io
import numpy as np
from flwr.common import Parameters, parameters_to_ndarrays
from flwr.server.strategy.aggregate import aggregate
from types import SimpleNamespace
from flowerapp.dual_loop_flower.receipts import contribution_record, digest_arrays


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit_session(root, session, prefix):
    with sqlite3.connect((root / f"{session}.db").resolve().as_uri() + "?mode=ro", uri=True) as db:
        row = db.execute("SELECT round,digest,payload FROM checkpoint").fetchone()
        journal = db.execute("SELECT round,base,digest,receipts FROM completed_round ORDER BY round").fetchall()
        staged = {n: (json.loads(m), json.loads(p)) for n, m, p in
                  db.execute("SELECT round,manifest,payloads FROM staged_round WHERE session=?", (session,))}
    require(row[0] == 2 and len(journal) == 2, "incomplete checkpoint")
    require(hashlib.sha256(row[2]).hexdigest() == row[1] == journal[-1][2], "checkpoint digest")
    previous = None
    for number, base, digest, receipts in journal:
        manifest, payloads = staged[number]
        require(manifest["base"] == base and (previous is None or base == previous), "base mismatch")
        updates = []
        for payload in payloads:
            tensors = [base64.b64decode(t, validate=True) for t in payload["tensors"]]
            params = Parameters(tensors=tensors, tensor_type="numpy.ndarray")
            context = dict(receipt_session=session, receipt_round=number, receipt_base=base)
            result = SimpleNamespace(parameters=params, num_examples=payload["samples"],
                                     metrics=dict(context, contributor_id=payload["client"]))
            record = contribution_record(result, context)
            require(record is not None and all(payload[k] == v for k, v in record.items()),
                    "invalid contribution")
            updates.append((parameters_to_ndarrays(params), payload["samples"]))
        previous = digest_arrays(aggregate(updates))
        records = json.loads(receipts)
        require(len(records) == len({r["client"] for r in records}) == 5, "client count")
        require([{k: r[k] for k in ("client", "contribution_id", "digest", "samples")}
                 for r in records] == manifest["contributions"], "receipt mismatch")
        require(any(entry == manifest for _, entry in prefix), "manifest absent from committed prefix")
    with np.load(io.BytesIO(row[2]), allow_pickle=False) as checkpoint:
        require(digest_arrays([checkpoint[k] for k in checkpoint.files]) == previous, "model mismatch")
    logs = (root / ("healthy.log" if session == "healthy" else "resume-second.log")).read_text()
    accuracy = float(re.findall(r"'accuracy': .*?([0-9]+\.[0-9]+)\)", logs)[-1])
    return row[2], accuracy


def verify(root):
    states = [json.loads(path.read_text()) for path in (root / "state").glob("node*.json")]
    require(len(states) == 5, "missing peer state")
    prefixes = [s["log"][:s["commit_index"]+1] for s in states]
    require(all(p == prefixes[0] for p in prefixes), "peers have not converged")
    healthy = audit_session(root, "healthy", prefixes[0])
    recovered = audit_session(root, "resume", prefixes[0])
    require(healthy == recovered, "recovered model or accuracy differs")
    return dict(peers=5, committed_index=len(prefixes[0])-1, rounds=2, clients_per_round=5,
                accuracy=healthy[1], digest=hashlib.sha256(healthy[0]).hexdigest())


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1])), indent=2))
