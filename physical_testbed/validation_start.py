"""Start a Flower validation service with the currently selected Python environment."""
import argparse
from pathlib import Path
import subprocess
from sysconfig import get_path
import shutil

from .config import load_lab_config, validate_run_id


def command(name):
    found = shutil.which(name, path=get_path("scripts"))
    if not found:
        raise SystemExit(f"Install Flower in the current Python environment: {name} is missing")
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("service", choices=("superlink", "supernode"))
    parser.add_argument("--config", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--node-id")
    parser.add_argument("--database", type=Path)
    parser.add_argument("--port", type=int, default=9094, help="local SuperNode application port")
    parser.add_argument("--insecure", required=True, action="store_true",
                        help="explicit opt-in for an isolated lab network")
    args = parser.parse_args()
    config = load_lab_config(args.config)
    run = validate_run_id(args.run_id)
    if args.service == "superlink":
        if args.database is None:
            parser.error("superlink requires --database")
        args.database.parent.mkdir(parents=True, exist_ok=True)
        invocation = [command("flower-superlink"), "--insecure", "--host", config.controller_host,
                      "--port", str(config.flower_superlink_port), "--database", str(args.database),
                      "--disable-runtime-dependency-installation"]
    else:
        if not args.node_id:
            parser.error("supernode requires --node-id")
        spec = config.node(args.node_id)
        status = Path(config.evidence_root).resolve() / run / f"status-{spec.node_id}.json"
        if "'" in str(status):
            parser.error("the evidence path cannot contain a single quote")
        options = f"partition-id={spec.flower_partition} node-id='{spec.node_id}' raft-status-path='{status}'"
        invocation = [command("flower-supernode"), "--insecure", "--superlink",
                      f"{config.controller_host}:{config.flower_superlink_port}",
                      "--host", "127.0.0.1", "--port", str(args.port), "--node-config", options]
    raise SystemExit(subprocess.call(invocation))


if __name__ == "__main__":
    main()
