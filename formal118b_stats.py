"""Descriptive statistics for the fixed 25 slots, including incomplete attempts."""
import csv
import json
import math
import statistics
import time
from pathlib import Path

from formal118b_plan import ROOT, PLAN, ARMS, save, sha


def interval(k,n):
    if not n:
        return None
    z=1.959963984540054
    p=k/n
    center=(p+z*z/(2*n))/(1+z*z/n)
    delta=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return [max(0,center-delta),min(1,center+delta)]


def describe(values):
    if not values:
        return dict(n=0)
    return dict(n=len(values),mean=statistics.mean(values),median=statistics.median(values),
                minimum=min(values),maximum=max(values),
                sample_sd=statistics.stdev(values) if len(values)>1 else None)


def rows(root=ROOT):
    for slot in PLAN:
        directory=root/slot["key"]
        result=directory/"result.json"
        if result.exists():
            yield json.loads(result.read_text())
        else:
            yield dict(slot,state="interrupted" if directory.exists() else "never_started")


def aggregate(case,mode,records):
    group=[r for r in records if (r["case"],r["mode"])==(case,mode)]
    started=[r for r in group if r["state"]!="never_started"]
    passed=[r for r in group if r["state"]=="verified"]
    counts={s:sum(r["state"]==s for r in started) for s in
            ("safe_rejection","unexpected_failure","timeout","missing_trigger","interrupted","failed_verification")}
    result=dict(case=case,mode=mode,planned=len(group),attempted=len(started),verified=len(passed),
                completed=sum(r.get("completed",False) for r in started),**counts)
    if case!="smoke":
        result.update(recovered=len(passed),wilson95=interval(len(passed),len(started)))
    for key in ("duplicate_application","integrity_violation","divergence"):
        result[key]=sum(r.get(key,0) for r in started) if started and all(r["state"]=="verified" for r in started) else None
    result["observed_divergences"]=sum(r.get("divergence",0) for r in started)
    result["confirmed_receipts"]=sum(r.get("confirmed",0) for r in passed)
    result["matched_rounds"]=5*len(passed) if mode=="N2" else None
    for key in ("total_s","initial_s","resubmission_s"):
        result[key]=describe([r[key] for r in started if key in r])
    result["failure_to_recovery_s"]=None
    return result


def summary():
    records=list(rows())
    table=[aggregate(c,m,records) for c,m in ARMS]
    target=ROOT/("summary-"+str(time.time_ns()))
    target.mkdir()
    save(target/"summary.json",dict(cases=table,trials=records))
    flat=[{k:v for k,v in row.items() if not isinstance(v,dict)} for row in table]
    for item,row in zip(flat,table):
        for key,value in row.items():
            if isinstance(value,dict):
                item.update({key+"_"+k:v for k,v in value.items()})
    with (target/"summary.csv").open("x",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=sorted(set().union(*flat)))
        writer.writeheader()
        writer.writerows(flat)
    save(target/"checksums.json",{p.relative_to(ROOT).as_posix():sha(p) for p in ROOT.rglob("*")
                                  if p.is_file() and p.name!="batch.lock"})
    print(target,[(r["case"],r["mode"],r["verified"],r["attempted"]) for r in table])
