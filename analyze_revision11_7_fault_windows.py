"""Measure modeled fault exposure without calling it physical recovery latency."""
from hashlib import sha256
from pathlib import Path
import argparse
import json


def union_ms(intervals):
    total, end = 0., None
    for start, stop in sorted(intervals):
        if end is None or start > end:
            total += stop-start
            end = stop
        else:
            total += max(0., stop-end)
            end = max(end, stop)
    return total


def records(row):
    results = []
    for record in row.get("workload", {}).get("round_records", []):
        begin, end = record["start_ms"], record["checkpoint_ms"]
        intervals = [(max(begin,f["start_time"]),min(end,f["end_time"]))
                     for f in row["faults"] if f["start_time"] < end and f["end_time"] > begin]
        intervals = [(a,b) for a,b in intervals if b > a]
        first = min((a for a,_ in intervals),default=None)
        results.append(dict(seed=row["seed"], case=row["case"], method=row["method"],
                            round=record["round"], fault_active_ms=union_ms(intervals),
                            fault_onset_to_checkpoint_ms=end-first if first is not None else None,
                            round_duration_ms=end-begin))
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("representative", "stability", "targeted"))
    args = parser.parse_args()
    root = Path("results/revision11/11_7") / args.phase
    source, target = root / "raw_trials.jsonl", root / "fault_windows.jsonl"
    if target.exists():
        raise SystemExit(f"refusing to overwrite {target}")
    with target.open("x",encoding="utf8") as stream:
        for line in source.read_text(encoding="utf8").splitlines():
            row = json.loads(line)
            for record in records(row):
                stream.write(json.dumps(record,allow_nan=False)+"\n")
    print(target,"source_sha256",sha256(source.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
