"""Read-only retrospective C9 audit. SQLite opens disposable copies including WAL."""
from collections import Counter
from contextlib import closing
from pathlib import Path
import gc
import hashlib
import json
import re
import shutil
import sqlite3
import uuid

from evidence_v2 import durable as checks
from evidence_v2.build import check, sha
from verify_revision11_8b import audit
from verify_revision11_8a_checkpoint import check_round

BASE = Path("results/revision11/11_8b")
EV = Path("work/ev2")
DEV = EV / BASE / "development-b72e2d39fd45499dbb6d734d7fe893e4"
SLOT = DEV / "dev-42-C9-N2"
RUN = EV / "work/loopback-636b54c3"
RAW = EV / BASE / "C9-8b062dbd8a"
V1 = Path("work/loopback-bd23b5a5")
CONTROL = DEV / "dev-42-smoke-N0"
LOG = BASE / "instrumentation_v2/86897894c7dd49179a7e9e51fc699815.txt"


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def hashes():
    roots = [DEV, RAW, RUN, V1, BASE/"C9-71f4eeaa47", EV/"work/loopback-c312d926"]
    paths = [p for r in roots for p in r.rglob("*") if p.is_file()]
    return {p.as_posix():sha(p) for p in [LOG,*sorted(paths)]}


def copied(source, target):
    target.mkdir()
    for p in source.glob("*.db*"):
        if not p.name.endswith("-shm"):
            shutil.copyfile(p,target/p.name)
    shutil.copytree(source/"state",target/"state")
    return audit(target)


def databases(tmp):
    result = copied(RUN,tmp/"failed")
    prior = copied(V1,tmp/"prior")
    reference = copied(EV/"work/loopback-c312d926",tmp/"control")
    assert len(result["rounds"]) == result["authorized_positions"] == 3
    for other in [prior,reference]:
        assert len(other["rounds"]) == 5
        for i,info in enumerate(other["rounds"]):
            assert info["aggregate"] == reference["rounds"][i]["aggregate"]
            if i < 3:
                assert info["aggregate"] == result["rounds"][i]["aggregate"]
    with closing(sqlite3.connect(tmp/"failed/healthy.db")) as db:
        assert db.execute("select count(*) from checkpoint").fetchone()==(1,)
        stages = db.execute("select round,manifest from staged_round order by round").fetchall()
        assert [r for r,_ in stages]==[1,2,3]
        assert sorted([read(p) for p in (RUN/"inbox").glob("*.json")],key=lambda m:m["round"])==[
            json.loads(m) for _,m in stages]
        receipts = [json.loads(x[0]) for x in db.execute("select receipts from completed_round order by round")]
    with closing(sqlite3.connect(tmp/"failed/flower.db")) as db:
        tasks = db.execute("select run_id,sub_status,details from task order by finished_at").fetchall()
    assert [x[1] for x in tasks]==["failed","completed"]
    return result,receipts,[(str(i%2**64),s,d) for i,s,d in tasks]


def packet(row,status):
    """Serialize the two documented client paths with the actual retained tensors."""
    node=row["client"]
    metrics=dict(node_id=node,raft_term=status.get("term",-1),raft_voter_id=status.get("node_id",""),
                 raft_leader=status.get("leader_id",""),raft_boot_id=status.get("boot_id",-1),
                 contributor_id=node,**{k:row[k] for k in ("receipt_session","receipt_round","receipt_base")})
    body=dict(version=1,metrics=metrics,count=row["samples"],tensors=row["tensors"])
    encode=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    token=hashlib.sha256(encode(body)).hexdigest()
    return token,len(encode(dict(route="direct",token=token,body=body)))+4


def clients(receipts,members,events):
    assert len(list((RUN/"clients").glob("*/*.json")))==20
    timeline={}
    for i in range(1,5):
        records=[]
        for j in range(5):
            node=f"node{j+1}"
            row=read(RUN/"clients"/node/f"{i}.json")
            assert checks.identity(row)==checks.identity(members[i-1][j])
            assert row["state"]==("pending" if i==4 else "committed")
            if i<4:
                assert row["tensors"]==receipts[i-1][j]["tensors"]
            history=[json.loads(x) for x in (RUN/f"runs/demo/{node}.jsonl").read_text().splitlines()]
            submits=[e for e in events if e["event"]=="CLIENT_SUBMITTED" and e["logical"]==i and e["client"]==node]
            assert len(submits)==(2 if i==2 else 1)
            for submit in submits:
                timeline[(i,node,submit["local"])]=wire(history,row,submit,j)
            records.append(row)
        check_round(records,"healthy",i,records[0]["receipt_base"])
    assert len([x for x in timeline.values() if x["fallback"]])==1 and timeline[4,"node5",3]["fallback"]
    return list(timeline.values())


def wire(history,row,e,j):
    updates=[x for x in history if x["event"]=="status"]
    prev=max(x["utc"] for x in updates if x["utc"]<=e["utc"])
    nxt=min(x["utc"] for x in updates if x["utc"]>e["utc"])
    nearby=[x for x in updates if x["utc"] in (prev,nxt)]
    assert {(x["term"],x["leader_id"],x["boot_id"]) for x in nearby}=={(1,"node1",1)}
    normal,empty=packet(row,nearby[0]),packet(row,{})
    log=(RUN/f"supernode{j}.log").read_text(errors="replace")
    token=e["token"]
    assert token in (normal[0],empty[0])
    match=re.search(fr"FRAME {e['pid']} (\d+) direct (\d+) {token}",log)
    assert match and int(match[2])==(empty if token==empty[0] else normal)[1]
    assert f"CONTROL {e['client']} {token} direct" in log
    return dict(node=e["client"],logical=e["logical"],local=e["local"],token=token,bytes=int(match[2]),
                fallback=token==empty[0],status_before=prev,submission=e["utc"],status_after=nxt)


def boundary(events,result,members,logs):
    marker=read(RUN/"C9.json")
    observed=read(SLOT/"events/exit.json")
    armed=checks.termination(events,marker,observed,"C9")
    start=checks.one(events,"SERVER_STARTED")
    restart=checks.one(events,"RECOVERY_STARTED")
    assert armed["boot"]==start["boot"]!=restart["boot"] and restart["logical"]==1
    assert checks.one(events,"RECOVERY_COMPLETED")["boot"]==restart["boot"]
    for idx,(worker,phases) in enumerate([(start,[(1,"normal"),(2,"C9")]),(restart,[(2,"reload"),(3,"normal")])]):
        for rid,kind in phases:
            group=[e for e in events if e["boot"]==worker["boot"] and e["logical"]==rid
                   and e["event"]!="RECOVERY_COMPLETED"]
            assert all(e["local"]==rid-idx for e in group)
            checks.phase(group,result["rounds"][rid-1],members[rid-1],"N2",kind)
            if kind=="C9":
                checks.console(logs[0].split("[ROUND 2]")[-1],group)
                original=group
    rejected=[e for e in events if e["logical"]==4 and e["role"]=="server"]
    assert all(e["boot"]==restart["boot"] and e["local"]==3 for e in rejected)
    assert len(rejected)==15 and max(e["logical"] for e in events)==4
    checks.transport(rejected,members[3])
    assert len(checks.subset(events,"RECEIPT_RECONCILED"))==15
    done=checks.subset(events,"RECEIPT_RECONCILED")
    assert sorted(map(checks.identity,done))==sorted(checks.identity(m) for g in members[:3] for m in g)
    assert Counter((e["logical"],e["local"],e["token"]) for e in checks.subset(events,"CLIENT_SUBMITTED"))==Counter(
        (e["logical"],e["local"],e["token"]) for e in checks.subset(events,"CONTRIBUTION_RECEIVED"))
    return dict(marker=marker,observed=observed,replacement=restart,original=original)


def timing(events,logs):
    observations=[]
    for event in checks.subset(events,"CONTRIBUTION_RECEIVED"):
        token=event["token"]
        fit=next(e for e in events if e["event"]=="CLIENT_SUBMITTED" and e["token"]==token
                 and e["local"]==event["local"] and e["logical"]==event["logical"])
        log=(RUN/f"supernode{int(fit['client'][-1])-1}.log").read_text()
        sent=int(re.search(fr"FRAME {fit['pid']} (\d+) direct \d+ {token}",log)[1])
        ack=int(re.search(fr"FRAME {event['pid']} (\d+) ack \d+ {token}",logs)[1])
        observations.append(dict(client=fit["client"],round=fit["logical"],pid=event["pid"],
                                 send_to_ack_send_ms=(ack-sent)/1e6,submitted_to_send_ms=(sent-fit["ns"])/1e6))
    return observations


def main(tmp):
    check()
    record=read(RAW/"record.json")
    assert all(sha(EV/p)==v for p,v in record["sources"].items())
    assert record["attempts"]==read(RUN/"attempts.json")
    assert record["C9"]==read(RUN/"C9.json")
    assert [(x["before"],x["after"]) for x in record["attempts"]]==[(0,1),(1,3)]
    trial=read(SLOT/"result.json")
    events=checks.read(SLOT/"events",trial["key"],trial["attempt"])
    logs=[(RUN/f"study{i}.log").read_text(errors="replace") for i in range(2)]
    assert "insufficient_consistent_clients" in logs[1] and "FIT_DEFERRED 4 5 3" in logs[1]
    assert "(3, 4)" in logs[1] and logs[1].count("aggregate_fit: received 5 results and 0 failures")==3
    all_logs="".join(p.read_text(errors="replace") for p in RUN.glob("*.log"))
    assert not re.search("EVIDENCE_WRITE_FAILED|DIRECT_FAILED|FIT_FAILURE|incompatible retained|WinError|Traceback",all_logs)
    result,receipts,tasks=databases(tmp)
    assert all(task[0] in log for task,log in zip(tasks,logs))
    assert sha(CONTROL/"verification.json")==read(CONTROL/"result.json")["verification_sha256"]
    members=read(CONTROL/"verification.json")["members"]
    return dict(trajectory=result,tasks=tasks,attempts=record["attempts"],run=record["run"],attempt=trial["attempt"],
                counts=dict(Counter(e["event"] for e in events)),wire=clients(receipts,members,events),
                crash=boundary(events,result,members,logs),timing=timing(events,"".join(logs)),
                outcome="C9 restored, safe rejection at logical 4, liveness failed")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    before=hashes()
    scratch=Path("work")/("audit-"+uuid.uuid4().hex)
    scratch.mkdir()
    try:
        report=main(scratch)
    finally:
        gc.collect()  # Release SQLite references in the frozen checkpoint verifier.
        shutil.rmtree(scratch)
    assert before==hashes()
    report["inputs"]=before
    print(json.dumps(report,indent=2))

