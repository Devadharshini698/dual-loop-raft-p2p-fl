"""Collect retained prototype evidence, distinguishing external runs from local verification."""
import hashlib
import json
from pathlib import Path
from verify_revision11_8a_checkpoint import verify

RUNS = {"N0":"51c31441","N1":"a53e42d4","N2":"762d8d27","N1-blocked-1":"17ce0489",
        "N1-blocked-2":"d7c575aa","N2-blocked-1":"312dd8e4","N2-blocked-2":"c24e6388"}


def inspect(mode, suffix):
    root = Path("work") / ("loopback-"+suffix)
    evidence = verify(root/"healthy.db")
    log = (root/"healthy.log").read_text(encoding="utf8",errors="replace")
    files = [root/"healthy.log",root/"healthy.db",*sorted((root/"state").glob("node[1-5].json"))]
    prefixes = {}
    for p in files[2:]:
        state=json.loads(p.read_text())
        committed=state["log"][:state["commit_index"]+1]
        prefixes[p.stem]=[(i,t,v) for i,(t,v) in enumerate(committed)
                          if isinstance(v,dict) and v.get("type")=="flower_round"]
    return dict(mode=mode,external_run=root.as_posix(),checkpoint=evidence,committed=prefixes,
                insufficient="insufficient_consistent_clients" in log,
                out_of_order="round_out_of_order" in log,
                file_hashes={p.as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files})


if __name__=="__main__":
    target=Path("results/revision11/11_8a/external_reconstruction.json")
    records=[inspect(k,v) for k,v in RUNS.items()]
    with target.open("x") as out:
        json.dump(records,out,indent=2)
