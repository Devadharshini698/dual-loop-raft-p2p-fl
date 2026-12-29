"""Independent v2 event validation. Only the offline verifier reads these files."""
from collections import Counter
from datetime import datetime
import json
import re


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(directory,key,attempt):
    check(not list(directory.glob("*.failed")),"writer failure")
    events=[]
    for p in sorted(directory.glob("*.jsonl")):
        data=p.read_bytes()
        check(data.endswith(b"\n"),"empty or torn journal")
        role=None
        for seq,line in enumerate(data.splitlines(),1):
            e=json.loads(line)
            check((e["schema"],e["experiment"],e["attempt"],e["session"],e["outcome"])==
                  (2,key,attempt,"healthy","observed"),"provenance")
            check(p.stem==f"{e['pid']}-{e['boot']}" and e["seq"]==seq,"journal sequence")
            role=role or e["role"]
            check(role==e["role"] and role in ("server","client"),"process role")
            check(datetime.fromisoformat(e["utc"]).utcoffset() is not None and e["ns"]>0,"clock")
            events.append(e)
    check(events,"missing journals")
    return events


def subset(events,event):
    return [e for e in events if e["event"]==event]


def one(events,event):
    items=subset(events,event)
    check(len(items)==1,"expected exactly one "+event)
    return items[0]


def identity(e):
    return tuple(e[k] for k in ("client","contribution_id","digest","samples"))


def termination(events,marker,exit_record,case):
    armed=one(events,"CRASH_INJECTION_ARMED")
    check(armed["point"]==marker["point"]==case and armed["logical"]==marker["round"]==2
          and armed["client"]==marker["client"] and armed["local"]==2,"hook")
    check(armed["role"]==("client" if case=="C3" else "server"),"crash role")
    check(armed["pid"]==marker["pid"] and armed["boot"]==marker["boot"],"target")
    check(exit_record["journal"]==f"{armed['pid']}-{armed['boot']}.jsonl"
          and exit_record["exit"]==86,"unconfirmed process exit")
    check(armed==[e for e in events if e["boot"]==armed["boot"]][-1],"activity after crash")
    return armed


def transport(events,members,partial=False,reload=False):
    expected={m["client"]:m for m in members}
    seen={}
    for name in ("CONTRIBUTION_RECEIVED","CONTRIBUTION_VALIDATED","CONTRIBUTION_COLLECTED"):
        items=subset(events,name)
        ids=set(expected)
        if name=="CONTRIBUTION_COLLECTED":
            if partial:
                ids.remove("node1")
            if reload:
                ids.clear()
        check(len(items)==len(ids) and {e["client"] for e in items}==ids,"invalid "+name)
        check(len({e["token"] for e in items})==len(items),"duplicate token")
        for e in items:
            client=e["client"]
            check(re.fullmatch("[0-9a-f]{64}",e["token"]) and e["route"] in ("direct","forwarded"),"route/token")
            if client in seen:
                last=seen[client]
                check(last["seq"]<e["seq"] and (last["token"],last["route"])==
                      (e["token"],e["route"]),"transport order")
            seen[client]=e
            if name=="CONTRIBUTION_COLLECTED":
                check(identity(e)==identity(expected[client]),"collection mismatch")
    return seen


def phase(events,info,members,mode,kind):
    check(all(e["base"]==info["base"] for e in events if e["event"]!="CRASH_INJECTION_ARMED"),"wrong base")
    if mode=="N2":
        transport(events,members,kind=="partial",kind=="reload")
    else:
        check(not any(e["event"].startswith("CONTRIBUTION_") for e in events),"N0 transport")
    lifecycle=[e for e in events if not e["event"].startswith("CONTRIBUTION_")]
    expected=["MEMBERSHIP_SELECTED","MANIFEST_STAGED","AGGREGATE_COMPUTED","RAFT_AUTHORIZATION_CONFIRMED"]
    if kind=="reload":
        expected=["MANIFEST_RESTORED"]+expected[2:]
    if kind!="C9":
        expected.append("CHECKPOINT_PERSISTED")
    if kind in ("C9","C10"):
        expected.append("CRASH_INJECTION_ARMED")
    if kind=="partial":
        expected=[]
    check(all(e["event"] in ("CONTRIBUTION_RECEIVED","CONTRIBUTION_VALIDATED","CONTRIBUTION_COLLECTED")
              or e in lifecycle for e in events),"unknown collection event")
    check([e["event"] for e in lifecycle]==expected,"incorrect lifecycle")
    if not expected:
        return
    check(events[-len(lifecycle):]==lifecycle,"collection after selection")
    if kind!="reload":
        check(lifecycle[0]["members"]==members,"selected membership")
    for e in lifecycle:
        if e["event"] not in ("MEMBERSHIP_SELECTED","CRASH_INJECTION_ARMED"):
            check(e["manifest"]==info["manifest_sha256"],"manifest mismatch")
    check(one(events,"AGGREGATE_COMPUTED")["aggregate"]==info["aggregate"],"aggregate")
    auth=one(events,"RAFT_AUTHORIZATION_CONFIRMED")
    check([tuple(x) for x in info["positions"]]==[(auth["index"],auth["term"])],"authorization")
    if kind!="C9":
        check(one(events,"CHECKPOINT_PERSISTED")["checkpoint"]==info["journal_sha256"],"checkpoint")


def console(section,events):
    check("configure_evaluate" not in section,"premature evaluation")
    for label in ("COLLECTED","RECEIVED"):
        actual=re.findall(r"\b"+label+r" (\S+)",section)
        recorded=[e["token"] for e in subset(events,"CONTRIBUTION_"+label)]
        check(not (Counter(actual)-Counter(recorded)),"contradictory console "+label)


def participants(events,row):
    clients=[e for e in events if e["role"]=="client"]
    submissions=subset(clients,"CLIENT_SUBMITTED")
    received=subset(events,"CONTRIBUTION_RECEIVED")
    key=lambda e:(e["logical"],e["local"],e["client"],e["token"],e["base"])
    check(Counter(map(key,submissions))==Counter(map(key,received)),"client/transport mismatch")
    check(len(subset(clients,"RECEIPT_RECONCILED"))==(25 if row["mode"]=="N2" else 0),"receipts")
    for e in clients:
        if e["event"]=="CRASH_INJECTION_ARMED":
            continue
        check(e["event"] in ("CLIENT_SUBMITTED","RECEIPT_RECONCILED"),"unexpected client event")
        i=e["logical"]-1
        check(0<=i<5 and e["base"]==row["trajectory"]["rounds"][i]["base"],"client base")
        check(identity(e) in map(identity,row["members"][i]),"client identity")
    reconciled=subset(clients,"RECEIPT_RECONCILED")
    check(len({e["contribution_id"] for e in reconciled})==len(reconciled),"duplicate reconciliation")


def process(events,row,logs):
    server=[e for e in events if e["role"]=="server"]
    start=one(server,"SERVER_STARTED")
    case=row["case"]
    fault=case!="smoke"
    offset=2 if case=="C10" else 1
    boots=[start["boot"]]
    if fault:
        recovery=one(server,"RECOVERY_STARTED")
        end=one(server,"RECOVERY_COMPLETED")
        boots.append(recovery["boot"])
        check(boots[0]!=boots[1] and start["pid"]!=recovery["pid"],"replacement identity")
        check(recovery["logical"]==end["restored"]==offset and end["logical"]==offset+1
              and end["boot"]==boots[1] and end["manifest"]==row["trajectory"]["rounds"][offset]["manifest_sha256"],
              "recovery position")
        check([start["pid"],recovery["pid"]]==row["servers"],"server PID mismatch")
    check(len(subset(server,"RECOVERY_COMPLETED"))==len(subset(server,"RECOVERY_STARTED"))==int(fault),"recoveries")
    check({e["boot"] for e in server}==set(boots),"unexpected server")
    for i,boot in enumerate(boots):
        group=[e for e in server if e["boot"]==boot]
        begin=offset if i else 0
        last=2 if fault and not i else 5
        check(group[0]["event"]==("RECOVERY_STARTED" if i else "SERVER_STARTED")
              and group[0]["logical"]==begin and group[0]["local"]==0,"start")
        steps=[e for e in group[1:] if e["event"]!="RECOVERY_COMPLETED"]
        check([e["logical"] for e in steps]==sorted(e["logical"] for e in steps)
              and all(begin<e["logical"]<=last and e["local"]==e["logical"]-begin for e in steps),"round")
        if i:
            check(end["seq"]==one([e for e in steps if e["logical"]==begin+1],"CHECKPOINT_PERSISTED")["seq"]+1,
                  "recovery before checkpoint")
        for rid in range(begin+1,last+1):
            segment=[e for e in steps if e["logical"]==rid]
            kind=("partial" if case=="C3" else case) if fault and i==0 and rid==2 else "normal"
            if i and rid==2 and case=="C9":
                kind="reload"
            phase(segment,row["trajectory"]["rounds"][rid-1],row["members"][rid-1],row["mode"],kind)


def validate(events,row,logs,directory):
    check(not any("EVIDENCE_WRITE_FAILED" in log for log in logs),"reported write failure")
    participants(events,row)
    process(events,row,logs)
    if row["mode"]=="N2":
        for i,log in enumerate(logs):
            boot=one(events,"SERVER_STARTED" if not i else "RECOVERY_STARTED")["boot"]
            group=[e for e in events if e["boot"]==boot]
            for label in ("COLLECTED","RECEIVED"):
                observed=re.findall(r"\b"+label+r" (\S+)",log)
                recorded=[e["token"] for e in subset(group,"CONTRIBUTION_"+label)]
                check(not (Counter(observed)-Counter(recorded)),"unexpected console token")
    for e in subset(events,"CONTRIBUTION_RECEIVED"):
        expected="forwarded" if row["case"]=="C3" and e["logical"]==2 and e["client"]=="node1" else "direct"
        check(e["route"]==expected,"route conflict")
    if row["case"]=="smoke":
        check(not subset(events,"CRASH_INJECTION_ARMED"),"unexpected crash")
        return
    marker=row["trigger"]
    armed=termination(events,marker,json.loads((directory/"exit.json").read_text()),row["case"])
    if row["case"]=="C3":
        submitted=subset(events,"CLIENT_SUBMITTED")
        peers=[e for e in submitted if e["client"]=="node1" and e["logical"]==2]
        check(len(peers)==2 and {e["pid"] for e in peers}=={marker["pid"],row["replacement_client"]}
              and len({e["boot"] for e in peers})==2 and len({e["token"] for e in peers})==1,"client replay")
    if row["case"] in ("C9","C10"):
        check(armed["boot"]==one(events,"SERVER_STARTED")["boot"],"replacement crash")
        segment=[e for e in events if e["boot"]==armed["boot"] and e["logical"]==2]
        console(logs[0].split("[ROUND 2]")[-1],segment)

