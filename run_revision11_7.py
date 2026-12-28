"""Predeclared, matched multi-round Raft/FedAvg simulator experiment."""
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import argparse
import json
import platform
import subprocess
import sys

from run_revision11_4 import TREATMENTS as PRIOR
from src.baselines.multiround_trial import MultiRoundTrial


NAMES = ("A_direct", "E_generic_relay", "H_conventional",
         "I_conventional_generic", "J_conventional_witness", "D_relay_timeout")
ARMS = tuple(next(m for m in PRIOR if m.name == name) for name in NAMES)
REP_CASES = ("healthy", "latency", "mild_loss", "stagger", "client_to_leader",
             "leader_to_client", "bidirectional", "leader_crash", "repeated_partial",
             "consecutive_leaders", "quorum_loss", "alternating")
PHASES = {
    "pilot": dict(seeds=(62000,), cases=("healthy", "client_to_leader"), rounds=2,
                  arms=("H_conventional", "I_conventional_generic")),
    "representative": dict(seeds=tuple(range(63000, 63006)), cases=REP_CASES,
                           rounds=5, arms=NAMES),
    "stability": dict(seeds=(65000, 65001),
                      cases=("healthy", "repeated_partial", "consecutive_leaders"),
                      rounds=10, arms=("H_conventional", "I_conventional_generic",
                                       "J_conventional_witness")),
    "targeted": dict(seeds=(66000, 66001),
                     cases=("rotating_client", "repeated_same"), rounds=5,
                     arms=("H_conventional", "I_conventional_generic",
                           "J_conventional_witness")),
}
SOURCE_FILES = ("run_revision11_7.py", "src/baselines/benchmark.py",
                "src/baselines/benchmark_workload.py", "src/baselines/benchmark_wire.py",
                "src/baselines/benchmark_relay.py", "src/baselines/multiround_trial.py",
                "src/baselines/multiround_workload.py", "src/baselines/multiround_scenarios.py",
                "src/fl/update_receipts.py", "src/fl/p2p_fl_task.py")


def write(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf8")


def manifest(phase, config):
    return dict(experiment="revision11_7_multiround_simulator", phase=phase,
                created_at=datetime.now(timezone.utc).isoformat(),
                source_parent=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                source_hashes={name:sha256(Path(name).read_bytes()).hexdigest()
                               for name in SOURCE_FILES},
                python=sys.version, platform=platform.platform(),
                seeds=config["seeds"], cases=config["cases"], rounds=config["rounds"],
                arms=[asdict(next(m for m in ARMS if m.name == name)) for name in config["arms"]],
                reserved_seeds=["58000-58049", "61000-61049"],
                primary_pair=["I_conventional_generic", "H_conventional"],
                secondary_pairs=[["E_generic_relay", "A_direct"],
                                 ["J_conventional_witness", "I_conventional_generic"],
                                 ["I_conventional_generic", "E_generic_relay"],
                                 ["D_relay_timeout", "I_conventional_generic"]],
                practical_margin_ms=40, worst_degradation_assumption_ms=100,
                acceptance="all rounds committed, unique application, exact model and Raft prefix",
                schedule="round-start-relative fixed offsets; absolute times may differ between arms",
                traffic="modeled serialized bytes through each arm's completion or horizon",
                data_source="single retained simulated Raft cluster and deterministic FedAvg workload")


def execute(root, config):
    arms = [next(m for m in ARMS if m.name == name) for name in config["arms"]]
    names = ("raw_trials.jsonl", "round_records.jsonl", "contributions.jsonl",
             "fault_events.jsonl")
    with (root / names[0]).open("x", encoding="utf8") as raw, \
         (root / names[1]).open("x", encoding="utf8") as rounds, \
         (root / names[2]).open("x", encoding="utf8") as contributions, \
         (root / names[3]).open("x", encoding="utf8") as faults:
        for seed in config["seeds"]:
            for case in config["cases"]:
                block = []
                for arm in arms:
                    try:
                        row = MultiRoundTrial(seed, case, arm, config["rounds"]).run()
                    except Exception as error:
                        row = dict(seed=seed, case=case, method=arm.name,
                                   status="execution_error", error=repr(error))
                    raw.write(json.dumps(row, allow_nan=False) + "\n")
                    raw.flush()
                    block.append(row)
                    for record in row.get("workload", {}).get("round_records", []):
                        item = dict(seed=seed, case=case, method=arm.name, **record)
                        rounds.write(json.dumps(item, allow_nan=False) + "\n")
                        for accepted in record["accepted"]:
                            contribution = dict(seed=seed, case=case, method=arm.name,
                                                round=record["round"], **accepted)
                            contributions.write(json.dumps(contribution, allow_nan=False) + "\n")
                    faults.write(json.dumps(dict(seed=seed, case=case, method=arm.name,
                                                events=row.get("faults", [])), allow_nan=False) + "\n")
                ids = {r.get("logical_schedule_id") for r in block}
                if len(ids) > 1:
                    raise RuntimeError(f"unmatched logical schedule: {seed}, {case}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=PHASES)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    config = PHASES[args.phase]
    root = args.output or Path("results/revision11/11_7") / args.phase
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit(f"refusing to overwrite existing evidence: {root}")
    write(root / "manifest.json", manifest(args.phase, config))
    execute(root, config)
    write(root / "checksums.json", {p.name:sha256(p.read_bytes()).hexdigest()
                                    for p in root.iterdir() if p.is_file()})
    print(root, len(config["seeds"])*len(config["cases"])*len(config["arms"]), "sessions attempted")


if __name__ == "__main__":
    main()
