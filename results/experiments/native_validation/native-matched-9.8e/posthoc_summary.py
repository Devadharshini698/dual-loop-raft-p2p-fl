"""Summarize the frozen trial records with separately audited verifier corrections."""
import csv
import json
import statistics
from collections import Counter
from pathlib import Path

STUDY = Path(__file__).resolve().parent
PAIRS = (("dual", "standard"), ("dual", "witness"),
         ("dual", "local"), ("local", "witness"))
METRICS = ("fault_to_successor_s", "fault_to_sampled_manifest_upper_s",
           "live_leader_handover", "election_timeouts", "installed")


def read_rows():
    plan = json.loads((STUDY / "plan.json").read_text())
    rows = []
    for item in plan:
        folder = (STUDY / "runs" / f"seed-{item['seed']}" / item["scenario"] /
                  item["arm"] / "attempt-1")
        trial = json.loads((folder / "trial.json").read_text())
        corrected = folder / "posthoc.json"
        audit = json.loads(corrected.read_text()) if corrected.exists() else trial
        measured = audit.get("measured", {})
        fault = measured.get("fault", {})
        resource = measured.get("resources", {})
        rows.append(dict(**item, original_status=trial["status"],
                         status=audit["status"], error=audit.get("error"),
                         original_error=trial.get("error"),
                         controller_exit=trial["attempt"]["exit_code"],
                         posthoc=corrected.exists(),
                         **{name: fault.get(name) for name in METRICS if name != "installed"},
                         delivered_drops=fault.get("delivered_drops"),
                         ready_peers=fault.get("pre_fault_ready_peers"),
                         fresh_peers=fault.get("pre_fault_fresh_peers"),
                         eligible=fault.get("eligible"),
                         proposed=fault.get("proposed"),
                         installed=fault.get("installed"),
                         positive_witnesses=fault.get("positive_witnesses"),
                         fallback_reasons=fault.get("fallback_reasons"),
                         encoder_installs=measured.get("encoder_installs"),
                         training_labels=measured.get("training_labels"),
                         accuracy=measured.get("model", {}).get("accuracy"),
                         digest=measured.get("model", {}).get("digest"),
                         udp_payload_total=resource.get("udp_payload_total"),
                         peer_cpu_ms=resource.get("peer_cpu_ms")))
    return rows


def paired(rows):
    lookup = {(r["seed"], r["scenario"], r["arm"]): r for r in rows}
    output = []
    for scenario in ("directional", "crash"):
        for left, right in PAIRS:
            for metric in METRICS:
                values, absent = [], []
                for seed in (101, 102, 103, 104, 105):
                    a, b = (lookup[(seed, scenario, arm)] for arm in (left, right))
                    x, y = a[metric], b[metric]
                    if (a["status"] != "verified" or b["status"] != "verified" or
                            x is None or y is None):
                        absent.append(seed)
                    else:
                        values.append(dict(seed=seed, left=x, right=y,
                                           delta=float(x) - float(y)))
                deltas = [v["delta"] for v in values]
                output.append(dict(scenario=scenario, comparison=f"{left}-{right}",
                                   metric=metric, scheduled_n=5, paired_n=len(deltas),
                                   missing_seeds=absent, per_seed=values,
                                   median_delta=statistics.median(deltas) if deltas else None,
                                   min_delta=min(deltas) if deltas else None,
                                   max_delta=max(deltas) if deltas else None))
    return output


def main():
    rows = read_rows()
    pairs = paired(rows)
    fields = [key for key in rows[0] if key != "fallback_reasons"]
    with (STUDY / "audited-trials.csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    (STUDY / "audited-trials.jsonl").write_text("".join(
        json.dumps(r, allow_nan=False) + "\n" for r in rows), encoding="utf8")
    (STUDY / "audited-paired.json").write_text(
        json.dumps(pairs, indent=2, allow_nan=False), encoding="utf8")
    summary = dict(scheduled=len(rows), original_status=dict(Counter(
        r["original_status"] for r in rows)), audited_status=dict(Counter(
        r["status"] for r in rows)), failures=[r for r in rows if r["status"] != "verified"],
        verified_by_scenario_arm={f"{scenario}/{arm}": sum(
            r["status"] == "verified" and r["scenario"] == scenario and r["arm"] == arm
            for r in rows) for scenario in ("directional", "crash")
            for arm in ("standard", "witness", "local", "dual")})
    (STUDY / "audited-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print(summary["scheduled"], summary["audited_status"],
          summary["verified_by_scenario_arm"])


if __name__ == "__main__":
    main()
