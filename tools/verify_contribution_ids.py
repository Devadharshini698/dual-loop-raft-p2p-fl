"""Read-only compatibility check. Run python -B -m tools.verify_contribution_ids."""
import base64
from collections import Counter
import csv
import gzip
from hashlib import sha256
from io import StringIO
import json
from types import SimpleNamespace

from flwr.common import Parameters

from flowerapp.dual_loop_flower.receipts import contribution_record
from .verify_publication import ROOT, check, check_files, check_runs


def table(files, name):
    stream = StringIO(files[f"data/{name}.csv"].decode("utf8"))
    indexed = {}
    for row in csv.DictReader(stream):
        key = row["id"], int(row["logical"]), row.get("client")
        if key in indexed:
            raise ValueError(f"Duplicate {name} key {key}")
        indexed[key] = row
    return indexed


def validate_identity(key, context, member, tensors):
    _, logical, client = key
    original = (context["receipt_session"], logical, context["receipt_base"], client)
    check(sha256(repr(original).encode("utf8")).hexdigest(), member["contribution_id"], f"historical {key}")
    arrays = [base64.b64decode(t, validate=True) for t in tensors[member["digest"]]]
    result = SimpleNamespace(parameters=Parameters(tensors=arrays, tensor_type="numpy.ndarray"),
                             num_examples=member["samples"], metrics=dict(context, contributor_id=client))
    # Intentionally change key order when exercising the maintained implementation.
    current = contribution_record(result, dict(reversed(context.items())))
    if current is None:
        raise ValueError(f"Previously accepted identity rejected at {key}")
    for field in ("contribution_id", "digest", "client", "samples"):
        check(current[field], member[field], f"{field} {key}")


def verify_members(files, runs, tensors):
    prefixes = json.loads(gzip.decompress(files["data/prefix.json.gz"]))
    check(set(prefixes), runs, "prefix runs")
    rounds, members = table(files, "rounds"), table(files, "members")
    applied = {}
    seen = {}
    for run, chain in prefixes.items():
        for _, manifest in chain:
            logical = manifest["round"]
            position = run, logical, None
            if position in seen:
                check(manifest, seen[position], f"recommitment {position}")
                continue
            seen[position] = manifest
            check(manifest["base"], rounds[position]["base"], f"base {position}")
            context = dict(receipt_session=manifest["session"], receipt_round=logical,
                           receipt_base=manifest["base"])
            for item in manifest["contributions"]:
                key = run, logical, item["client"]
                if key in applied:
                    raise ValueError(f"Repeated contribution {key}")
                row = members[key]
                check(row["state"], "applied", str(key))
                check(row["contribution_id"], item["contribution_id"], str(key))
                check(row["payload_sha256"], item["digest"], str(key))
                check(int(row["samples"]), item["samples"], str(key))
                validate_identity(key, context, item, tensors)
                applied[key] = context, item
    check(set(seen), set(rounds), "logical positions")
    check(set(applied), {k for k, v in members.items() if v["state"] == "applied"}, "membership coverage")
    check((len(seen), len(applied)), (367, 1835), "positions and memberships")
    return applied


def pending_inputs(files, trials, applied):
    """Unapplied rows bind to the last aggregate, or the study's zero initialization."""
    import numpy as np
    from flowerapp.dual_loop_flower.receipts import digest_arrays

    zero = digest_arrays([np.zeros((6, 3)), np.zeros(3)])
    rounds = table(files, "rounds")
    completed = {r["id"]: r["completed"] for r in trials}
    pending = {}
    for key, row in table(files, "members").items():
        if key in applied:
            continue
        run, logical, client = key
        check(row["state"], "pending", str(key))
        check(logical, completed[run] + 1, f"pending round {key}")
        base = zero if logical == 1 else rounds[run, logical-1, None]["aggregate_sha256"]
        context = dict(receipt_session="healthy", receipt_round=logical, receipt_base=base)
        item = dict(client=client, samples=int(row["samples"]), digest=row["payload_sha256"],
                    contribution_id=row["contribution_id"])
        pending[key] = context, item
    check(len(pending), 49, "unapplied membership rows")
    return pending


def verify_journals(files, trials, tensors, applied):
    runs = {r["id"] for r in trials}
    pending = pending_inputs(files, trials, applied)
    adapters = {r["id"] for r in trials if r["mode"] != "N0"}
    expected = {k for k in applied if k[0] in adapters} | set(pending)
    journals = json.loads(gzip.decompress(files["data/client_records.json.gz"]))
    check(set(journals), runs, "journal runs")
    receipts = table(files, "receipts")
    check(set(receipts), expected, "retained receipt coverage")
    counts = Counter()
    for run, rows in journals.items():
        for row in rows:
            key = run, row["receipt_round"], row["client"]
            receipt = receipts.pop(key)
            check(row["state"], "committed" if key in applied else "pending", f"state {key}")
            context, member = applied[key] if key in applied else pending[key]
            original = {name: row[name] for name in context}
            check(original, context, f"journal context {key}")
            validate_identity(key, original, row, tensors)
            for field in ("contribution_id", "digest", "samples"):
                check(row[field], member[field], f"membership {field} {key}")
            for field in ("state", "contribution_id"):
                check(row[field], receipt[field], f"receipt {field} {key}")
            record = dict(row, tensors=tensors[row["digest"]])
            packed = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
            check(sha256(packed).hexdigest(), receipt["canonical_sha256"], f"journal bytes {key}")
            counts[row["state"]] += 1
    check(len(receipts), 0, "unmatched receipt rows")
    check(dict(counts), {"committed": 1660, "pending": 49}, "journal states")
    return counts


def verify():
    files = check_files(ROOT)
    trials = json.loads(files["FINAL_RESULTS.json"])["trials"]
    check_runs(trials)
    runs = {r["id"] for r in trials}
    tensors = json.loads(files["data/tensors.json"])
    applied = verify_members(files, runs, tensors)
    counts = verify_journals(files, trials, tensors, applied)
    print(f"Verified {len(applied)} memberships and {counts.total()} journals: "
          f"{counts['committed']} committed, {counts['pending']} pending.")
    return len(applied), counts


if __name__ == "__main__":
    verify()
