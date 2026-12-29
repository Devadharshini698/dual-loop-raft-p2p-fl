"""Single-host native trial launcher. Preserve failed attempts and all child logs."""
import argparse
import hashlib
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
import uuid

from verify_revision11_8b import audit

ROOT = Path("results/revision11/11_8b")


def execute(case, mode, seed, directory, record):
    rounds = 10 if case.startswith("MR") else 5
    command = [sys.executable,"run_loopback_flower_resume.py","--healthy-only","--raft-manifests",
               "--recovery-policy","standard","--peer-seed",str(seed),"--application-seed",str(seed),
               "--port","23860","--study-case",case,"--study-rounds",str(rounds),"--delivery-mode",mode]
    relay = None
    with socket.socket() as guard, (directory/"relay.log").open("w") as log:
        guard.bind(("127.0.0.1",0))
        command.extend(["--refusal-port",str(guard.getsockname()[1])])
        record["args"]=command[1:]
        if mode=="N2" and case!="MR7":
            config = dict(study=case,study_dir=str(directory.resolve()))
            code=("from flowerapp.dual_loop_flower.contribution_transport import run_relay; "
                  f"run_relay(23932,23931,{config!r})")
            relay=subprocess.Popen([sys.executable,"-u","-c",code],stdout=log,stderr=subprocess.STDOUT)
            record["relay_pid"]=relay.pid
        try:
            with (directory/"controller.log").open("w") as output:
                record["exit"]=subprocess.call(command,stdout=output,stderr=subprocess.STDOUT)
        finally:
            if relay:
                if relay.poll() is None:
                    relay.terminate()
                record["relay_exit"]=relay.wait(timeout=10)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("case",choices=["smoke",*[f"MR{i}" for i in range(9)],"C1","C2","C3","C4","C5","C6","C7","C8","C9","C10","C13"])
    parser.add_argument("mode",choices=["N0","N1","N2"])
    parser.add_argument("seed",type=int,choices=range(42,47))
    args=parser.parse_args()
    directory=ROOT/(args.case+"-"+uuid.uuid4().hex[:10])
    directory.mkdir()
    print(directory,flush=True)
    files=[*Path("flowerapp/dual_loop_flower").glob("*.py"),Path("study118b.py"),
           Path("run_loopback_flower_resume.py"),Path("flowerapp/pyproject.toml"),ROOT/"protocol.json"]
    record=dict(vars(args),start=time.time(),sources={p.as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    try:
        execute(args.case,args.mode,args.seed,directory,record)
        run=Path((directory/"controller.log").read_text().splitlines()[0])
        record["run"]=run.name
        for name in ("attempts",args.case):
            path=(directory if name in ("C4","C5") else run)/(name+".json")
            if path.exists():
                record[name]=json.loads(path.read_text())
        record["verification"]=audit(run)
        if args.case.startswith("C") and args.case not in record:
            raise RuntimeError("injection trigger absent")
        if record["exit"] or len(record["verification"]["rounds"])!=(10 if args.case.startswith("MR") else 5):
            raise RuntimeError("incomplete execution")
    except Exception as exc:
        record["failure"]=repr(exc)
        raise
    finally:
        (directory/"record.json").write_text(json.dumps(record,indent=2))


if __name__=="__main__":
    main()
