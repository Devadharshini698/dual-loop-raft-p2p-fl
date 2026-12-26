"""Audit collected native artifacts without inferring outcomes from configuration."""
import argparse
from collections import Counter
from itertools import combinations
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from .backup_checkpoint import backup_checkpoint
from .config import load_lab_config, validate_run_id
from .dual_audit import check_versions, inspect_events
from .multi_host import read, publish


def peer_evidence(folder, run, peer):
    path = folder / f"{peer}.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines()]
    streams, sent = {}, {}
    for row in rows:
        if (row["run_id"], row["node_id"]) != (run, peer):
            raise ValueError(f"{peer}: mixed run or node evidence")
        stream = row["stream_id"]
        if row["sequence"] != streams.get(stream, 0):
            raise ValueError(f"{peer}: non-contiguous event sequence")
        streams[stream] = row["sequence"] + 1
        if row["event"] == "status":
            sent[stream] = row
    counts, trained, installed, errors = inspect_events(rows)
    traffic = Counter()
    for row in sent.values():
        traffic.update(row["udp_sent_payload_bytes"])
    state = read(folder / "state" / f"{peer}.json")
    if state.get("snapshot"):
        raise ValueError("validation audit requires uncompacted logs")
    prefix = state["log"][:state["commit_index"] + 1]
    return dict(counts, traffic=dict(traffic), errors=errors,
                election_starts=sum(r["event"] == "election_timeout" for r in rows),
                successful_elections=sum(r["event"] == "leader_elected" for r in rows),
                ready_status_samples=sum(r.get("classifier_ready", False) for r in rows
                                         if r["event"] == "status"),
                boot_ids=sorted({r["boot_id"] for r in rows}),
                process_cpu_ms_last_samples=sum(r["process_cpu_ms"] for r in sent.values()),
                committed_entries=len(prefix)), prefix, trained, installed


def checkpoint_evidence(path, folder, run, feature_count, reference=None):
    from flowerapp.dual_loop_flower.checkpoint import RoundCheckpoint
    from flowerapp.dual_loop_flower.manifest_commit import ManifestCommit
    from flowerapp.dual_loop_flower.receipts import digest_arrays
    from contextlib import closing

    with TemporaryDirectory() as workspace:
        copied = backup_checkpoint(path, Path(workspace) / "verify.db")
        checkpoint = RoundCheckpoint(copied, run, feature_count)
        committer = ManifestCommit(checkpoint, folder / "flower-inbox", folder / "state")
        committer.verify_checkpoint()
        with closing(checkpoint._connect()) as db:
            rounds = db.execute("SELECT round, base FROM completed_round WHERE experiment=? ORDER BY round",
                                (run,)).fetchall()
        rows, identities, previous = [], set(), None
        for number, base in rounds:
            if number != len(rows) + 1 or (previous is not None and base != previous):
                raise ValueError("non-contiguous checkpoint chain")
            context = dict(receipt_session=run, receipt_round=number, receipt_base=base)
            manifest, records = committer.load(context)
            index_term = committer.committed(manifest)
            receipts = checkpoint.load_receipts(number)
            ids = {r["contribution_id"] for r in receipts}
            if (index_term is None or len(ids) != len(receipts) or identities & ids
                    or receipts != records):
                raise ValueError("duplicate or unverifiable completed contributions")
            identities.update(ids)
            previous = digest_arrays(committer.aggregate(context, manifest, records))
            rows.append(dict(round=number, base_digest=base, model_digest=previous,
                             contributions=len(ids), commit_index=index_term[0], term=index_term[1]))
        if not rows:
            return dict(status="NOT EXECUTED", completed_rounds=0)
        return dict(status="PASS", completed_rounds=len(rows), rounds=rows,
                    exact_reference_match=None if reference is None else previous == reference,
                    unique_contributions=len(identities))


def audit(config, run, folder, checkpoint=None, feature_count=6, reference=None):
    peers, trained, installed, prefixes, errors = {}, {}, {}, {}, []
    for spec in config.nodes:
        peer = spec.node_id
        try:
            peers[peer], prefixes[peer], trained[peer], installed[peer] = peer_evidence(folder, run, peer)
            errors.extend(f"{peer}: {message}" for message in peers[peer]["errors"])
        except (OSError, ValueError, KeyError, TypeError) as error:
            errors.append(f"{peer}: {error}")
    consistent = all(a[:min(len(a), len(b))] == b[:min(len(a), len(b))]
                     for a, b in combinations(prefixes.values(), 2)) if len(peers) >= 2 else None
    try:
        versions = check_versions(max(prefixes.values(), key=len, default=[]), peers,
                                  trained, installed, errors)
    except (ValueError, KeyError, TypeError) as error:
        versions = []
        errors.append(f"encoder evidence: {error}")
    flower = dict(status="NOT EXECUTED")
    if checkpoint:
        try:
            flower = checkpoint_evidence(checkpoint, folder, run, feature_count, reference)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError, ImportError, sqlite3.Error) as error:
            flower = dict(status="FAIL", error=str(error))
    return dict(run_id=run, peers=peers, expected_peers=len(config.nodes), errors=errors,
                committed_prefix_consistent=consistent, observed_encoder_versions=versions,
                flower=flower)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--feature-count", type=int, default=6)
    parser.add_argument("--reference-digest")
    args = parser.parse_args()
    result = audit(load_lab_config(args.config), validate_run_id(args.run_id), args.folder,
                   args.checkpoint, args.feature_count, args.reference_digest)
    output = args.folder / "validation-audit.json"
    if output.exists():
        parser.error("audit already exists; preserve it and use a new collection directory")
    publish(output, result, immutable=True)
    print(json.dumps(result, indent=2))
    if result["errors"] or result["committed_prefix_consistent"] is not True or (
            result["flower"]["status"] == "FAIL" or result["flower"].get("exact_reference_match") is False):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
