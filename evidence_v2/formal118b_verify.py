"""Read-only native trial checks. Fail closed on missing or inconsistent evidence."""
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from audit_revision11_8b import inspect


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(report, control):
    require(control["seed"] == report["seed"], "reference seed mismatch")
    require(control["mode"]=="N0" and control["case"]=="smoke", "invalid reference")
    for field in ("aggregate","base","clients","examples"):
        if [r[field] for r in report["trajectory"]["rounds"]] != [
                r[field] for r in control["trajectory"]["rounds"]]:
            raise ValueError("trajectory divergence: "+field)
    require(report["members"] == control["members"], "membership or payload divergence")


def membership(run):
    with closing(sqlite3.connect((run/"healthy.db").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        rows=db.execute("SELECT receipts FROM completed_round ORDER BY round").fetchall()
    members=[[{k:r[k] for k in ("client","samples","digest","contribution_id")}
              for r in json.loads(raw)] for raw, in rows]
    require(len({r["contribution_id"] for group in members for r in group})==25,
            "duplicate or missing contribution")
    return members


def server_pid(log):
    pids=set(re.findall(r"FRAME (\d+) \d+ ack ",log))
    require(len(pids)==1,"unidentified ServerApp")
    return int(pids.pop())


def check_client_crash(run, directory, marker, first, second, members):
    log=(run/"supernode0.log").read_text(errors="replace")
    relay=(directory/"relay.log").read_text()
    frames=re.findall(r"FRAME (\d+) \d+ via_relay \d+ ([a-f0-9]{64})",log)
    require(len(frames)==2 and frames[0][1]==frames[1][1],"missing original replay")
    token=frames[0][1]
    require(int(frames[0][0])==marker["pid"] and frames[1][0]!=frames[0][0]
            and marker["client"]=="node1","client replacement")
    require(log.count("DIRECT_FAILED "+token)==2 and log.count("CONTROL node1 "+token)==1,
            "direct failure/control evidence")
    require(len(re.findall(r"RELAY_INGRESS \d+ "+token,relay))==2 and
            len(re.findall(r"forwarded \d+ "+token,relay))==2,"relay evidence")
    require("RECEIVED "+token+" forwarded" in first and "COLLECTED "+token not in first
            and "COLLECTED "+token+" ['forwarded']" in second,"collection boundary")
    require("FIT_FAILURE 2" in first and "insufficient_consistent_clients" in first
            and all(f"FIT_DEFERRED {i} {i} 1" in first for i in (3,4,5)), "C3 dispatch")
    r=members[1][0]
    require(f"REPLAY_ORIGINAL node1 2 {r['contribution_id']} {r['digest']} {frames[1][0]}" in log,
            "retained identity")
    return int(frames[1][0])


def crash(run,directory,row,logs,events):
    case=row["case"]
    marker=row["trigger"]
    require(marker and marker==json.loads((run/(case+".json")).read_text())
            and marker["point"]==case and marker["round"]==2 and marker["session"]=="healthy"
            and marker["boot"],"missing or invalid trigger")
    first,second=logs
    old,new=map(server_pid,logs)
    require(old!=new,"missing replacement")
    row["servers"]=[old,new]
    if case=="C3":
        row["replacement_client"]=check_client_crash(run,directory,marker,first,second,row["members"])
        return
    require(marker["pid"]==old and marker["client"] is None,"wrong server target")
    two=first.split("[ROUND 2]")[-1]
    require(first.count("[ROUND 2]")==1,"round header")
    tokens={e["token"] for e in events if e["boot"]==marker["boot"]
            and e["logical"]==2 and e["event"]=="CONTRIBUTION_COLLECTED"}
    require(len(tokens)==5 and "configure_evaluate" not in two,"interruption boundary")
    with closing(sqlite3.connect((run/"flower.db").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        tasks=db.execute("SELECT sub_status FROM task ORDER BY finished_at").fetchall()
    require(tasks==[("failed",),("completed",)],"unconfirmed server failure or replacement")
    require("Using initial global parameters provided by strategy" in second,"restore")
    initial=second.split("[ROUND 2]")[0]
    if case=="C9":
        require(set(re.findall(r"RECEIVED ([a-f0-9]{64})",initial))==tokens
                and "COLLECTED " not in initial and "DURABLE_RECEIPTS 2 " in initial,
                "staged membership recovery")
    else:
        require("DURABLE_RECEIPTS 3 " in initial and all(t not in second for t in tokens),
                "duplicate round after save")


def clients(run,row,logs):
    require(len(row["journal"])==25 and all(x["state"]=="committed" and x["receipt_matches"]==1
            for x in row["journal"]),"missing receipt reconciliation")

    for i in range(5):
        name=f"node{i+1}"
        log=(run/f"supernode{i}.log").read_text(errors="replace")
        require("incompatible retained submission" not in log,"speculative journal recurrence")
        for rid,group in enumerate(row["members"],1):
            r=group[i]
            item=json.loads((run/"clients"/name/f"{rid}.json").read_text())
            require(all(item[k]==v for k,v in r.items()) and item["client"]==name and
                    item["receipt_base"]==row["trajectory"]["rounds"][rid-1]["base"] and
                    item["receipt_round"]==rid and item["receipt_session"]=="healthy","journal identity")
            event=f"RECONCILED {name} {rid} {r['contribution_id']} "
            require(log.count(event)==1,"client confirmation missing")
            if row["case"]=="C10" and rid==2:
                run_id=re.search(r"Successfully started run (\d+)",logs[1]).group(1)
                phase=log.split(f"[RUN {run_id}, ROUND 1]",1)[1].split(f"[RUN {run_id}, ROUND 2]")[0]
                require(event in phase and re.search(r"FRAME [0-9]+ [0-9]+ receipt [1-9][0-9]* ",phase.split(event)[0]) and "REPLAY_ORIGINAL" not in log,
                        "C10 reconciliation boundary")


def verify(path,case,mode,seed,reference,slot):
    import durable
    directory=Path(slot["journal"])
    events=durable.read(directory,slot["key"],slot["attempt"])
    require(__debug__,"enable assertions")
    rec=json.loads(path.read_text())
    require((rec["case"],rec["mode"],rec["seed"])==(case,mode,seed),"wrong configuration")
    require(all(sha(Path(k))==v for k,v in rec["sources"].items()),"source drift")
    run=Path("work")/rec["run"]
    require(rec["attempts"]==json.loads((run/"attempts.json").read_text()),"attempt evidence")
    require(json.loads((run/"processes.json").read_text())["processes"],"missing process evidence")
    row=inspect(path)
    require(row["exit"]==0 and not row["error"],"runner failure")
    split=2 if case=="C10" else 1
    expected=[(0,5)] if case=="smoke" else [(0,split),(split,5)]
    require([(a["before"],a["after"]) for a in row["attempts"]]==expected,"durable progression")
    require(row["trajectory"]["authorized_positions"]==5 and len(row["trajectory"]["rounds"])==5,
            "wrong authorization count")
    row["members"]=membership(run)
    logs=[(run/f"study{i}.log").read_text(errors="replace") for i in range(len(expected))]
    if mode=="N2":
        clients(run,row,logs)
        if case!="smoke":
            crash(run,path.parent,row,logs,events)
        else:
            require(logs[0].count("COLLECTED ")==25 and "forwarded" not in logs[0],"healthy route")
        compare(row,reference)
    durable.validate(events,row,logs,directory)
    row["evidence_events"]=len(events)
    files=[*directory.glob("*"),*path.parent.glob("*.log"),path,*run.glob("*.log"),*run.glob("*.json"),
           *run.glob("*.db"),*run.glob("*.db-wal"),*run.glob("state/node[1-5].json"),
           *run.glob("clients/node*/*.json")]
    row["raw_hashes"]={p.as_posix():sha(p) for p in files}
    return row
