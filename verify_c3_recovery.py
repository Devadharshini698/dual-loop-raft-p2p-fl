"""Audit one corrected C3 trial against the retained healthy seed-42 trajectory."""
from pathlib import Path
import json
import re
import sys

from audit_revision11_8b import inspect
from verify_revision11_8b import audit


def verify_case(folder):
    row = inspect(folder/"record.json")
    assert (row["case"],row["mode"],row["seed"],row["exit"]) == ("C3","N2",42,0)
    assert [(a["before"],a["after"]) for a in row["attempts"]] == [(0,1),(1,5)]
    run = Path("work")/row["run"]
    marker = row["trigger"]
    assert marker["client"]=="node1" and marker["round"]==2 and marker["point"]=="C3"
    first,second = [(run/f"study{i}.log").read_text(errors="replace") for i in range(2)]
    client = (run/"supernode0.log").read_text(errors="replace")
    relay = (folder/"relay.log").read_text()
    frames = re.findall(r"FRAME (\d+) \d+ via_relay \d+ ([a-f0-9]{64})",client)
    assert len(frames)==2 and frames[0][1]==frames[1][1]
    assert int(frames[0][0])==marker["pid"] and frames[1][0]!=frames[0][0]
    token = frames[0][1]
    assert relay.count("RELAY_INGRESS")==2 and relay.count(token)>=4
    assert "FIT_FAILURE 2" in first and "insufficient_consistent_clients" in first
    assert f"RECEIVED {token} forwarded" in first and f"COLLECTED {token}" not in first
    assert f"COLLECTED {token} ['forwarded']" in second
    assert client.count("CONTROL node1 "+token+" forwarded")==1
    assert all("incompatible retained submission" not in p.read_text(errors="replace")
               for p in run.glob("supernode*.log"))
    journal = json.loads((run/"clients/node1/2.json").read_text())
    assert f"REPLAY_ORIGINAL node1 2 {journal['contribution_id']} {journal['digest']}" in client
    assert f"RECONCILED node1 2 {journal['contribution_id']}" in client
    check_models(row,run)
    return row


def check_models(row,run):
    reference = audit(Path("work/loopback-c656037b"))
    actual = row["trajectory"]
    assert len(actual["rounds"])==len(reference["rounds"])==actual["authorized_positions"]==5
    for expected, observed in zip(reference["rounds"],actual["rounds"]):
        assert expected["base"]==observed["base"] and expected["aggregate"]==observed["aggregate"]
    assert len(row["journal"])==25
    assert all(r["receipt_matches"]==1 and r["state"]=="committed" for r in row["journal"])
    ids={json.loads(p.read_text())["contribution_id"] for p in (run/"clients").glob("node*/*.json")}
    assert len(ids)==25


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    directory=Path(sys.argv[1])
    verified=verify_case(directory)
    with (directory/"c3_audit.json").open("x") as out:
        json.dump(verified,out,indent=2)
    print("Verified all five logical rounds",verified["run"])
