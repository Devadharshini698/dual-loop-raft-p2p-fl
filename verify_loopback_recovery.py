"""Audit retained local process evidence without starting or modifying a run."""
import ast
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


def final_accuracy(logs, final_round, require_test):
    def series(metric):
        matches = re.findall(rf"['\"]{metric}['\"]:\s*(\[[^\]]*\])", logs)
        return dict(ast.literal_eval(matches[-1])) if matches else {}

    accuracy = series("accuracy").get(final_round)
    require(type(accuracy) in (int, float) and 0 <= accuracy <= 1, "missing evaluation accuracy")
    split = series("split").get(final_round, "legacy_training_shard")
    require(not require_test or split == "test", "missing final test evaluation")
    return float(accuracy), split


def audit_session(root, session, prefix):
    with sqlite3.connect((root / f"{session}.db").resolve().as_uri() + "?mode=ro", uri=True) as db:
        row = db.execute("SELECT round,digest,payload FROM checkpoint").fetchone()
        journal = db.execute("SELECT round,base,digest,receipts FROM completed_round ORDER BY round").fetchall()
        staged = {n: (json.loads(m), json.loads(p)) for n, m, p in
                  db.execute("SELECT round,manifest,payloads FROM staged_round WHERE session=?", (session,))}
    require(row is not None and row[0] == 2 and [item[0] for item in journal] == [1, 2],
            "incomplete checkpoint")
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
    require_test = False
    if (root / "provenance.json").exists():
        config = json.loads((root / "provenance.json").read_text())["configuration"]
        require_test = bool(config.get("data_splits"))
    accuracy, split = final_accuracy(logs, 2 if session == "healthy" else 1, require_test)
    return row[2], accuracy, split


def converged_prefix(root, session=None):
    try:
        states = [json.loads(path.read_text()) for path in (root / "state").glob("node*.json")]
    except (OSError, ValueError):
        return None
    if len(states) != 5:
        return None
    prefixes = [s["log"][:s["commit_index"]+1] for s in states]
    if any(p != prefixes[0] for p in prefixes):
        return None
    prefix = prefixes[0]
    if session is not None:
        rounds = {entry["round"] for _, entry in prefix if isinstance(entry, dict)
                  and entry.get("type") == "flower_round" and entry.get("session") == session}
        if rounds != {1, 2}:
            return None
    return prefix


def audit_healthy(root):
    prefix = converged_prefix(root, session="healthy")
    require(prefix is not None, "healthy manifests have not converged")
    payload, accuracy, split = audit_session(root, "healthy", prefix)
    require(split == "test", "missing final held-out evaluation")
    return dict(peers=5, committed_index=len(prefix)-1, round_ids=[1, 2],
                clients_per_round=5, accuracy=accuracy, accuracy_split=split,
                checkpoint_payload_sha256=hashlib.sha256(payload).hexdigest())


def verify(root):
    prefix = converged_prefix(root)
    require(prefix is not None, "peers have not converged")
    healthy = audit_session(root, "healthy", prefix)
    recovered = audit_session(root, "resume", prefix)
    require(healthy == recovered, "recovered model or accuracy differs")
    return dict(peers=5, committed_index=len(prefix)-1, rounds=2, clients_per_round=5,
                accuracy=healthy[1], accuracy_split=healthy[2],
                digest=hashlib.sha256(healthy[0]).hexdigest())


def verify_fault(root, reference):
    """Reject a matched recovery claim without delivered faults or equivalent inputs."""
    root, reference = Path(root), Path(reference)
    run = json.loads((root / 'provenance.json').read_text())
    baseline = json.loads((reference / 'provenance.json').read_text())
    for key in ('seed',):
        require(run[key] == baseline[key], f'incompatible {key}')
    for key in ('peers', 'clients', 'data_splits', 'learning_options'):
        require(run['configuration'][key] == baseline['configuration'][key], f'incompatible {key}')
    require(run['configuration'].get('application_seed', 42) ==
            baseline['configuration'].get('application_seed', 42), 'incompatible application seed')
    relevant = lambda name: name.startswith(('src/', 'physical_testbed/', 'flowerapp/')) or name in (
        'run_loopback_flower_resume.py', 'loopback_scenario.py', 'experiment_artifacts.py')
    for name, digest in baseline['source_sha256'].items():
        if relevant(name):
            require(run['source_sha256'].get(name) == digest, f'incompatible source: {name}')
    markers = [root / name for name in ('fault-staged', 'fault-request',
                                         'fault-quorum-committed', 'fault-release')]
    require(all(path.is_file() for path in markers), 'fault injection was not delivered')
    require([path.stat().st_mtime_ns for path in markers] == sorted(
        path.stat().st_mtime_ns for path in markers), 'fault marker order')
    evidence = json.loads((root / 'matched_resume_evidence.json').read_text())
    faults = evidence.get('raft_faults') or {}
    require(evidence.get('forced_serverapp_death') and faults.get('uncommitted_entry_observed')
            and faults.get('committed'), 'fault evidence incomplete')
    require(len({faults.get('first_leader'), faults.get('first_successor'),
                 faults.get('second_successor')}) == 3, 'leader replacements absent')
    processes = json.loads((root / 'processes.json').read_text())['processes']
    require(any(row['name'] == 'raft-fault' for row in processes), 'fault process absent')
    recovered = verify(root)
    healthy = audit_healthy(reference)
    require(recovered['digest'] == healthy['checkpoint_payload_sha256'],
            'incompatible healthy model')
    return dict(recovered, fault_delivered=True, matched_reference=str(reference))


def verify_between_round(root):
    """Audit an observed leader replacement between two Flower round commits."""
    root = Path(root)
    marker = json.loads((root / 'between-round-fault.json').read_text())
    require(marker['committed_round'] == 1 and marker['old_leader'] != marker['new_leader'],
            'invalid between-round fault marker')
    processes = json.loads((root / 'processes.json').read_text())['processes']
    old = marker['old_leader']
    require(any(p['name'] == old and p['pid'] == marker['old_pid']
                and p['exit_code'] == marker['old_exit_code'] != 0 for p in processes),
            'old leader process was not stopped')
    require(any(p['name'] == old + '-between-round-restart' for p in processes),
            'old leader process was not restarted')
    terms = {}
    for path in (root / 'runs' / 'demo').glob('node*.jsonl'):
        for line in path.read_text(encoding='utf8').splitlines():
            event = json.loads(line)
            if event['event'] == 'leader_elected':
                terms.setdefault(event['node_id'], []).append(event['term'])
    require(terms.get(old) and terms.get(marker['new_leader']) and
            max(terms[marker['new_leader']]) > min(terms[old]),
            'successor election was not observed')
    evidence = json.loads((root / 'matched_resume_evidence.json').read_text())
    require(evidence.get('matched') and evidence.get('between_round_replacement') == marker,
            'between-round recovery evidence missing')
    return dict(verify(root), fault_delivered=True, between_round_replacement=marker)


if __name__ == "__main__":
    result = (verify_between_round(Path(sys.argv[1])) if len(sys.argv) > 2 and sys.argv[2] == '--between-round'
              else verify_fault(Path(sys.argv[1]), Path(sys.argv[2])) if len(sys.argv) > 2
              else verify(Path(sys.argv[1])))
    print(json.dumps(result, indent=2))
