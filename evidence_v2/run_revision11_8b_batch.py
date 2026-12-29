"""Sequential Windows batch. Every started slot is write-once."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

from formal118b_plan import PLAN, ROOT, frozen, ports, preflight, save, sha
from formal118b_stats import rows, summary
from formal118b_verify import require, verify


def event(row,state,**details):
    item=dict(row,state=state,timestamp=time.time(),**details)
    with (Path(row["journal"]).parents[1]/"progress.jsonl").open("a") as stream:
        stream.write(json.dumps(item)+"\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(row["key"],state,details,flush=True)


def progress(log):
    lines=log.read_text(errors="replace").splitlines()
    if not lines:
        return "launching"
    trial=Path(lines[0])
    controller=trial/"controller.log"
    if not controller.exists():
        return str(trial)
    lines=controller.read_text(errors="replace").splitlines()
    if not lines:
        return "controller startup"
    run=Path(lines[0])
    for study in ("study1.log","study0.log"):
        file=run/study
        if file.exists():
            tail=file.read_text(errors="replace").splitlines()
            age=int(time.time()-file.stat().st_mtime)
            return f"{run.name} {study} last output {age}s ago "+(tail[-1][:110] if tail else "starting")
    return run.name+" starting peers and workers"


def launch(row,directory):
    log=directory/"launcher.log"
    command=[sys.executable,"-u","run_revision11_8b.py",row["case"],row["mode"],str(row["seed"])]
    with log.open("x") as stream:
        env=dict(os.environ,EVIDENCE_V2_KEY=row["key"],EVIDENCE_V2_ATTEMPT=row["attempt"],
                 EVIDENCE_V2_PATH=str(Path(row["journal"]).resolve()))
        child=subprocess.Popen(command,env=env,stdout=stream,stderr=subprocess.STDOUT)
        event(row,"running",pid=child.pid)
        try:
            while child.poll() is None:
                try:
                    child.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    event(row,"running",elapsed=int(time.time()-row["start"]),last=progress(log))
        except KeyboardInterrupt:
            # The console sends Ctrl+C to the foreground process group.
            row["state"]="interrupted"
            child.wait(timeout=30)
            raise
    row["child_exit"]=child.returncode
    raw=Path(log.read_text(errors="replace").splitlines()[0])
    require(raw.parent==ROOT.parent and raw.name.startswith(row["case"]+"-"),"invalid raw directory")
    row["raw"]=raw.as_posix()
    return raw/"record.json"


def validate(row,path):
    record=json.loads(path.read_text())
    row["run"]=record.get("run")
    attempts=record.get("attempts",[])
    for key,a in zip(("initial_s","resubmission_s"),attempts):
        row[key]=a["seconds"]
    row["completed"]=bool(attempts and attempts[-1]["after"]==5)
    fault=row["case"]!="smoke"
    if row["child_exit"] or record.get("failure"):
        text=(path.parent/"controller.log").read_text(errors="replace")
        row["state"]="timeout" if "TimeoutExpired" in text or "TimeoutError" in text else "unexpected_failure"
        if attempts and not row["completed"] and row["state"]!="timeout":
            from verify_revision11_8b import audit
            run=Path("work")/record["run"]
            logs=" ".join(p.read_text(errors="replace") for p in run.glob("study*.log"))
            if "insufficient_consistent_clients" in logs and "FIT_FAILURE" not in logs:
                partial=audit(run)
                if len(partial["rounds"])==partial["authorized_positions"]==attempts[-1]["after"]:
                    row["state"]="safe_rejection"
        if fault and attempts and not record.get(row["case"]):
            row["state"]="missing_trigger"
        raise RuntimeError(str(record.get("failure"))+" "+text[-350:])
    row["state"]="failed_verification"
    if fault and not record.get(row["case"]):
        row["state"]="missing_trigger"
        raise ValueError("inconclusive: missing trigger")
    reference=None
    if row["mode"]=="N2":
        prefix="dev-" if row["key"].startswith("dev-") else ""
        control=Path(row["journal"]).parents[1]/f"{prefix}{row['seed']}-smoke-N0"
        ref=json.loads((control/"result.json").read_text())
        require(ref["state"]=="verified" and sha(control/"verification.json")==ref["verification_sha256"],
                "unverified healthy control")
        reference=json.loads((control/"verification.json").read_text())
    report=verify(path,row["case"],row["mode"],row["seed"],reference,row)
    row["confirmed"]=sum(x["receipt_matches"] for x in report["journal"])
    return report


def trial(slot,root=ROOT):
    directory=root/slot["key"]
    directory.mkdir()
    row=dict(slot,attempt=uuid.uuid4().hex,start=time.time(),state="unexpected_failure")
    row["journal"]=(directory/"events").as_posix()
    Path(row["journal"]).mkdir()
    save(directory/"started.json",row)
    try:
        path=launch(row,directory)
        row["state"]="failed_verification"
        frozen()
        report=validate(row,path)
        save(directory/"verification.json",report)
        row["verification_sha256"]=sha(directory/"verification.json")
        row["state"]="verified"
    except KeyboardInterrupt:
        row["state"]="interrupted"
        raise
    except Exception as exc:
        row["error"]=repr(exc)
        row["divergence"]=int("divergence" in str(exc))
        if row["state"]=="failed_verification":
            import traceback
            row["trace"]=traceback.format_exc()
            row["integrity_violation"]=None
            row["duplicate_application"]=None
        raise
    finally:
        row["total_s"]=time.time()-row["start"]
        save(directory/"result.json",row)
        event(row,row["state"],elapsed=round(row["total_s"],2))


def remaining(records,resume,root=ROOT):
    pending=[]
    for row in records:
        if row["state"]=="never_started":
            pending.append(row)
            continue
        require(resume,"existing cohort: use --resume")
        require(row["state"]=="verified" and not pending,"stopped slot requires review: "+row["key"])
        require(sha(root/row["key"]/"verification.json")==row["verification_sha256"],"changed verification")
        report=json.loads((root/row["key"]/"verification.json").read_text())
        for name,expected in report.get("raw_hashes",{}).items():
            require(sha(Path(name))==expected,"raw evidence changed: "+name)
    return pending


def run(resume):
    preflight()
    require((ROOT/"qualified.json").is_file(),"verification and development required")
    gate=json.loads((ROOT/"qualified.json").read_text())
    require(gate["manifest"]==sha(ROOT/"manifest.json") and gate["development"]=="passed","qualification drift")
    for key,digest in gate["reports"].items():
        require(sha(ROOT.parent/gate["folder"]/key/"verification.json")==digest,"development drift")
    pending=remaining(list(rows()),resume)
    for index,slot in enumerate(pending,len(PLAN)-len(pending)+1):
        frozen()
        ports()
        print(f"{index}/{len(PLAN)} {ROOT/slot['key']} remaining after trial {len(PLAN)-index}",flush=True)
        try:
            trial(slot)
        finally:
            summary()


def development():
    preflight()
    root=ROOT.parent/("development-"+uuid.uuid4().hex)
    root.mkdir()
    print(root,flush=True)
    for i in (0,3):
        trial(dict(PLAN[i],key="dev-"+PLAN[i]["key"]),root)


    print("Development checks passed",root,flush=True)


def main():
    parser=argparse.ArgumentParser()
    options=parser.add_mutually_exclusive_group(required=True)
    for action in ("plan","preflight","execute","resume","summary","monitor","development"):
        options.add_argument("--"+action,action="store_true")
    args=parser.parse_args()
    if args.plan:
        for i,row in enumerate(PLAN,1):
            print(i,row["key"])
        return
    if args.monitor:
        ledger=ROOT/"progress.jsonl"
        if not ledger.exists():
            print("No trial started")
            return
        last=json.loads(ledger.read_text().splitlines()[-1])
        print(last, "seconds since update", int(time.time()-last["timestamp"]))
        return
    if args.preflight:
        return preflight()
    import msvcrt
    with (ROOT/"batch.lock").open("a+b") as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        if args.summary:
            return summary()
        if args.development:
            return development()
        run(args.resume)


if __name__=="__main__":
    main()
