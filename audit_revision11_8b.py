"""Consolidate local study evidence without changing the run directories."""
from pathlib import Path
from contextlib import closing
import hashlib
import json
import sqlite3
import time

from verify_revision11_8b import audit

ROOT = Path("results/revision11/11_8b")


def pending_status(run):
    evidence=[]
    with closing(sqlite3.connect((run/'healthy.db').resolve().as_uri()+'?mode=ro',uri=True)) as db:
        for path in sorted((run/'clients').glob('node*/*.json')):
            client=json.loads(path.read_text())
            key=(client['receipt_session'],client['receipt_round'])
            match=db.execute('SELECT receipts FROM completed_round WHERE experiment=? AND round=?',key).fetchone()
            records=json.loads(match[0]) if match else []
            fields=('client','contribution_id','digest','samples','tensors')
            count=sum(all(row[k]==client[k] for k in fields) for row in records)
            if count>1 or (client['state']=='committed' and count!=1):
                raise ValueError('invalid client confirmation')
            evidence.append(dict(round=key[1],node=client['client'],state=client['state'],
                                 digest=client['digest'],receipt_matches=count))
    return evidence


def inspect(record):
    data=json.loads(record.read_text())
    run=Path("work")/data["run"]
    result=dict(case=data["case"],seed=data["seed"],mode=data["mode"],run=run.name,
                attempts=data.get("attempts",[]),error=data.get("failure"),exit=data["exit"])
    result["trajectory"]=audit(run)
    result["journal"]=pending_status(run)
    result["trigger"]=data.get(data["case"])
    logs=[*run.glob("study*.log"),*run.glob("supernode*.log"),record.parent/"relay.log"]
    result["logs"]={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in logs}
    result["events"]=[line for p in logs for line in p.read_text(errors="replace").splitlines()
                      if line.startswith(("RECONCILED ","DIRECT_FAILED ","RELAY_INGRESS ",
                                          "CONTROL ","COLLECTED ","RECEIVED ","FIT_FAILURE "))]
    return result


if __name__=="__main__":
    out=ROOT/f"ledger-{time.time_ns()}.jsonl"
    with out.open("x") as stream:
        for path in sorted(ROOT.glob("*/record.json")):
            try:
                row=inspect(path)
            except Exception as exc:
                row=dict(directory=path.parent.name,verification_error=repr(exc))
            stream.write(json.dumps(row)+"\n")
            print(path.parent.name,row.get("verification_error"),len(row.get("trajectory",{}).get("rounds",[])))
