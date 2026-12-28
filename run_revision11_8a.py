"""Controlled two-round local transport trials. Run sequentially."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import uuid


def trial(case):
    root = Path("results/revision11/11_8a") / (case+"-"+uuid.uuid4().hex[:8])
    root.mkdir(parents=True)
    print(root, flush=True)
    mode = case[:2]
    command = [sys.executable, "run_loopback_flower_resume.py", "--healthy-only",
               "--raft-manifests", "--peer-seed", "42", "--port", "23860",
               "--recovery-policy", "standard", "--delivery-mode", mode]
    with socket.socket() as guard, (root/"relay.log").open("w") as log:
        guard.bind(("127.0.0.1",0))
        if case.endswith(("blocked","unavailable")):
            command.extend(["--blocked-client","node1","--refusal-port",str(guard.getsockname()[1])])
        if case.endswith(("lost","race")):
            command.extend(["--delivery-fault",case.split("-")[1]])
        relay = None
        if mode == "N2" and not case.endswith("unavailable"):
            relay = subprocess.Popen([sys.executable,"-u","-c",
                    "from flowerapp.dual_loop_flower.contribution_transport import run_relay; run_relay(23932,23931)"],
                    stdout=log,stderr=subprocess.STDOUT)
        files = list(Path("flowerapp/dual_loop_flower").glob("*.py")) + [
            Path("flowerapp/pyproject.toml"), Path(__file__).relative_to(Path.cwd()), Path(command[1])]
        info = dict(command=command,relay_pid=relay.pid if relay else None,
                    hashes={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in files})
        try:
            with (root/"controller.log").open("w") as out:
                info["exit"] = subprocess.call(command,stdout=out,stderr=subprocess.STDOUT)
        finally:
            if relay:
                relay.terminate()
                info["relay_exit"] = relay.wait(timeout=10)
            (root/"run.json").write_text(json.dumps(info,indent=2))
        return info["exit"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=["N0","N1","N2","N1-blocked","N2-blocked","N2-race","N2-lost","N2-unavailable"])
    sys.exit(trial(parser.parse_args().case))
