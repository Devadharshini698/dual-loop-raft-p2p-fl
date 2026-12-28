"""Read-only audit of the seven ordinary PowerShell transport trials."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import re
import sqlite3

from verify_revision11_8a_checkpoint import verify

ROOT = Path("results/revision11/11_8a")
CASES = "75512b6a 5083be8c 88f85214 58b11fb1 fb7f5c93 16e6775a 61ef5371".split()


def receipts(root, logs, manifests):
    with sqlite3.connect((root/"healthy.db").resolve().as_uri()+"?mode=ro", uri=True) as db:
        rows = db.execute("select round,base,receipts from completed_round order by round").fetchall()
    assert len(rows) == len(manifests)
    for (rid, base, raw), (_, _, entry) in zip(rows, manifests):
        assert entry["round"] == rid and entry["base"] == base
        records = json.loads(raw)
        assert len(records) == 5
        assert entry["contributions"] == [{k:r[k] for k in ("client","digest","samples","contribution_id")}
                                           for r in records]
        for r in records:
            line = "CLIENT_COMMITTED {} {} {}".format(r["client"],r["contribution_id"],r["digest"])
            assert logs.count(line) == 1
    return [json.loads(raw) for _,_,raw in rows]


def inspect(folder):
    config = json.loads((folder/"run.json").read_text())
    for path, checksum in config["hashes"].items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == checksum
    root = Path("work")/Path((folder/"controller.log").read_text().splitlines()[0]).name
    files = [root/"healthy.log",*sorted(root.glob("supernode*.log")),folder/"relay.log"]
    logs = "\n".join(p.read_text(errors="replace") for p in files)
    states = [json.loads(p.read_text()) for p in sorted((root/"state").glob("node[1-5].json"))]
    prefixes = [s["log"][:s["commit_index"]+1] for s in states]
    assert len(prefixes)==5 and all(p==prefixes[0] for p in prefixes)
    manifests = [(i,t,v) for i,(t,v) in enumerate(prefixes[0])
                 if isinstance(v,dict) and v.get("type")=="flower_round"]
    result = verify(root/"healthy.db")
    records = receipts(root, logs, manifests)
    # Two simultaneous prints in the retained N1 server log interleaved the FRAME prefix.
    logs = re.sub(r"ackFRAME (82 [a-f0-9]{64})\n (\d+ \d+ ack 82 )",r"ack \1\nFRAME \2",logs)
    frames = re.findall(r"FRAME (\d+) (\d+) (\w+) (\d+) *([a-f0-9]*)",logs)
    totals = Counter()
    for _,_,route,size,_ in frames:
        assert route in {"direct","ack","via_relay","forwarded","receipt"}
        totals[route] += int(size)
    events = [line for line in logs.splitlines() if line.startswith((
        "FRAME ", "CONTROL ", "DIRECT_FAILED ", "RELAY_", "COLLECTED ", "CLIENT_COMMITTED ",
        "ACK_DROPPED ", "RECEIVED ")) or "raft_gate" in line or "duplicate_contributions_received" in line]
    return dict(run=root.name,exit=config["exit"],checkpoint=result,committed=manifests,
                receipts=records,bytes=totals,frames=len(frames),events=events,
                log_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files})


def check(case, row):
    logs = "\n".join(row["events"])
    if case in ("N1-blocked","N2-unavailable"):
        assert row["exit"]==1 and not row["committed"] and "insufficient_consistent_clients" in logs
        assert logs.count("DIRECT_FAILED")==2 and logs.count("RECEIVED ")==8
        assert logs.count("RELAY_FAILED")==2*int(case=="N2-unavailable")
        return
    duplicate = int(case in ("N2-race","N2-lost"))
    assert row["exit"]==0 and len(row["committed"])==2
    for (_,_,entry),rows in zip(row["committed"],row["receipts"]):
        for r in rows:
            term, leader, voter = r["signature"]
            state = json.loads((Path("work")/row["run"]/"state"/(voter+".json")).read_text())
            metrics = dict(raft_term=term, raft_leader=leader, raft_voter_id=voter,
                           raft_boot_id=state["boot_id"], node_id=r["client"], contributor_id=r["client"],
                           receipt_base=entry["base"], receipt_round=entry["round"], receipt_session=entry["session"])
            body = dict(metrics=metrics, count=r["samples"], tensors=r["tensors"],version=1)
            token = hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()
            assert f"CONTROL {voter} {token} " in logs and f"COLLECTED {token} " in logs
    assert logs.count("RECEIVED ")==10+2*duplicate
    assert f"[(1, {duplicate}), (2, {duplicate})]" in logs
    assert logs.count("ACK_DROPPED")==2*int(case=="N2-lost")
    tokens = re.findall(r"DIRECT_FAILED ([a-f0-9]+)", logs)
    assert len(tokens)==(0 if case in ("N1","N2") else 2)
    for token in tokens:
        assert f"CONTROL node1 {token} forwarded" in logs
        assert f"RECEIVED {token} forwarded" in logs
        assert re.search(r"forwarded \d+ "+token,logs)
        assert re.search(r"RELAY_INGRESS \d+ "+token,logs)
        assert re.search(r"RELAY_EGRESS_ACK \d+ "+token,logs)
        assert logs.count(f"RECEIVED {token} direct")==duplicate
        assert logs.count(f"COLLECTED {token} ")==1


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("verification requires enabled assertions")
    report = {}
    for suffix in CASES:
        directory, = ROOT.glob("N*-"+suffix)
        name = directory.name.rsplit("-",1)[0]
        row = inspect(directory)
        print(name,row["bytes"],sum(row["bytes"].values()),row["checkpoint"].get("checkpoint_sha256"))
        check(name,row)
        report[name] = row
    assert len({r["checkpoint"]["checkpoint_sha256"] for r in report.values() if r["exit"]==0})==1
    with (ROOT/"verified_identity.json").open("x") as out:
        json.dump(report,out,indent=2)
