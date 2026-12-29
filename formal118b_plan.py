"""Immutable protocol and portable evaluation source archive."""
import importlib.metadata
import json
import platform
import socket
import subprocess
import sys
import time
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from formal118b_verify import require, sha

ROOT=Path("results/revision11/11_8b/formal_evaluation")
ARMS=[("smoke","N0"),("smoke","N2"),("C3","N2"),("C9","N2"),("C10","N2")]
PLAN=[dict(case=c,mode=m,seed=s,key=f"{s}-{c}-{m}") for s in range(42,47) for c,m in ARMS]


def git(*args):
    return subprocess.check_output(["git",*args],text=True).strip()


def sources():
    files=[p for folder in ("src","physical_testbed","flowerapp/dual_loop_flower")
           for p in Path(folder).rglob("*.py")]
    files.extend(Path(".").glob("*.py"))
    files.extend([Path("flowerapp/pyproject.toml"),ROOT.parent/"protocol.json",
                  ROOT.parent/"amendment_1.json",Path("docs/REVISION_11_8B_EXPERIMENTAL_PROTOCOL.md"),
                  ROOT/"plan.json",ROOT/"amendment_2.json"])
    return {p.as_posix():sha(p) for p in sorted(files)}


def environment():
    return dict(python=platform.python_version(),os=platform.platform(),
                packages={n:importlib.metadata.version(n) for n in ("flwr","grpcio","numpy","pytest")})


def save(path,value):
    with path.open("x",encoding="utf8") as stream:
        json.dump(value,stream,indent=2,allow_nan=False)


def freeze():
    ROOT.mkdir(parents=True)
    save(ROOT/"plan.json",PLAN)
    save(ROOT/"amendment_2.json",dict(utc_epoch=time.time(),order="seed then N0 N2 C3 C9 C10",
         rationale="Fresh per-seed five-round N0 and N2 controls isolate application transport.",
         membership=5,examples_each=90,rounds=5,policy="standard",tolerance=0,
         trigger_round=2,seeds=list(range(42,47)),restart_budget=1,deadlines=[600,300],
         exclusion="Development runs only. Preserve all formal attempts. Stop on any failed check."))
    files=sources()
    archive=ROOT/"source.zip"
    with ZipFile(archive,"x",ZIP_DEFLATED) as z:
        for name in files:
            z.write(name,name)
    save(ROOT/"manifest.json",dict(head=git("rev-parse","HEAD"),environment=environment(),
         changes=git("status","--short","--untracked-files=normal").splitlines(),
         files=files,archive=sha(archive),runner="run_revision11_8b.py",plan=PLAN))


def frozen():
    manifest=json.loads((ROOT/"manifest.json").read_text())
    require(manifest["head"]==git("rev-parse","HEAD"),"HEAD drift")
    require(manifest["files"]==sources() and manifest["archive"]==sha(ROOT/"source.zip"),"source or protocol drift")
    require(manifest["environment"]==environment() and manifest["plan"]==PLAN,"environment or matrix drift")


def ports():
    for port in [23860,*range(23880,23885),23931,23932,*range(23960,23965)]:
        kind=socket.SOCK_DGRAM if port>=23960 else socket.SOCK_STREAM
        with socket.socket(type=kind) as sock:
            sock.bind(("127.0.0.1",port))


def preflight():
    import grpc, flwr, numpy, pytest
    require(__debug__ and sys.prefix!=sys.base_prefix,"use the project virtual environment")
    require(environment()["packages"]==dict(flwr="1.40.0",grpcio="1.84.0",numpy="2.5.4",pytest="9.1.1")
            and platform.python_version()=="3.12.10","environment mismatch")
    for name in ("flwr","flower-superlink","flower-supernode","flwr-clientapp","flwr-serverapp"):
        require(Path(sys.executable).with_name(name+".exe").is_file(),"missing "+name)
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        probe=Path(tmp)/"probe"
        probe.write_text("ok")
        require(probe.read_text()=="ok","temp round trip")
    frozen()
    ports()
    print("Source, protocol, environment, workers and port checks passed",flush=True)
