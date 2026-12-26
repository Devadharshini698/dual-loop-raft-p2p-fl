"""Single-host UDP pilot using separate peers, local stores and real process stops."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from uuid import uuid4

from .config import load_lab_config, node_state_dir
from .manifest import build_manifest
from .multi_host import exchange, publish, read
from .store import EvidenceLogger
from .validation_audit import audit


def wait_for(predicate, description, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(.025)
    raise TimeoutError(description)


class Pilot:
    def __init__(self, args):
        self.args = args
        self.run = "udp-" + uuid4().hex[:10]
        self.folder = Path(args.output_root).resolve() / self.run
        self.folder.mkdir(parents=True)
        self.config_path = self.folder / "config.json"
        nodes = [dict(node_id=f"node{i+1}", host="127.0.0.1", raft_port=args.port + i,
                      flower_partition=i, data_interface="loopback") for i in range(args.peers)]
        publish(self.config_path, dict(cluster_id="validation-loopback", nodes=nodes,
                                       heartbeat_interval_ms=40, state_root=str(self.folder / "local"),
                                       evidence_root=str(self.folder / "logs"), isolate_run=True,
                                       validation_manifest=True, recovery_policy=args.policy,
                                       share_encoder=False))
        self.config = load_lab_config(self.config_path)
        self.evidence = self.folder / "logs" / self.run
        self.logger = EvidenceLogger(self.folder / "pilot.jsonl", self.run, "controller")
        metadata = build_manifest(self.config_path, self.run)
        publish(self.folder / "manifest.json", dict(metadata, topology="single_host_udp",
                                                   workload="manifest fixture only", seed=args.seed))
        self.children = {}

    def log(self, event, **fields):
        self.logger.write(event, time.monotonic() * 1000, **fields)

    def launch(self, peer, incarnation):
        with (self.folder / f"{peer}-{incarnation}.log").open("xb") as stream:
            child = subprocess.Popen([sys.executable, "-u", "-m", "physical_testbed.node",
                                      "--config", str(self.config_path), "--node-id", peer,
                                      "--run-id", self.run, "--seed", str(self.args.seed)],
                                     stdout=stream, stderr=subprocess.STDOUT)
        self.children[peer] = child
        self.log("process_started", peer=peer, pid=child.pid)

    def view(self, peer):
        try:
            return read(self.evidence / f"status-{peer}.json")
        except FileNotFoundError:
            return {}

    def leader(self, excluding=None):
        views = [self.view(peer) for peer, child in self.children.items()
                 if peer != excluding and child.poll() is None]
        for view in views:
            if view.get("role") != "LEADER":
                continue
            key = (view["term"], view["node_id"])
            agreeing = sum((other.get("term"), other.get("leader_id")) == key for other in views)
            if agreeing >= len(self.config.nodes) // 2 + 1:
                return view
        return None

    def committed_count(self):
        states = [exchange(self.config, self.run, peer, []) for peer in self.children
                  if (node_state_dir(self.config, self.run, peer) / f"{peer}.json").exists()]
        # Count logical manifests per replica, even if Raft re-proposed after a term change.
        return [sum(entry == self.request for _, entry in state["log"][:state["commit_index"] + 1])
                for state in states]

    def execute(self):
        self.request = dict(type="flower_round", session=self.run, round=1, contributions=[],
                            purpose="UDP manifest fixture without Flower execution")
        try:
            for spec in self.config.nodes:
                self.launch(spec.node_id, 1)
            leader = wait_for(self.leader, "no majority-confirmed leader")
            for peer in self.children:
                exchange(self.config, self.run, peer, [self.request, self.request])
            wait_for(lambda: self.committed_count() == [1] * self.args.peers, "manifest did not converge")
            pre = leader["node_id"]
            child = self.children[pre]
            child.kill()
            code = child.wait(timeout=10)
            start = time.monotonic()
            self.log("leader_exit_confirmed", peer=pre, pid=child.pid, exit_code=code)
            successor = wait_for(lambda: self.leader(pre), "no majority-confirmed successor")
            observed_ms = (time.monotonic() - start) * 1000
            assert successor["term"] > leader["term"]
            self.log("majority_confirmed_successor", peer=successor["node_id"], term=successor["term"],
                     observed_ms=observed_ms)
            self.launch(pre, 2)
            wait_for(lambda: self.view(pre).get("boot_id", 0) >= 2, "restart not observed")
            exchange(self.config, self.run, successor["node_id"], [self.request, self.request])
            wait_for(lambda: self.committed_count() == [1] * self.args.peers, "retry did not converge")
            return dict(successor_observed_ms=observed_ms, manifest_copies_per_peer=self.committed_count())
        finally:
            self.close()

    def close(self):
        for peer, child in self.children.items():
            if child.poll() is None:
                child.terminate()
            try:
                code = child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                code = child.wait(timeout=10)
            self.log("process_exit", peer=peer, pid=child.pid, exit_code=code)
            path = node_state_dir(self.config, self.run, peer) / f"{peer}.json"
            if path.exists():
                destination = self.evidence / "state"
                destination.mkdir(exist_ok=True)
                shutil.copy2(path, destination / path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--peers", type=int, choices=(3, 5, 7), default=3)
    parser.add_argument("--policy", choices=("standard", "witness"), default="standard")
    parser.add_argument("--port", type=int, default=24900)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-root", default="results/experiments/native_validation")
    args = parser.parse_args()
    pilot = Pilot(args)
    print(pilot.folder, flush=True)
    try:
        observed = pilot.execute()
    except (OSError, ValueError, TimeoutError, AssertionError) as error:
        publish(pilot.folder / "failure.json", dict(error=repr(error)))
        raise
    result = audit(pilot.config, pilot.run, pilot.evidence)
    publish(pilot.folder / "audit.json", dict(result, **observed))
    print(json.dumps(dict(observed, errors=result["errors"],
                          committed_prefix_consistent=result["committed_prefix_consistent"])))
    if result["errors"] or result["committed_prefix_consistent"] is not True:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
