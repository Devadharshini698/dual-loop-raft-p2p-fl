"""Optional Linux Mininet pilot using the repository UDP Raft node adapter."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
import uuid


def config(folder, hosts):
    nodes = [dict(node_id=h.name,host=h.IP(),raft_port=7100+i,flower_partition=i,
                  data_interface=h.defaultIntf().name) for i,h in enumerate(hosts)]
    path = folder/"lab.json"
    path.write_text(json.dumps(dict(cluster_id="mininet",nodes=nodes,
                                   state_root=str(folder/"state"),evidence_root=str(folder))))
    return path


def run(seed, count):
    from mininet.net import Mininet
    from mininet.node import OVSBridge
    from mininet.link import TCLink

    folder = Path("results/mininet")/uuid.uuid4().hex
    folder.mkdir(parents=True)
    net = Mininet(controller=None,switch=OVSBridge,link=TCLink,build=False)
    children = []
    try:
        switch = net.addSwitch("s1")
        hosts = [net.addHost(f"h{i+1}") for i in range(count)]
        for host in hosts:
            net.addLink(host,switch,delay="5ms")
        net.build()
        net.start()
        path = config(folder,hosts)
        for host in hosts:
            args = [sys.executable,"-m","physical_testbed.node","--config",str(path),
                    "--node-id",host.name,"--run-id","pilot","--seed",str(seed),"--duration","15"]
            children.append(host.popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT))
        inject(folder,hosts)
        from experiment_artifacts import provenance, sidecar
        sidecar(folder/"events.json", provenance("mininet", seed, dict(peers=count, delay="5ms",
                duration=15), "Mininet tc-netem", "Monotonic timestamps and observed qdisc settings"))
        if any(p.wait(timeout=25) for p in children):
            raise RuntimeError("a Mininet peer exited unsuccessfully")
        print(folder)
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        net.stop()


def inject(folder,hosts):
    time.sleep(5)
    if not all((folder/"pilot"/f"status-{h.name}.json").is_file() for h in hosts):
        raise RuntimeError("missing peer status before injection")
    interface = hosts[0].defaultIntf()
    events = []
    for delay,jitter,loss in [("80ms","20ms",15),("5ms","1ms",0)]:
        interface.config(delay=delay,jitter=jitter,loss=loss)
        status = hosts[0].cmd("tc qdisc show dev "+interface.name)
        if "netem" not in status:
            raise RuntimeError(status)
        events.append(dict(at=time.monotonic(),qdisc=status))
        time.sleep(3)
    (folder/"events.json").write_text(json.dumps(events))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--peers",type=int,choices=range(5,51),default=5)
    parser.add_argument("--runs",type=int,default=20)
    args = parser.parse_args()
    for index in range(args.runs):
        run(300+index,args.peers)
