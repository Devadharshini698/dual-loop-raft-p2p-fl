"""Trusted lab relay for local manifest inboxes and durable Raft state mirrors."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shlex
import subprocess
import sys
import time
from uuid import uuid4

from .config import load_lab_config, node_state_dir, validate_run_id
from .store import EvidenceLogger, replace_file


def read(path):
    for attempt in range(10):
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(.01)


def publish(path, data, *, immutable=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(data, allow_nan=False), encoding="utf8")
        if immutable:
            # Link is create-only and atomic on the supported local filesystems.
            import os
            try:
                if os.name == "nt":
                    os.rename(temporary, path)
                else:
                    os.link(temporary, path)
            except FileExistsError:
                if read(path) != data:
                    raise ValueError(f"conflicting immutable manifest: {path.name}") from None
        else:
            replace_file(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def exchange(config, run, peer, requests):
    """Execute on a peer host. Never write its Raft state."""
    if not config.validation_manifest:
        raise ValueError("manifest relay is not enabled in this configuration")
    directory = node_state_dir(config, run, peer)
    state = read(directory / f"{peer}.json")
    if not isinstance(requests, list):
        raise ValueError("expected a list of manifests")
    for item in requests:
        session, round_id = item["session"], item["round"]
        if (item.get("type") != "flower_round" or session != run
                or type(round_id) is not int or round_id < 1 or "contributions" not in item):
            raise ValueError("manifest does not belong to this run")
        key = sha256(json.dumps([session, round_id], separators=(",", ":")).encode()).hexdigest()
        publish(directory / "inbox" / f"{key}.json", item, immutable=True)
    return state


def sync_peer(args, node, requests, folder, logger):
    start = time.monotonic()
    remote = ["cd", args.remote_repo]
    command = [args.remote_python, "-m", "physical_testbed.multi_host", "exchange",
               "--config", args.remote_config or args.config, "--run-id", args.run_id,
               "--node-id", node.node_id]
    shell = shlex.join(remote) + " && " + shlex.join(command)
    payload = json.dumps(requests)
    try:
        result = subprocess.run(["ssh", "-o", "BatchMode=yes", node.ssh_target, shell],
                                input=payload, capture_output=True, text=True, timeout=5, check=True)
        state = json.loads(result.stdout)
        if (not isinstance(state["log"], list) or state.get("snapshot")
                or not -1 <= state["commit_index"] < len(state["log"])):
            raise ValueError("invalid or compacted durable prefix")
        mirror = folder / "raft-mirror" / f"{node.node_id}.json"
        if mirror.exists():
            previous = read(mirror)
            bound = previous["commit_index"] + 1
            if state["commit_index"] < bound - 1 or previous["log"][:bound] != state["log"][:bound]:
                raise ValueError("durable committed prefix regressed or changed")
        publish(mirror, state)
        details = dict(ok=True, commit_index=state["commit_index"],
                       stdout_json_bytes=len(result.stdout.encode("utf8")))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        details = dict(ok=False, error=str(error), stderr=getattr(error, "stderr", None))
    logger.write("relay_exchange", time.monotonic() * 1000, target_node=node.node_id,
                 request_json_bytes=len(payload.encode("utf8")),
                 controller_elapsed_ms=(time.monotonic() - start) * 1000, **details)


def pending_requests(folder):
    delivered = set()
    for path in (folder / "raft-mirror").glob("*.json"):
        state = read(path)
        for _, entry in state["log"][:state["commit_index"] + 1]:
            if isinstance(entry, dict) and entry.get("type") == "flower_round":
                delivered.add((entry["session"], entry["round"]))
    rows = [read(p) for p in sorted((folder / "flower-inbox").glob("*.json"))]
    return [row for row in rows if (row["session"], row["round"]) not in delivered]


def relay(args, config):
    folder = Path(args.output_root).absolute() / args.run_id
    for child in ("flower-inbox", "raft-mirror"):
        (folder / child).mkdir(parents=True, exist_ok=True)
    logger = EvidenceLogger(folder / "relay.jsonl", args.run_id, "controller")
    with ThreadPoolExecutor(max_workers=len(config.nodes)) as pool:
        while True:
            requests = pending_requests(folder)
            tasks = [pool.submit(sync_peer, args, n, requests, folder, logger) for n in config.nodes]
            for task in tasks:
                task.result()
            if args.once:
                return
            time.sleep(args.interval)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("relay", "exchange"))
    parser.add_argument("--config", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--node-id")
    parser.add_argument("--output-root", default="validation")
    parser.add_argument("--remote-repo", default="dual-loop-raft-p2p-fl")
    parser.add_argument("--remote-config")
    parser.add_argument("--remote-python", default=".venv/bin/python")
    parser.add_argument("--interval", type=float, default=.5)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    config = load_lab_config(args.config)
    validate_run_id(args.run_id)
    if not config.validation_manifest or args.interval <= 0:
        parser.error("enable validation_manifest and use a positive poll interval")
    if args.action == "exchange":
        if not args.node_id:
            parser.error("exchange requires --node-id")
        print(json.dumps(exchange(config, args.run_id, args.node_id, json.load(sys.stdin))))
    else:
        relay(args, config)


if __name__ == "__main__":
    main()
